"""Integração do painel de contas com projetos temporários e clientes substituídos."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from apps.studio.contas_ui import executar
from packages.orchestration.fila import Fila


_PAR = dict(grupo="equipe", agente="lia")
_TURNO = dict(_PAR, missao="m1", chave="um")
_CONTA = "ref-0123456789abcdef"
_PROPOSTA = dict(_PAR, acao="propor", provedor="codex", modelo="modelo-a", conta=_CONTA,
                 capacidade=4, qualidade=80, versao=0, dias=1, confirmar=True)
_APROVACAO = dict(_PAR, acao="atestar", versao=1, evidencia="a" * 64, confirmar=True)
_ENVIO = dict(_TURNO, versao=2, acao="enviar", dispositivo="pc", complexidade=1, qualidade=75,
              texto="pergunta-sintetica", teto=200, confirmar=True, sem_excedente=True, mostrar=False)
_LIMITE = dict(acao="limitar", periodo="dia", turnos=1, tokens=None, micros=None, filtro={}, confirmar=True)
_SONDA = dict(_PAR, acao="verificar", confirmar=True, versao=2)
_PAINEL = dict(acao="franquias")


class PainelContas(TestCase):
    def setUp(self):
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.catalogo = self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt",
            side_effect=lambda **kw: ("titular@example.invalid", ["modelo-a"]) if kw else ["modelo-a"]))
        self.cliente = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                               return_value=("texto-sintetico", 0, 6, 7)))
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.t = 1704067200
        senha = token_urlsafe(24)

        def abrir(projeto="alpha"):
            return Fila(self.raiz, "empresa", projeto, relogio=lambda: self.t)

        self.admin = abrir("administracao")
        self.admin.proteger("admin", senha)
        self.gestor = abrir()
        self.gestor.proteger("gestor", senha)
        for papel in ("operador", "supervisor", "auditor"):
            self.gestor.operador("criar", papel, papel, senha)
            f = abrir()
            f.entrar(papel, senha)
            setattr(self, papel, f)
        self.anonimo = abrir()

    def vincular(self):
        self.assertEqual(executar(self.operador, dict(_PAR, acao="estado")), {"estado": "livre", "versao": 0})
        self.assertEqual(executar(self.operador, _PROPOSTA)["versao"], 1)
        self.assertEqual(executar(self.supervisor, _APROVACAO)["estado"], "ativa")
        executar(self.admin, _LIMITE)

    def test_franquia_sem_inferencia_ou_expor_titular(self):
        self.vincular()
        p = dict(_PAR, acao="verificar", confirmar=True, versao=2)
        self.catalogo.reset_mock()
        for campo in (dict(versao=1),dict(confirmar=False)):
            with self.assertRaises(ValueError):
                executar(self.operador, p | campo)
        self.catalogo.assert_not_called()
        self.catalogo.side_effect = [("titular@example.invalid", ["modelo-a"], [67, 82]),
                                    ("outro@example.invalid", ["modelo-a"], [40])]
        self.assertEqual(executar(self.operador, p), dict(verificada=True, percentuais_livres=[67,82], instante=self.t))
        with self.assertRaises(ValueError):
            executar(self.operador, p)
        self.cliente.assert_not_called()

    def test_franquias_no_mesmo_livro_com_teto_e_atualidade(self):
        self.vincular()
        outro = dict(agente="rui")
        executar(self.operador, _PROPOSTA | outro)
        executar(self.supervisor, _APROVACAO | outro)
        executar(self.gestor, dict(_LIMITE, periodo="semana", tokens=200, filtro=_PAR))
        self.catalogo.reset_mock()
        self.catalogo.side_effect = [("titular@example.invalid", ["modelo-a"], [67, 82]),
                                    ("titular@example.invalid", ["modelo-a"], [68])]
        self.assertEqual(executar(self.gestor, _PAINEL)["vinculos"], [])
        executar(self.operador, _SONDA)
        executar(self.operador, _SONDA | outro)
        for f in (self.anonimo, self.operador, self.supervisor):
            with self.assertRaises(PermissionError):
                executar(f, _PAINEL)
        with self.assertRaises(ValueError):
            executar(self.auditor, dict(_PAINEL, projeto="outro"))
        self.assertEqual(executar(self.admin, _PAINEL)["vinculos"], [])
        r = executar(self.auditor, _PAINEL)
        self.assertTrue(r["limite_geral"])
        self.assertEqual([l["agente"] for l in r["vinculos"]], ["rui", "lia"])
        self.assertEqual([l["tokens"] for l in r["vinculos"]], [None, 200])
        self.assertEqual([l["turnos"] for l in r["vinculos"]], [1, 1])
        self.assertEqual(r["vinculos"][1]["percentuais_livres"], [67, 82])
        self.assertNotIn("identidade", str(r))
        self.assertNotIn("example.invalid", str(r))
        self.t += 300
        for l in executar(self.gestor, _PAINEL)["vinculos"]:
            self.assertEqual(l["estado"], "antiga")
            self.assertIsNone(l["percentuais_livres"])
        self.assertEqual(self.catalogo.call_count, 2)
        self.cliente.assert_not_called()

    def test_franquia_refaz_limites_e_oculta_medicao_apos_envio_e_suspensao(self):
        self.vincular()
        executar(self.gestor, dict(_LIMITE, periodo="mes", tokens=200, filtro=_PAR))
        self.catalogo.side_effect = lambda **kw: (("titular@example.invalid", ["modelo-a"], [67, 82])
                                                  if kw.get("medir") else ("titular@example.invalid", ["modelo-a"]))
        executar(self.operador, _SONDA)
        executar(self.operador, _ENVIO)
        self.catalogo.side_effect = AssertionError
        r, = executar(self.auditor, _PAINEL)["vinculos"]
        self.assertEqual((r["estado"], r["percentuais_livres"]), ("atividade", None))
        self.assertEqual((r["turnos"], r["tokens"]), (0, 187))
        self.gestor.operador("suspender", "supervisor")
        self.gestor.operador("reativar", "supervisor")
        self.assertEqual(executar(self.auditor, _PAINEL)["vinculos"], [])
        self.cliente.assert_called_once()

    def test_nova_falha_revogacao_e_troca_de_projeto(self):
        self.vincular()
        self.catalogo.side_effect = [("titular@example.invalid", ["modelo-a"], [67]),
                                    ("outro@example.invalid", ["modelo-a"], [67])]
        executar(self.operador, _SONDA)
        with self.assertRaises(ValueError):
            executar(self.operador, _SONDA)
        r, = executar(self.gestor, _PAINEL)["vinculos"]
        self.assertEqual((r["estado"], r["percentuais_livres"]), ("falha", None))
        cache, = self.raiz.glob("franquias-*.bin")
        self.assertNotIn(b"example.invalid", cache.read_bytes())
        self.assertNotIn(b"equipe", cache.read_bytes())
        from apps.studio.contas_ui import _arquivo
        _arquivo(self.admin).write_bytes(cache.read_bytes())
        with self.assertRaises(ValueError):
            executar(self.admin, _PAINEL)
        executar(self.supervisor, dict(_SONDA, acao="revogar"))
        self.assertEqual(executar(self.auditor, _PAINEL)["vinculos"], [])
        self.cliente.assert_not_called()

    def test_assinatura_sem_percentual_nem_limite_geral(self):
        with (patch("packages.providers.claude._conta", return_value="titular@example.invalid"),
              patch("packages.providers.claude._cliente"), patch("packages.providers.claude._ambiente")):
            executar(self.operador, dict(_PROPOSTA, modelo="sonnet", provedor="claude-code"))
            executar(self.supervisor, _APROVACAO)
            executar(self.operador, _SONDA)
        executar(self.gestor, dict(_LIMITE, filtro=_PAR))
        painel = executar(self.auditor, _PAINEL)
        self.assertFalse(painel["limite_geral"])
        r, = painel["vinculos"]
        self.assertEqual((r["estado"], r["percentuais_livres"], r["turnos"]), ("sem_medicao", None, None))
        self.cliente.assert_not_called()

    def test_recusa_antes_de_consultar_cliente(self):
        for campo in (dict(confirmar=1), dict(provedor="antigravity"), dict(identidade="a"*64),
                      dict(prova={}), dict(conta="email"), dict(versao=True), dict(organizacao="outra")):
            with self.assertRaises(ValueError):
                executar(self.operador, _PROPOSTA | campo)
        for f in (self.anonimo, self.gestor, self.supervisor, self.auditor):
            for pedido in (_PROPOSTA, dict(acao="modelos", provedor="codex", confirmar=True)):
                with self.assertRaises(PermissionError):
                    executar(f, pedido)
        self.catalogo.assert_not_called()
        self.cliente.assert_not_called()
        self.assertEqual(executar(self.operador, dict(acao="modelos", provedor="codex", confirmar=True)),
                         {"provedor": "codex", "modelos": ["modelo-a"]})

    def test_turno_confirmado_oculto_e_chave_imutavel(self):
        self.vincular()
        self.assertEqual(executar(self.gestor, dict(_PAR, acao="estado"))["rota"]["modelo"], "modelo-a")
        for campo in (dict(sem_excedente=False), dict(versao=1), dict(mostrar=1), dict(dados="internos")):
            with self.assertRaises(ValueError):
                executar(self.operador, _ENVIO | campo)
        r = executar(self.operador, _ENVIO)
        self.assertNotIn("texto", r)
        self.assertEqual(r["tokens"], 13)
        self.catalogo.side_effect = AssertionError
        self.assertEqual(executar(self.operador, _ENVIO), r)
        self.assertEqual(executar(self.operador, dict(_TURNO, acao="consultar", versao=2, mostrar=True))["texto"],
                         "texto-sintetico")
        with self.assertRaises(ValueError):
            executar(self.operador, dict(_ENVIO, texto="outro"))
        self.cliente.assert_called_once()
        for arquivo in self.raiz.rglob("*.sqlite"):
            dados = arquivo.read_bytes()
            for valor in (b"titular@example.invalid", b"pergunta-sintetica", b"texto-sintetico"):
                self.assertNotIn(valor, dados)

    def test_consumo_por_escopo_e_revogacao(self):
        self.vincular()
        for pessoa, pedido in ((self.admin, dict(_LIMITE, filtro=_PAR)),
                               (self.gestor, dict(_LIMITE, filtro=dict(projeto="outra")))):
            with self.assertRaises(ValueError):
                executar(pessoa, pedido)
        with self.assertRaises(PermissionError):
            executar(self.auditor, _LIMITE)
        executar(self.gestor, dict(_LIMITE, periodo="semana", tokens=200, filtro=_PAR))
        executar(self.operador, _ENVIO)
        with self.assertRaises(ValueError):
            executar(self.operador, dict(_ENVIO, chave="deux"))
        uso = executar(self.auditor, dict(acao="consumo", filtro=_PAR))
        self.assertEqual(uso["disponiveis"]["turnos"], 0)
        self.assertIsNone(uso["franquia_externa"])
        self.assertIsNone(uso["periodos"]["dia"]["micros_comprovados"])
        executar(self.supervisor, dict(_PAR, acao="revogar", confirmar=True, versao=2))
        with self.assertRaises(ValueError):
            executar(self.operador, dict(_TURNO, acao="consultar", versao=2, mostrar=True))
        self.cliente.assert_called_once()

    def test_incerto_so_auditor_confere(self):
        self.vincular()
        self.cliente.side_effect = ValueError()
        for _ in range(2):
            self.assertEqual(executar(self.operador, _ENVIO)["estado"], "incerta")
        pedido = dict(_TURNO, acao="recibo")
        for f in (self.gestor, self.supervisor, self.operador):
            with self.assertRaises((PermissionError, ValueError)):
                executar(f, pedido)
        r = executar(self.auditor, pedido)
        self.assertNotIn("texto", r)
        self.assertEqual(r["politica"], 2)
        pedido = dict(_TURNO, acao="conciliar", versao=r["politica"], conta=r["conta"], provedor=r["provedor"],
                      referencia="b"*64, micros=0, tokens=None, confirmar=True)
        with self.assertRaises(ValueError):
            executar(self.auditor, dict(pedido, micros=None))
        r = executar(self.auditor, pedido)
        self.assertEqual((r["estado"], r["pago"], r["tokens"]), ("conciliada", 0, None))
        self.cliente.assert_called_once()



def navegador():
    """Prova opcional com a ponte HTTP, perfis descartáveis e assinatura substituída."""
    import shutil
    import subprocess
    from threading import Thread
    import estudio
    from packages.providers.consumo import Consumo

    if not __debug__:
        raise RuntimeError("Mantenha as verificações Python ativas.")
    # Reaproveita a abertura, a conexão local e o encerramento do ensaio do Estúdio.
    base = (Path(__file__).parents[1] / "ensaios/estudio.cjs").read_text("utf8")
    apoio = base[:base.index("async function accessibility()")]
    inicio = base[base.index("async function main(){"):base.index(" await accessibility();")]
    inicio = inicio.replace("const url=fs.readFileSync(0,'utf8').trim();",
                            "const [url,password]=fs.readFileSync(0,'utf8').trim().split('|');")
    roteiro = r"""
 await click('go:company');
 const field=async(k,v)=>js("(()=>{const q=document.getElementById('ct-"+k+"');q.value="+JSON.stringify(v)+";q.dispatchEvent(new Event('input',{bubbles:true}));})()");
 const tap=async k=>js("document.getElementById('ct-"+k+"').click()");
 const ready=async k=>wait("!document.getElementById('ct-"+k+"').disabled");
 const login=async user=>{
  await wait("!!$('emp-login')");
  await js("(()=>{const f=$('emp-login');f.elements.organizacao.value='empresa';f.elements.projeto.value='alpha';f.elements.usuario.value='"+user+"';f.elements.senha.value="+JSON.stringify(password)+";f.requestSubmit()})()");
  await wait("!!$('emp-sair')");
  await js("document.querySelector('nav [data-area=contas]').click()");
  await wait("!!$('ct-grupo')");
  await field('grupo','equipe');await field('agente','lia');
  await tap('estado');await ready('estado');
 };
 const sair=async()=>{await js("$('emp-sair').click()");await wait("!!$('emp-login')");await sleep(100)};
 const layout=async k=>{
  for(const w of [320,1440]) {
   await size(w,850);
   await check(k+' layout '+w,"$('ct-painel').scrollWidth<=$('ct-painel').clientWidth+2 && document.documentElement.scrollWidth<=innerWidth");
  }
 };
 await login('operador');
 await check('no consent by default', "!$('ct-nova').hidden&&!$('ct-confirmar-proposta').checked&&!$('ct-revisar')");
 await tap('modelos');await ready('modelos');
 await check('model', "$('ct-modelo').value==='modelo-a'");
 await field('conta','ref-0123456789abcdef');
 await layout('operator');
 await tap('confirmar-proposta'); await tap('propor');await ready('propor');
 await check('proposal', "$('ct-rota').innerText.includes('Aguardando')");
 await sair();await login('supervisor');
 await check('different role',"!$('ct-revisar').hidden&&!$('ct-enviar')");
 await field('evidencia','a'.repeat(64));await tap('confirmar-revisao');await tap('atestar');await ready('atestar');
 await check('approval', "$('ct-rota').innerText.includes('Ativa')");
 await layout('supervisor');
 await sair();await login('operador');
 await check('enabled',"!$('ct-turno').hidden");
 await tap('verificar');await ready('verificar');
 await check('snapshot', "$('ct-saldo').textContent.includes('67%')&&!$('ct-franquias')");
 await sair();await login('auditor');await tap('franquias');await ready('franquias');
 await check('read snapshot', "$('ct-medicoes').textContent.includes('67% livres')&&$('ct-medicoes').textContent.includes('1 turno ·')");
 await sair();await login('operador');
 await field('missao','m1');await field('chave','um');
 await js("$('ct-turno').querySelector('details').open=true");
 await field('dispositivo','pc');await field('teto',100);await field('texto','synthetic');
 await tap('sem-excedente');await tap('confirmar-envio');await js("$('ct-enviar').click();$('ct-enviar').click()");await ready('enviar');
 await check('one hidden', "$('ct-recebido').innerText.includes('Confirmada')&&!$('ct-recebido').innerText.includes('<img')&&!$('ct-texto').value");
 await tap('mostrar');await tap('consultar');await ready('consultar');
 await check('escaped', "$('ct-recebido').textContent.includes('<img')&&!$('ct-recebido').querySelector('img')");
 await field('agente','lia2');
 await check('previous cleared',"!$('ct-recebido').textContent&&$('ct-turno').hidden");
 await sair();await login('auditor');await field('missao','m1');await field('chave','um');await tap('recibo');await ready('recibo');
 await check('audit', "!$('ct-acerto').hidden&&!$('ct-mostrar')&&!$('ct-recebido').innerText.includes('<img')");
 await tap('franquias');await ready('franquias');
 await check('usage invalidates snapshot', "!$('ct-medicoes').textContent.includes('67%')&&$('ct-medicoes').textContent.includes('0 turnos')");
 await field('referencia','b'.repeat(64));await field('pago',0);await tap('confirmar-acerto');await tap('conciliar');await ready('conciliar');
 await check('settled', "$('ct-recebido').textContent.includes('Conciliada')");
 await tap('franquias');await ready('franquias');
 await layout('auditor');
 await sair();await login('supervisor');await tap('confirmar-revogacao');await tap('revogar');await ready('revogar');
 await check('revoked', "$('ct-rota').innerText.includes('Revogada')");
 await sair();await login('auditor');await tap('franquias');await ready('franquias');
 await check('revocation removes snapshot', "$('ct-medicoes').textContent.includes('Nenhuma consulta')");
 await sair();
 await check('runtime',String(err.length===0));
}
"""
    fim = base[base.index("main().then"):]
    with TemporaryDirectory(ignore_cleanup_errors=True) as t:
        pasta = Path(t)
        js = pasta / "prova.cjs"
        js.write_text(apoio + inicio + roteiro + fim, "utf8")
        projetos = pasta / "projetos"
        projetos.mkdir()
        senha = token_urlsafe(24)
        f = Fila(projetos, "empresa", "alpha")
        f.proteger("gestor", senha)
        for papel in ("operador", "supervisor", "auditor"):
            f.operador("criar", papel, papel, senha)
        f.sair()
        Consumo(projetos, "empresa").limitar("dia", 1)
        with (patch("packages.providers.assinaturas._cliente", side_effect=AssertionError),
              patch("packages.providers.assinaturas.modelos_chatgpt",
                    side_effect=lambda **kw: (("op@example.invalid", ["modelo-a"], [67]) if kw.get("medir")
                                              else ("op@example.invalid", ["modelo-a"]) if kw else ["modelo-a"])),
              patch("packages.providers.assinaturas.responder_chatgpt", return_value=("<img src=none>", 0, 7, 6)) as cliente,
              estudio.Estudio(estudio.preparar(pasta / "dados"), projetos=projetos) as servidor):
            th = Thread(target=servidor.atender)
            th.start()
            try:
                r = subprocess.run([shutil.which("node.exe"), str(js), estudio.navegador(),
                                    str(pasta / "perfil"), str(pasta)],
                                   input=(servidor.origem + "/#" + servidor.chave + "|" + senha).encode(),
                                   cwd=pasta, capture_output=True, timeout=180)
                print(r.stdout.decode("utf8", "replace"))
                assert r.returncode == 0 and r.stdout.count(b"OK ") == 23
                cliente.assert_called_once()
            finally:
                servidor.fim = True
                th.join()


if __name__ == "__main__":
    navegador()
