"""Fluxo Linux com loopback simulado. Executado também sobre o PYZ pelo ensaio Docker."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


@unittest.skipUnless(sys.platform == "linux", "Requer Linux")
class DesktopLinux(unittest.TestCase):
    def setUp(self):
        self.env = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=self.env, XDG_DATA_HOME=self.env + "/dados"))
        self.app = Path(__file__).resolve().with_name("WOLF-Estudio.pyz")
        if not self.app.is_file():
            self.app = Path(__file__).resolve().parents[1] / "estudio.py"
        self.enterContext(patch.object(sys, "path", [str(self.app), str(self.app.parent), *sys.path]))
        from packages.platforms import linux051
        anterior = os.umask(0o077)
        self.addCleanup(os.umask, anterior)
        linux051.preparar()

    def test_entrada_restrita(self):
        from estudio import _entrada
        from types import SimpleNamespace
        with TemporaryDirectory() as temp:
            server = SimpleNamespace(origem="http://127.0.0.1:12345", chave=uuid4().hex)
            uri = _entrada(server, temp)
            self.assertTrue(uri.startswith("file:"))
            self.assertNotIn(server.chave, uri)
            arquivo = Path(temp) / "iniciar.html"
            self.assertIn(server.origem + "/#" + server.chave, arquivo.read_text())
            self.assertEqual(arquivo.stat().st_mode & 0o077, 0)

    def test_protecao(self):
        from packages.security import protecao_local as cofre
        texto = b"conteudo reservado"
        bloco = cofre.selar(texto, b"um")
        self.assertNotIn(texto, bloco)
        self.assertNotEqual(bloco, cofre.selar(texto, b"um"))
        self.assertEqual(cofre.abrir(bloco, b"um"), texto)
        for dados, canal in ((bloco, b"dois"), (bloco[:-1], b"um"), (texto, b"um")):
            with self.assertRaises(ValueError):
                cofre.abrir(dados, canal)
        chave = Path.home() / ".config/wolf-agent-engine/historico-v1.key"
        self.assertEqual(chave.stat().st_mode & 0o777, 0o600)
        chave.chmod(0o644)
        with self.assertRaises(ValueError):
            cofre.abrir(bloco, b"um")
        chave.unlink()
        with self.assertRaises(ValueError):
            cofre.abrir(bloco, b"um")
        self.assertFalse(chave.exists())

    def test_rotinas(self):
        from packages.orchestration.rotinas import Rotinas
        s = Rotinas()
        with patch.object(s, "iniciar"):
            s.executar(dict(acao="criar", id=str(uuid4()), nome="Estudo", agente="Pessoal", tipo="lembrete",
                            alvo="", termo="", intervalo=0, limite=1, atraso=0, confirmar=True))
        for _ in range(2):
            subprocess.run([sys.executable, "-IB", str(self.app), "rotinas", "supervisionar"],
                           check=True, timeout=25)
            p = s.executar(dict(acao="painel"))
            self.assertEqual(len(p["avisos"]), 1)
            r, = p["rotinas"]
            self.assertEqual(r["estado"], "concluida")
            historico = Rotinas().executar(dict(acao="historico", id=r["id"], versao=r["versao"]))
            item, = historico["execucoes"]
            self.assertEqual((item["numero"], item["situacao"], item["respostas"]), (1, "aviso", []))

    def test_conversa(self):
        from estudio import preparar, Estudio
        from packages.providers import config_modelos
        envios = []

        class Modelo(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != "/v1/models":
                    return self.send_error(404)
                raw = b'{"data":[{"id":"estudo"}]}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                envios.append(self.path)
                msg = json.dumps(dict(texto="Concluído", proximo=0))
                raw = json.dumps(dict(choices=[dict(finish_reason="stop", message=dict(role="assistant",
                                 content=msg))], usage=dict(prompt_tokens=12, completion_tokens=4))).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        servidor = self.enterContext(HTTPServer(("127.0.0.1", 0), Modelo))
        t = Thread(target=servidor.serve_forever, daemon=True)
        t.start()
        self.addCleanup(servidor.shutdown)
        p = "lmstudio"
        conexao = config_modelos.administrar(dict(acao="configurar_conexao", provedor=p,
            url=f"http://127.0.0.1:{servidor.server_port}/v1", chave="", max_saida=384, modelos=["estudo"], limite=0))
        pasta = Path(os.environ["LOCALAPPDATA"]) / "WOLF/Desktop/dados-estudio-18"
        pasta.parent.mkdir(exist_ok=True)
        mesa = preparar(pasta, desktop=True)
        with Estudio(mesa, desktop=True) as janela:
            self.assertEqual(janela.server_address[0], "127.0.0.1")
        c = mesa.executar(dict(acao="catalogo"))
        a = dict(id="", nome="Estudo", icone="shield", cor="teal", modelo="cobertura",
                 instrucoes="Revisar o texto.", ferramentas=[], permissoes=["receber"],
                 provedor=p, modelo_real="estudo", teto=3)
        c = mesa.executar(dict(acao="agente", dados=a, versao=c["versao"]))
        chave = c["agentes"][0]["id"]
        perfil = dict(provedor=p, modelo="estudo", revisao=conexao[p]["revisao"], confirmado=True, teto=3)
        d = dict(acao="livre", canal="direto", id=chave, texto="Estudar Python", destino=chave,
                 perfis={chave: perfil}, teto=3, maximo=1, autorizo=True, versao=c["versao"])
        mesa.livre.executar(d)
        self.assertEqual(envios, ["/v1/chat/completions"])
        nova = preparar(pasta, desktop=True)
        self.assertEqual(nova.executar(dict(acao="catalogo"))["uso"]["tentativas"], 1)
        with nova.livre.catalogo._abrir(False) as db:
            self.assertEqual(db.execute("SELECT estado FROM turnos_livres").fetchall()[0][0], "confirmada")


if __name__ == "__main__":
    unittest.main(verbosity=2)
