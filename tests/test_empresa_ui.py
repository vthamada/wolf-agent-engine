"""Percursos da área Empresa, em raiz temporária e sem acesso a clientes externos."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import patch

from estudio import Estudio, preparar
from packages.orchestration.fila import Fila


class EmpresaUI(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.raiz = self.pasta / "negocio"
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.app = self.enterContext(Estudio(preparar(self.pasta / "simulacao"), self.raiz))
        self.thread = Thread(target=self.app.atender)
        self.thread.start()
        self.addCleanup(self.finalizar)
        self.letra = token_urlsafe(22)
        self.dados = dict(organizacao="alfa", projeto="administracao", usuario="ana", senha=self.letra)

    def finalizar(self):
        self.app.fim = True
        self.thread.join(timeout=5)

    def chamar(self, d, token="", area="acesso", status=200, **extra):
        h = {"Origin": self.app.origem, "X-Wolf": self.app.chave, "Content-Type": "application/json",
             "X-Projeto": token}
        h.update(extra)
        with closing(HTTPConnection(self.app.host, timeout=60)) as cli:
            cli.request("POST", "/empresa/" + area, d if type(d) is bytes else json.dumps(d).encode(), h)
            r = cli.getresponse()
            corpo = r.read()
            self.assertEqual(r.status, status)
            self.assertEqual(r.headers["Cache-Control"], "no-store")
            self.assertNotIn(self.letra.encode(), corpo)
            return json.loads(corpo)

    def iniciar(self):
        return self.chamar(dict(self.dados, acao="instalar"))["token"]

    def test_fronteiras_http(self):
        for h in ({"Origin": "null"}, {"Host": "outro"}, {"X-Wolf": "falha"}, {"Content-Type": "text/plain"}):
            self.chamar(dict(self.dados, acao="instalar"), status=403, **h)
        self.chamar(b'{"acao":"instalar","acao":"entrar"}', status=400)
        self.chamar(b'{"acao":"estado","n":NaN}', status=400)
        self.chamar(b'x'*4097, status=400)
        self.chamar(dict(self.dados, acao="instalar", pasta=str(self.pasta)), status=409)
        self.chamar(dict(self.dados, acao="instalar", senha="curta"), status=409)
        for area in ("contas", "diario", "recuperacao", "piloto", "operacao"):
            self.chamar({"acao": "estado"}, self.app.chave, area, 401)
        self.assertFalse(self.raiz.exists())

    def test_projeto_nao_permite_trocar_escopo_ou_papel(self):
        chave = self.iniciar()
        self.chamar(dict(self.dados, acao="instalar"), status=409)
        self.chamar(dict(self.dados, acao="instalar", organizacao="beta"), status=409)
        self.chamar(dict(acao="projeto", projeto="loja", usuario="ana", senha=self.letra), chave)
        outra = self.chamar(dict(self.dados, projeto="loja", acao="entrar"))["token"]
        self.chamar(dict(acao="projeto", projeto="beta", usuario="ana", senha=self.letra), outra, status=409)
        self.chamar(dict(acao="criar", usuario="caio", papel="operador", senha=self.letra), outra)
        self.assertEqual(len(self.chamar(dict(acao="equipe"), chave)["operadores"]), 1)
        dados = dict(self.dados, projeto="loja", usuario="caio", acao="entrar")
        op = self.chamar(dados)["token"]
        self.chamar(dict(acao="equipe"), op, status=403)
        self.chamar(dict(acao="estado", papel="gestor"), op, status=409)
        self.chamar(dict(acao="estado", organizacao="beta"), op, "diario", 409)
        self.chamar(dict(acao="suspender", usuario="caio"), outra)
        self.chamar(dict(acao="estado"), op, "recuperacao", 401)
        self.chamar(dict(acao="reativar", usuario="caio"), outra)
        self.chamar(dict(acao="estado"), op, status=401)
        self.chamar(dict(acao="sair"), outra)
        self.chamar(dict(acao="estado"), outra, status=401)
        self.assertEqual(self.chamar(dict(acao="estado"), chave)["papel"], "gestor")
        for p in self.raiz.rglob("*.sqlite"):
            for s in (chave, outra, self.letra, op):
                self.assertNotIn(s.encode(), p.read_bytes())

    def test_aprovacao_direta_nao_aceita_autoaprovacao_ou_conta_suspensa(self):
        gestor = self.iniciar()
        chaves = {}
        for papel in ("operador", "auditor", "supervisor"):
            self.chamar(dict(acao="criar", usuario=papel, papel=papel, senha=self.letra), gestor)
            chaves[papel] = self.chamar(dict(self.dados, usuario=papel, acao="entrar"))["token"]
        op, aud, sup = chaves["operador"], chaves["auditor"], chaves["supervisor"]
        for versao, (acao, chave) in enumerate((("preparar", gestor), ("validar", aud), ("liberar", sup))):
            self.chamar(dict(acao=acao, versao=versao, confirmar=True), chave, "piloto")
        r = self.chamar(dict(acao="propor", codigo="teste", campo="estoque", novo=9), op, "piloto")
        p = {k: r["propostas"][0][k] for k in ("codigo", "campo", "anterior", "novo", "versao", "revisao")}
        for chave in (op, gestor, aud):
            self.chamar(dict(p, acao="aprovar"), chave, "piloto", 403)
        self.chamar(dict(p, acao="aprovar", novo=8), sup, "piloto", 403)
        self.chamar(dict(p, acao="aprovar"), sup, "piloto")
        self.chamar(dict(acao="suspender", usuario="supervisor"), gestor)
        self.chamar(dict(p, acao="aplicar"), op, "piloto", 403)
        self.chamar(dict(acao="reativar", usuario="supervisor"), gestor)
        self.chamar(dict(p, acao="aplicar"), op, "piloto", 403)
        r = self.chamar(dict(acao="estado"), aud, "piloto")
        self.assertEqual(r["copia"]["estoque"], 12)
        self.assertIsNone(r["propostas"][0]["recibo"])
        eventos = self.chamar(dict(acao="auditoria"), aud)["eventos"]
        self.assertIn("piloto_aprovar", json.dumps(eventos))
        self.assertNotIn(op, json.dumps(eventos))

    def test_senha_e_revogacao(self):
        chave = self.iniciar()
        antiga = self.chamar(dict(self.dados, acao="entrar"))["token"]
        nova = token_urlsafe(28)
        self.chamar(dict(acao="senha", senha=nova), chave)
        for token in (antiga, chave):
            self.chamar(dict(acao="estado"), token, status=401)
        self.chamar(dict(self.dados, acao="entrar"), status=403)
        self.chamar(dict(self.dados, acao="entrar", senha=nova))

    def test_nao_assume_projeto_anterior(self):
        f = Fila(self.raiz, "alfa", "loja")
        f.proteger("ana", self.letra)
        self.chamar(dict(self.dados, acao="instalar"), status=409)
        dados = dict(self.dados, acao="entrar", projeto="loja")
        self.chamar(dict(dados, projeto="../loja"), status=409)
        token = self.chamar(dados)["token"]
        self.assertEqual(self.chamar(dict(acao="estado"), token, "diario")["estado"], "inicial")

    def test_saida_descarta_resposta_em_voo(self):
        chave = self.iniciar()
        iniciou, liberar = Event(), Event()
        def lento(*_):
            iniciou.set()
            self.assertTrue(liberar.wait(20))
            return {"texto": "sigiloso"}
        with patch("apps.studio.contas_ui.executar", side_effect=lento), ThreadPoolExecutor(1) as grupo:
            envio = grupo.submit(self.chamar, dict(acao="estado"), chave, "contas", 401)
            try:
                self.assertTrue(iniciou.wait(15))
                self.chamar(dict(acao="sair"), chave)
            finally:
                liberar.set()
            self.assertIsNone(envio.result())
