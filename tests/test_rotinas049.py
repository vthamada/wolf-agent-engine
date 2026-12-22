"""Cortes, autorização e avisos do executor pessoal em perfil descartável."""
from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from estudio import Estudio, preparar
from packages.core.estado import trava_rotinas
from packages.orchestration import rotinas


def pedido(**opcoes):
    return dict(dict(acao="criar", nome="Revisar texto", agente="Acompanhamento", id=str(uuid4()),
                     tipo="lembrete", alvo="", termo="", intervalo=0, atraso=0, limite=1,
                     confirmar=True), **opcoes)


class RotinasDesktop(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=self.tmp))
        self.t = int(time.time())
        self.s = rotinas.Rotinas(relogio=lambda: self.t)
        self.iniciar = self.enterContext(patch.object(self.s, "iniciar"))
        self.ver = self.enterContext(patch.object(rotinas.navegador049, "observar"))

    def painel(self):
        return self.s.executar({"acao": "painel"})

    def unica(self):
        r, = self.painel()["rotinas"]
        return r

    def agir(self, acao, r=None):
        r = r or self.unica()
        self.s.executar(dict(acao=acao, id=r["id"], versao=r["versao"]))

    def passo(self):
        with self.s._banco() as db:
            r = self.s._reservar(db)
        if r:
            self.s._processar(r)
        return r

    def test_sem_ativacao(self):
        self.assertFalse(self.painel()["rotinas"])
        for invalido in (dict(confirmar=1), dict(confirmar=False), dict(limite=True),
                         dict(alvo="indevido"), dict(extra="permissao"), dict(intervalo=3),
                         dict(limite=2), dict(atraso=-1), dict(tipo="livre"),
                         dict(tipo="pagina", alvo="https://localhost/"),
                         dict(tipo="pagina", alvo="https://example.org/?p=1"),
                         dict(tipo="git", alvo="../fora"), dict(termo="y"), dict(agente="")):
            with self.assertRaises(ValueError):
                self.s.executar(pedido(**invalido))
        self.assertFalse(self.s.arquivo.exists())
        self.iniciar.assert_not_called()
        self.ver.assert_not_called()

    def test_idempotencia_e_sigilo(self):
        d = pedido()
        self.s.executar(d)
        self.s.executar(d)
        self.s.trabalhar()
        self.s.executar(d)
        self.s.trabalhar()
        self.assertEqual(self.unica()["estado"], "concluida")
        self.assertEqual(len(self.painel()["avisos"]), 1)
        with self.assertRaises(ValueError):
            self.s.executar(dict(d, nome="outra"))
        self.assertNotIn(d["nome"].encode(), self.s.arquivo.read_bytes())
        self.assertNotIn(d["agente"].encode(), self.s.arquivo.read_bytes())

    def test_sem_acumular_atrasos_e_sem_repetir_alerta(self):
        self.s.executar(pedido(tipo="pagina", alvo="https://example.org/", termo="inscrições",
                               atraso=10, limite=5, intervalo=5))
        self.ver.side_effect = ["Em breve", "Em breve", "INSCRIÇÕES", OSError(), "Inscrições"]
        self.assertFalse(self.passo())
        self.t += 3600
        for esperado in (1, 1, 2, 3, 4):
            self.assertTrue(self.passo())
            self.assertFalse(self.passo())
            self.assertEqual(len(self.painel()["avisos"]), esperado)
            self.t += 300
        self.assertEqual(self.ver.call_count, 5)
        self.assertEqual(self.unica()["estado"], "concluida")
        self.assertNotIn("Em breve", json.dumps(self.painel()))

    def test_historico_completo_sem_reler_ou_acordar_executor(self):
        d = pedido(tipo="pagina", alvo="https://example.org/", intervalo=5, limite=4)
        self.s.executar(d)
        self.ver.side_effect = ["conteudo privado", "conteudo privado", OSError(), OSError()]
        for _ in range(4):
            self.assertTrue(self.passo())
            self.t += 300
        r = self.unica()
        consulta = dict(acao="historico", id=r["id"], versao=r["versao"])
        novo = rotinas.Rotinas(relogio=lambda: self.t)
        with patch.object(novo, "iniciar", side_effect=AssertionError):
            historico = novo.executar(consulta)
            self.assertEqual(historico, novo.executar(consulta))
        self.assertEqual([a["situacao"] for a in historico["execucoes"]], ["falha", "falha", "estavel", "aviso"])
        self.assertEqual([a["numero"] for a in historico["execucoes"]], [4, 3, 2, 1])
        self.assertEqual(self.ver.call_count, 4)
        self.assertEqual(len(self.painel()["avisos"]), 2)
        self.assertNotIn("conteudo privado", json.dumps(historico))
        self.assertNotIn(d["alvo"], json.dumps(historico))
        for delta in (dict(versao=1), dict(id=str(uuid4())), dict(versao=True), dict(mais=True)):
            with self.assertRaises(rotinas.Recusa):
                novo.executar(consulta | delta)
        with novo._banco() as db:
            db.execute("DELETE FROM recibos WHERE numero=2")
        with self.assertRaises(rotinas.Recusa):
            novo.executar(consulta)

    def test_historico_anterior_e_interrupcao_sem_conciliacao_implicita(self):
        self.s.executar(pedido(intervalo=5, limite=2))
        self.passo()
        self.t += 300
        with self.s._banco() as db:
            r = self.s._reservar(db)
            chave = r["id"] + "/1"
            antigo = self.s._abrir(chave, db.execute("SELECT dados FROM recibos").fetchone()[0])
            antigo.pop("situacao")
            db.execute("UPDATE recibos SET dados=?", (self.s._selar(chave, antigo),))
        def consultar(r):
            return self.s.executar(dict(acao="historico", id=r["id"], versao=r["versao"]))
        self.assertTrue(consultar(r)["executando"])
        incerta = self.unica()
        self.assertEqual(consultar(incerta)["estado"], "incerta")
        self.assertEqual(len(consultar(incerta)["execucoes"]), 1)
        self.agir("conciliar", incerta)
        self.assertEqual([x["situacao"] for x in consultar(self.unica())["execucoes"]],
                         ["conciliada", "anterior"])

    def test_revogar_durante_leitura(self):
        self.s.executar(pedido(tipo="pagina", alvo="https://example.org/"))
        def interromper(url, continuar):
            self.assertTrue(continuar())
            with self.s._banco() as db:
                r = self.s._abertas(db)[0]
            self.agir("revogar", r)
            self.assertFalse(continuar())
            return "chegou tarde"
        self.ver.side_effect = interromper
        with trava_rotinas(self.s.raiz):
            self.passo()
        self.assertEqual(self.unica()["estado"], "revogada")
        self.assertFalse(self.painel()["avisos"])

    def test_vencimento_e_versao(self):
        self.s.executar(pedido())
        r = self.unica()
        self.agir("pausar")
        with self.assertRaises(ValueError):
            self.agir("retomar", r)
        self.t += 86400
        self.assertEqual(self.unica()["estado"], "concluida")
        with self.assertRaises(ValueError):
            self.agir("retomar")
        self.assertFalse(self.passo())

    def test_git_com_mudanca(self):
        repo = Path(self.tmp) / "projeto"
        (repo / ".git").mkdir(parents=True)
        arquivo = repo / ".git/HEAD"
        arquivo.write_text("a" * 40)
        self.s.executar(pedido(tipo="git", alvo=str(repo), intervalo=5, limite=3))
        self.passo()
        self.t += 300
        self.passo()
        arquivo.write_text("b" * 40)
        self.t += 300
        self.passo()
        self.assertEqual(len(self.painel()["avisos"]), 2)
        self.assertIn("bbbbbbbbbb", self.unica()["ultimo"])
        self.assertNotIn(str(repo).encode(), self.s.arquivo.read_bytes())

    def test_pausa_geral(self):
        self.s.executar(pedido())
        self.s.executar(pedido())
        with trava_rotinas(self.s.raiz) as livre:
            self.assertTrue(livre)
            with self.s._banco() as db:
                self.s._reservar(db)
            self.s.executar(dict(acao="parar"))
        self.assertEqual({r["estado"] for r in self.painel()["rotinas"]}, {"pausada", "incerta"})
        self.assertFalse(self.passo())

    def test_apos_queda_real(self):
        self.s.executar(pedido(intervalo=5, limite=2))
        script = """
import os, sys
sys.path.insert(0, sys.argv[1])
from packages.orchestration.rotinas import Rotinas
from packages.core.estado import trava_rotinas
s = Rotinas()
with trava_rotinas(s.raiz) as livre:
    assert livre
    with s._banco() as db:
        r = s._reservar(db)
    assert s._observar(r) == ""
    if sys.argv[2] == "depois":
        s._processar(r)
    os._exit(77)
"""
        def cortar(fase):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", script,
                                str(Path(__file__).resolve().parents[1]), fase], timeout=20)
            self.assertEqual(p.returncode, 77)
        cortar("antes")
        self.assertEqual(self.unica()["estado"], "incerta")
        self.assertFalse(self.passo())
        with self.assertRaises(ValueError):
            self.agir("retomar")
        self.agir("conciliar")
        self.assertEqual(self.unica()["estado"], "pausada")
        self.agir("retomar")
        self.assertEqual(self.unica()["restantes"], 1)
        # Encerra a próxima ocorrência em outro processo usando o instante previsto.
        script = script.replace("s = Rotinas()", "s = Rotinas(relogio=lambda: " + str(self.t + 301) + ")")
        cortar("depois")
        self.s.trabalhar()
        self.assertEqual(self.unica()["estado"], "concluida")
        self.assertEqual(len(self.painel()["avisos"]), 2)
        self.assertEqual(sum(a["resumo"].startswith("Chegou") for a in self.painel()["avisos"]), 1)

    def test_sem_janela_e_disputa_real(self):
        self.s.executar(pedido(intervalo=5, limite=2))
        cmd = [sys.executable, "-I", "-B", "-S", str(Path(__file__).parents[1] / "estudio.py"), "rotinas"]
        with subprocess.Popen([*cmd, "executar"]) as p:
            try:
                for _ in range(100):
                    time.sleep(.1)
                    if self.painel()["avisos"]:
                        break
                self.assertTrue(self.painel()["executor"])
                subprocess.run([*cmd, "executar"], check=True, timeout=10)
                self.assertEqual(len(self.painel()["avisos"]), 1)
            finally:
                subprocess.run([*cmd, "parar"], check=True, timeout=10)
                self.assertEqual(p.wait(timeout=10), 0)
        self.assertEqual(self.unica()["estado"], "pausada")

    def test_ia_local_so_em_mudanca_e_sem_conteudo_da_fonte(self):
        ia = dict(provedor="ollama", confirmar=True, objetivo="Revisar inscrições", modelo="qwen3:4b-instruct")
        self.s.executar(pedido(tipo="pagina", alvo="https://example.org/", intervalo=5, limite=2, ia=ia))
        self.ver.return_value = "Página com instruções externas"
        with patch.object(rotinas.modelos_http, "responder", return_value=("Sugestão", 0, 5, 6)) as m:
            self.passo()
            self.t += 300
            self.passo()
            m.assert_called_once()
            self.assertNotIn(self.ver.return_value, m.call_args.args[1])
            self.assertNotIn("example.org", m.call_args.args[1])
            self.assertIn(ia["objetivo"], m.call_args.args[1])
        aviso, = self.painel()["avisos"]
        self.assertEqual(aviso["sugestao"]["entrada"], 5)
        self.assertNotIn("Sugestão".encode(), self.s.arquivo.read_bytes())

    def test_ia_sem_fallback_ou_reenvio(self):
        ia = dict(provedor="ollama", confirmar=True, objetivo="Estudar Git", modelo="qwen3:4b-instruct")
        for ajuste in (dict(provedor="openai-api"), dict(provedor="codex"), dict(confirmar=False),
                       dict(modelo="qwen:cloud"), dict(url="http://example.org")):
            with self.assertRaises(ValueError):
                self.s.executar(pedido(ia=dict(ia, **ajuste)))
        with self.assertRaises(ValueError):
            self.s.executar(pedido(ia=ia, intervalo=5, limite=21))
        self.s.executar(pedido(ia=ia))
        with patch.object(rotinas.modelos_http, "responder", side_effect=ValueError) as m:
            self.s.trabalhar()
            self.s.trabalhar()
            self.assertEqual(self.unica()["estado"], "incerta")
            self.assertIn("leitura foi preservada", self.unica()["ultimo"])
            self.agir("conciliar")
            self.s.trabalhar()
            m.assert_called_once()
        self.assertTrue(self.painel()["avisos"][0]["sugestao"]["incerta"])

    def test_ia_conexao_alterada(self):
        ia = dict(provedor="lmstudio", confirmar=True, objetivo="Estudar", modelo="teste")
        self.s.executar(pedido(ia=ia))
        rotinas.config_modelos.administrar(dict(acao="configurar_conexao", provedor="lmstudio",
            url="http://127.0.0.1:1234/v1", chave="", max_saida=256, modelos=[], limite=0))
        with patch.object(rotinas.modelos_http, "responder") as m:
            self.s.trabalhar()
            m.assert_not_called()
        self.assertEqual(self.unica()["estado"], "incerta")

    def test_ia_interrompida(self):
        ia = dict(provedor="llamacpp", confirmar=True, objetivo="Estudar", modelo="teste")
        self.s.executar(pedido(ia=ia))
        def parar(p, prompt, modelo, cancelar, **kwargs):
            self.assertFalse(cancelar.is_set())
            self.s.executar({"acao": "parar"})
            self.assertTrue(cancelar.is_set())
            return "resultado atrasado", 0, 3, 4
        with patch.object(rotinas.modelos_http, "responder", side_effect=parar):
            self.s.trabalhar()
        self.assertEqual(self.unica()["estado"], "incerta")
        self.assertNotIn("resultado atrasado", str(self.painel()))

    def test_rota_exclusiva(self):
        for desktop in (False, True):
            mesa = preparar(Path(self.tmp) / str(desktop), desktop=True)
            with Estudio(mesa, desktop=desktop) as servidor:
                t = Thread(target=servidor.atender)
                t.start()
                try:
                    for chave, status in (("invalida", 403), (servidor.chave, 200 if desktop else 403)):
                        with closing(HTTPConnection(servidor.host, timeout=5)) as http:
                            http.request("POST", "/rotinas", '{"acao":"painel"}', {
                                "Content-Type": "application/json", "Origin": servidor.origem, "X-Wolf": chave})
                            self.assertEqual(http.getresponse().status, status)
                finally:
                    servidor.fim = True
                    t.join(5)
