"""A liberação é exercitada exclusivamente em organizações descartáveis e com provedor simulado."""
from dataclasses import asdict
import json
from unittest import TestCase
from unittest.mock import patch
from tests import test_homologacao16 as base

from packages.enterprise import homologacao, implantacao
from packages.providers.contas import Contas
from packages.providers.consumo import Consumo, Rota
from packages.orchestration.despacho import Despacho
from packages.orchestration.fila import Fila


class Implantacao(TestCase):
    def setUp(self):
        # A edição concorrente do checkout não representa troca de pacote neste ensaio.
        self.enterContext(patch.object(implantacao, "instalacao", return_value=implantacao.instalacao()))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.sonda = self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt",
                                             return_value=("teste@example.invalid", ["modelo-a"])))
        self.cliente = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                               return_value=("sintetico", 0, 10, 2)))
        self.d = base.HomologacaoTeste()
        self.addCleanup(self.d.doCleanups)
        self.d.setUp()
        self.u = self.d.usuarios
        self.d.avaliar.update(modo="empresarial", percentual=50)
        self.u["gestor"].operador("criar", "segundo", "operador", self.d.senhas["operador"])
        self.livro = Consumo(self.d.raiz, "empresa", relogio=lambda:self.d.t)
        self.livro.limitar("mes", 10)
        self.envio = dict(acao="enviar", grupo="teste", agente="lia", missao="m1", chave="a", versao=2,
                          dispositivo="pc", dados="publicos", teto=30, complexidade=2, qualidade=75,
                          texto="sintetico", autorizar=True, sem_excedente=True)
        self.op = self.u["operador"]
        self.sup = self.u["supervisor"]
        self.cli = Despacho(self.op)
        regra = Rota("codex", "modelo-a", "ref-0123456789abcdef", "assinatura", 4, 90, "publicos")
        campos = dict(grupo="teste", agente="lia", consultar_cliente=True)
        Contas.assinaturas(self.op).executar(dict(campos, acao="propor", versao=0, rota=asdict(regra),
                                                 validade=self.d.t+100000))
        Contas.assinaturas(self.sup).executar(dict(campos, acao="atestar", versao=1, evidencia="a"*64))
        self.sonda.reset_mock()

    def aceitar(self):
        self.d.percorrer()
        self.d.conferir()
        self.d.acao("auditor", "auditar", **self.d.auditar)
        r = homologacao.executar(self.sup, dict(acao="decidir", versao=self.d.v, decisao="aceitar", confirmar=True))
        self.d.v = r["versao"]
        self.assertTrue(r["aceite_registrado"])
        self.pedido = dict(acao="liberar", versao=self.d.v, confirmar=True, revisao=self.d.avaliar["revisao"],
                           operadores=["operador"])

    def test_etapa_restringe_sem_consumo_e_interrompe_sem_perder_recibo(self):
        self.aceitar()
        for invalido in (dict(versao=True),dict(versao=0),dict(revisao="b"*40),dict(confirmar=1),
                         dict(operadores=["segundo","operador"]),dict(operadores=["auditor"])):
            with self.assertRaises(PermissionError):
                implantacao.executar(self.sup, self.pedido | invalido)
        for f in (self.op, self.u["gestor"], self.u["auditor"]):
            with self.assertRaises(PermissionError):
                implantacao.executar(f, self.pedido)
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio)
        self.sonda.assert_not_called()
        r = implantacao.executar(self.sup,self.pedido)
        self.assertEqual((r["alcance"],r["limite"],r["total"]),(1,1,2))
        with self.assertRaises(PermissionError):
            implantacao.executar(self.sup,self.pedido)
        autre = Fila(self.d.raiz, "empresa", "alpha", existente=True, relogio=lambda:self.d.t)
        autre.entrar("segundo", self.d.senhas["operador"])
        with autre._conexao("operar") as db, self.assertRaises(PermissionError):
            implantacao.exigir(autre, db)
        self.assertEqual(self.cli.executar(self.envio)["estado"], "confirmada")
        caminho = implantacao._arquivo(self.op)
        anterior = caminho.read_bytes()
        self.d.acao("operador","incidente",motivo="rede")
        self.assertEqual(self.cli.executar(self.envio)["estado"], "confirmada")
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio | dict(chave="b"))
        self.cliente.assert_called_once()
        self.assertEqual(self.livro.resumo("mes")["turnos"],1)
        self.d.t += 61
        r = implantacao.executar(self.op,dict(acao="estado"))
        self.assertEqual((r["alerta"], r["agora"]-r["parada"]),("rede",61))
        self.d.acao("auditor","resolver",{"recuperacao":b"copia"},perda_s=0)
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio | dict(chave="b"))
        with self.assertRaises(ValueError):
            self.d.acao("gestor","preparar",**(self.d.avaliar | dict(modo="treino")))

        caminho.write_bytes(anterior)
        with self.assertRaises(PermissionError):
            self.d.acao("supervisor", "suspender", motivo="rede")
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio | dict(chave="c"))
        self.cliente.assert_called_once()

    def test_ultima_conferencia_apos_reserva(self):
        self.aceitar()
        implantacao.executar(self.sup,self.pedido)
        def corte(*args,conferir):
            self.d.acao("operador","incidente",motivo="disco")
            conferir("teste@example.invalid")
            self.fail("O envio deveria ter sido impedido")
        self.cliente.side_effect = corte
        self.assertEqual(self.cli.executar(self.envio)["estado"],"incerta")
        self.assertEqual(self.cli.executar(self.envio)["estado"],"incerta")
        self.cliente.assert_called_once()

    def test_selecao_de_outra_revisao_recusada(self):
        self.aceitar()
        self.u["gestor"].operador("suspender","segundo")
        self.u["gestor"].operador("reativar","segundo")
        with self.assertRaises(PermissionError):
            implantacao.executar(self.sup, self.pedido)
        self.assertEqual(implantacao.executar(self.sup,dict(acao="estado"))["estado"],"cadastro_alterado")

    def test_revisao_de_cadastro_e_diario_ausente(self):
        self.aceitar()
        implantacao.executar(self.sup,self.pedido)
        self.u["gestor"].operador("suspender","segundo")
        self.u["gestor"].operador("reativar","segundo")
        self.assertEqual(implantacao.executar(self.sup,dict(acao="estado"))["estado"],"cadastro_alterado")
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio)
        self.sonda.assert_not_called()
        implantacao._arquivo(self.op).unlink()
        with self.assertRaises(PermissionError):
            homologacao.executar(self.u["gestor"], dict(acao="preparar", versao=0, **self.d.avaliar))
        self.assertFalse(implantacao._arquivo(self.op).exists())
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio)
        self.cliente.assert_not_called()

    def _avancar_janela(self):
        self.d.t += self.d.auditar["janela_s"]
        for nome, usuario in self.u.items():
            usuario.entrar(nome, self.d.senhas[nome])

    def _confirmar(self, chave="a"):
        def responder(*args, conferir):
            conferir("teste@example.invalid")
            return "sintetico", 0, 10, 2
        self.cliente.side_effect = responder
        self.assertEqual(self.cli.executar(self.envio | dict(chave=chave))["estado"], "confirmada")

    def _ampliacao_recusada(self):
        with self.assertRaises(PermissionError):
            self.d.acao("gestor", "preparar", **(self.d.avaliar | dict(percentual=100)))
        self.assertEqual(homologacao.executar(self.sup, dict(acao="estado"))["versao"], self.d.v)

    def test_ampliacao_sem_liberacao_sem_atividade_ou_sem_janela(self):
        self.aceitar()
        self._ampliacao_recusada()
        estado = implantacao.executar(self.sup, self.pedido)
        self.assertEqual(estado["observacao_ate"], self.d.t + self.d.auditar["janela_s"])
        self._avancar_janela()
        self._ampliacao_recusada()
        self.cliente.assert_not_called()
        self.assertEqual(self.cli.executar(self.envio)["estado"], "confirmada")
        # Uma resposta que não passou pela conferência final não comprova uso.
        self._ampliacao_recusada()

    def test_suspensao_e_troca_de_instalacao_nao_ampliam(self):
        self.aceitar()
        implantacao.executar(self.sup, self.pedido)
        self._confirmar()
        self._avancar_janela()
        with patch.object(implantacao, "instalacao", return_value="f"*64):
            self._ampliacao_recusada()
            with self.assertRaises(PermissionError):
                self.cli.executar(self.envio | dict(chave="b"))
        self.d.acao("supervisor", "suspender", motivo="rede")
        with self.assertRaises(ValueError):
            self.d.acao("gestor", "preparar", **(self.d.avaliar | dict(percentual=99)))

    def test_uso_incerto_bloqueia_ampliacao_mesmo_com_outro_confirmado(self):
        self.aceitar()
        implantacao.executar(self.sup, self.pedido)
        self._confirmar()
        self.cliente.side_effect = TimeoutError()
        self.assertEqual(self.cli.executar(self.envio | dict(chave="b"))["estado"], "incerta")
        self._avancar_janela()
        for papel in ("gestor", "supervisor", "auditor"):
            medicao = implantacao.executar(self.u[papel], dict(acao="estado"))["medicao"]
            self.assertEqual(medicao, dict(observados=1, pendentes=1, incertas=1))
        self.assertNotIn("medicao", implantacao.executar(self.op, dict(acao="estado")))
        self._ampliacao_recusada()

    def test_ampliacao_exige_reavaliacao_e_nova_liberacao(self):
        self.aceitar()
        implantacao.executar(self.sup,self.pedido)
        self._confirmar()
        self._ampliacao_recusada()
        self._avancar_janela()
        self.d.avaliar["percentual"] = 100
        self.d.revisao["data"] = "2026-12-15T12:00:00Z"
        self.aceitar()
        evidencia = homologacao.executar(self.sup, dict(acao="estado"))["observacao_anterior"]
        self.assertEqual((evidencia["liberados"], evidencia["observados"]), (1, 1))
        with self.assertRaises(PermissionError):
            self.cli.executar(self.envio | dict(chave="b"))
        self.pedido["operadores"].append("segundo")
        self.assertEqual(implantacao.executar(self.sup,self.pedido)["alcance"],2)
        self._confirmar("b")
        self.assertEqual(self.cliente.call_count, 2)

    def test_treino_sem_ativacao(self):
        self.d.avaliar.update(modo="treino")
        self.d.percorrer()
        r = implantacao.executar(self.sup,dict(acao="estado"))
        self.assertEqual(r,dict(estado="treinamento",liberado=False,alcance=0))
        self.assertNotIn("operador",json.dumps(r))
        self.assertEqual(self.cli.executar(self.envio)["estado"],"confirmada")


def navegador(destino):
    """Exercita o supervisor no servidor local, com uma avaliação sintética em pasta descartável."""
    from pathlib import Path
    import shutil
    import subprocess
    from threading import Thread
    import estudio
    if not __debug__:
        raise RuntimeError("O ensaio requer as verificações Python.")
    fonte = (Path(__file__).parents[1]/"ensaios/estudio.cjs").read_text("utf8")
    apoio = fonte[:fonte.index("async function accessibility()")]
    inicio = fonte[fonte.index("async function main(){"):fonte.index(" await accessibility();")]
    inicio = inicio.replace("const url=fs.readFileSync(0,'utf8').trim();",
                            "const {url,senha}=JSON.parse(fs.readFileSync(0,'utf8'));")
    roteiro = r"""
 await click('go:company');
 await wait("!!$('emp-login')");
 const d={organizacao:'empresa',projeto:'alpha',usuario:'supervisor',senha};
 await js("(()=>{const f=$('emp-login');for(const [k,v] of Object.entries("+JSON.stringify(d)+"))f.elements[k].value=v;f.requestSubmit()})()");
 await wait("!!$('emp-sair')");
 await js("document.querySelector('nav [data-area=operacao]').click()");
 await wait("!!document.querySelector('[data-operacao=piloto]')");
 const marcar=async i=>js("document.querySelectorAll('#emp-detalhes form input')["+i+"].click()");
 const habilitado="!$('emp-detalhes').querySelector('form button').disabled";
 await check('sem consentimento','!('+habilitado+')');
 await marcar(0);await marcar(2);
 await check('uma vaga',habilitado);
 await marcar(1);await check('duas pessoas excedem','!('+habilitado+')');
 await marcar(1);
 for(const w of [320,1440]){
   await size(w,940);
   await check('largura '+w,"$('emp-detalhes').scrollWidth<=$('emp-detalhes').clientWidth+2&&document.documentElement.scrollWidth<=innerWidth");
 }
 const foto=async nome=>{
  const r=await send('Page.captureScreenshot',{format:'png'});
  fs.writeFileSync(path.join(out,nome+'.png'),Buffer.from(r.data,'base64'));
 };
 await foto('operacao');
 await js("$('emp-detalhes').querySelector('form button').click()");
 await wait("$('emp-detalhes').textContent.includes('Operadores incluídos')");
 await check('liberacao confirmada',"!$('emp-detalhes').querySelector('form')&&$('emp-detalhes').textContent.includes('1 de 2')");
 await foto('liberacao');
 await js("$('emp-detalhes').querySelector('[data-area=diario]').click()");
 await wait("!!document.querySelector('form[data-diario=incidente]')");
 await js("(()=>{const f=document.querySelector('form[data-diario=incidente]');f.closest('details').open=true;f.elements.motivo.value='rede';f.elements.confirmar.checked=true;f.requestSubmit()})()");
 await wait("!!document.querySelector('[data-diario-estado=incidente]')");
 await js("document.querySelector('nav [data-area=operacao]').click()");
 await wait("!!document.querySelector('[data-operacao=incidente]')");
 await check('alerta local', "$('emp-detalhes').textContent.includes('Alerta de rede')&&!$('emp-detalhes').querySelector('form')");
 await foto('incidente');
 await check('runtime',String(err.length===0));
}
"""
    fim = fonte[fonte.index("main().then"):]
    _PROCESSO = subprocess.Popen
    caso = Implantacao()
    try:
        caso.setUp()
        caso.aceitar()
        pasta = caso.d.raiz
        # O relógio do teste de núcleo é controlado. A sessão do navegador é real.
        pasta_saida = destino or pasta
        if destino:
            destino.mkdir(exist_ok=False)
        script = pasta / "operacao.cjs"
        script.write_text(apoio + inicio + roteiro + fim, "utf8")
        with estudio.Estudio(estudio.preparar(pasta / "dados"), projetos=pasta) as servidor:
            th = Thread(target=servidor.atender)
            th.start()
            try:
                dados = dict(url=servidor.origem + "/#" + servidor.chave, senha=caso.d.senhas["supervisor"])
                with patch("subprocess.Popen", _PROCESSO):
                    r = subprocess.run([shutil.which("node.exe"), str(script), estudio.navegador(),
                                        str(pasta / "perfil"), str(pasta_saida)],
                                       input=json.dumps(dados).encode(), cwd=pasta, stderr=subprocess.DEVNULL, timeout=180)
                assert r.returncode == 0
            finally:
                servidor.fim = True
                th.join()
    finally:
        caso.doCleanups()


if __name__ == "__main__":
    from argparse import ArgumentParser
    from pathlib import Path
    cli = ArgumentParser()
    cli.add_argument("--capturas", type=Path)
    navegador(cli.parse_args().capturas)
