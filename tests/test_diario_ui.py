"""Roteiro do diário pela mesma fronteira acionada pelo navegador, sem dados reais."""
from base64 import b64encode
import json
from unittest import TestCase
from unittest.mock import patch

from tests import test_homologacao16 as base
from apps.studio.diario_ui import executar
from packages.orchestration.fila import Fila


def anexar(**itens):
    return {nome: b64encode(dados).decode("ascii") for nome, dados in itens.items()}


class DiarioTeste(TestCase):
    setUp = base.HomologacaoTeste.setUp

    def registrar(self, papel, acao, **campos):
        pedido = dict(acao=acao, versao=self.v, **campos)
        evento = executar(self.usuarios[papel], pedido)
        self.assertEqual(evento["versao"], self.v + 1)
        self.assertFalse(evento["implantado"] or evento["aceite_registrado"])
        self.v += 1
        return evento

    def test_rota_completa_sem_devolver_arquivos(self):
        gesto = self.usuarios["gestor"]
        inicial = executar(gesto, dict(acao="estado"))
        self.assertEqual({p["papel"] for p in inicial["responsaveis"]}, {"operador", "auditor", "supervisor"})
        self.assertNotIn("responsaveis", executar(self.usuarios["operador"], dict(acao="estado")))
        self.registrar("gestor", "preparar", **self.avaliar, confirmar=True)
        self.registrar("operador", "iniciar")
        self.t += 31
        self.registrar("operador", "concluir", erros=0, dificuldades=[])
        conferencia = self.registrar("auditor", "conferir", confirmar=True, custo_micros_usd=0,
            arquivos=anexar(relatorio=self.html, avaliacao=json.dumps(self.revisao).encode()))
        self.assertEqual(conferencia["conferencia"]["ensaio"]["teste"], 4)
        self.assertNotIn("avaliacao", conferencia["conferencia"])
        self.assertFalse(conferencia["conferencia"]["ensaio"]["ativada"])
        resultado = self.registrar("auditor", "auditar", confirmar=True,
                                  arquivos=anexar(**self.provas), **self.auditar)
        self.assertEqual(resultado["pendencias"], [])
        self.assertNotIn("provas", resultado)
        self.registrar("supervisor", "decidir", decisao="aceitar", confirmar=True)
        historia = executar(gesto, dict(acao="estado", evento=6))
        self.assertEqual(historia["estado"], "piloto")
        self.assertNotIn("responsaveis", historia)
        for proibido in ("produto-restrito", "nota-privada", "equipe", "arquivos", "escopo"):
            self.assertNotIn(proibido, json.dumps(historia))

    def test_importacao_e_acesso(self):
        g = self.usuarios["gestor"]
        a = self.usuarios["auditor"]
        pedido = dict(acao="conferir", versao=0, custo_micros_usd=None, confirmar=True)
        with patch("apps.studio.diario_ui._arquivos", side_effect=AssertionError):
            with self.assertRaises(PermissionError):
                executar(g, pedido)
            with self.assertRaises(PermissionError):
                executar(Fila(self.raiz, "empresa", "alpha", existente=True, relogio=lambda:self.t), pedido)
        with patch("packages.enterprise.homologacao.executar", side_effect=AssertionError):
            for anexos in (None, {}, dict(relatorio="../arquivo", avaliacao="AAAA"),
                           dict(relatorio="AQ==", avaliacao="Zh=="),
                           anexar(relatorio=b"x", avaliacao=b"x"*16385),
                           anexar(relatorio=b"x"*(2**20+1), avaliacao=b"x"),
                           anexar(relatorio=b"x", avaliacao=b"x", auxiliar=b"x")):
                with self.assertRaises(ValueError):
                    executar(a, dict(pedido, arquivos=anexos))
            with self.assertRaises(ValueError):
                executar(g, dict(acao="estado", arquivos={}))
            with self.assertRaises(ValueError):
                executar(g, dict(acao="preparar", versao=0, confirmar=1, **self.avaliar))
        self.assertEqual(executar(g, dict(acao="estado"))["versao"], 0)

    def test_passos_retomados_e_previa_vinculada(self):
        self.registrar("gestor", "preparar", **self.avaliar, confirmar=True)
        self.registrar("operador", "iniciar")
        for i, etapa in enumerate(("responsavel", "fonte", "tentativa", "retomada", "decisao")):
            self.t += 2 + i
            campos = dict(etapa=etapa, erros=int(i == 1), dificuldade=i == 1)
            if i == 4:
                campos["decisao"] = "corrigir"
            r = self.registrar("operador", "passo", **campos)
            if not i:
                with self.assertRaises(ValueError):
                    self.registrar("operador", "concluir", erros=0, dificuldades=[])
                with self.assertRaises(ValueError):
                    self.registrar("operador", "passo", **campos)
                f = self.usuarios["operador"]
                f.sair()
                f = Fila(self.raiz, "empresa", "alpha", existente=True, relogio=lambda:self.t)
                f.entrar("operador", self.senhas["operador"])
                self.usuarios["operador"] = f
                self.assertEqual(executar(f, dict(acao="estado"))["passos"], r["passos"])
        self.assertEqual(r["percurso"], dict(segundos=20, erros=1, dificuldades=["fonte"], indicacao="corrigir"))
        self.assertEqual([p["segundos"] for p in r["passos"]], [2,3,4,5,6])
        arquivos = anexar(relatorio=self.html, avaliacao=json.dumps(self.revisao).encode())
        pedido = dict(acao="prever", versao=self.v, custo_micros_usd=None, confirmar=True, arquivos=arquivos)
        auditor = self.usuarios["auditor"]
        with self.assertRaises(PermissionError):
            executar(self.usuarios["gestor"], pedido)
        with patch("packages.enterprise.homologacao.ensaiar", side_effect=AssertionError):
            previa = executar(auditor, pedido)
        self.assertEqual(previa["versao"], self.v)
        resumo = previa["conferencia"]
        self.assertEqual(resumo["cobertura_bp"], 10000)
        self.assertNotIn("ensaio", resumo)
        self.assertNotIn("conferencia", executar(auditor, dict(acao="estado")))
        vinculo = resumo["previa"]
        self.assertNotIn("nota-privada", json.dumps(previa))
        self.assertNotIn("produto-restrito", json.dumps(previa))
        gravar = dict(pedido, acao="conferir", previa=vinculo)
        adulterado = anexar(relatorio=self.html, avaliacao=json.dumps(dict(self.revisao, segundos=90)).encode())
        for alteracao in (dict(arquivos=adulterado), dict(custo_micros_usd=0), dict(versao=0), dict(previa="b"*64)):
            with self.assertRaises(ValueError):
                executar(auditor, dict(gravar, **alteracao))
        final = executar(auditor, gravar)
        self.v += 1
        self.assertNotIn("previa", final["conferencia"])
        self.assertEqual(final["conferencia"]["ensaio"]["impedimentos"], ["ganho"])
        self.assertNotIn(vinculo, json.dumps(final))
        resultado = self.registrar("auditor", "auditar", confirmar=True, arquivos=anexar(**self.provas), **self.auditar)
        self.assertEqual(set(resultado["pendencias"]), {"percurso", "indicacao", "custo"})
        with self.assertRaises(ValueError):
            self.registrar("supervisor", "decidir", decisao="aceitar", confirmar=True)
        self.registrar("supervisor", "decidir", decisao="corrigir", confirmar=True)

    def test_separacao_incidente_e_concorrencia(self):
        self.registrar("gestor", "preparar", **self.avaliar, confirmar=True)
        self.registrar("operador", "incidente", motivo="rede", confirmar=True)
        with self.assertRaises(ValueError):
            executar(self.usuarios["auditor"], dict(acao="resolver", versao=1, perda_s=0,
                     arquivos=anexar(recuperacao=b"ok"), confirmar=True))
        with self.assertRaises(ValueError):
            self.registrar("operador", "iniciar")
        self.t += 62
        fim = self.registrar("auditor", "resolver", perda_s=0, arquivos=anexar(recuperacao=b"ok"), confirmar=True)
        self.assertEqual(fim["estado"], "suspensa")
        self.assertFalse(fim["dentro_das_metas"])
        self.assertNotIn("resolucao", fim)
        self.usuarios["gestor"].operador("suspender", "auditor")
        with self.assertRaises(PermissionError):
            executar(self.usuarios["auditor"], dict(acao="estado"))
        declarados = executar(self.usuarios["gestor"], dict(acao="estado"))["responsaveis"]
        self.assertNotIn("auditor", {r["papel"] for r in declarados})


def navegador():
    """Teste opcional no Edge com dados sintéticos e sem conexão com clientes de IA."""
    from pathlib import Path
    import os
    import shutil
    import subprocess
    from threading import Thread
    import estudio

    if not __debug__:
        raise RuntimeError("Habilite as verificações Python.")
    fonte = (Path(__file__).parents[1]/"ensaios/estudio.cjs").read_text("utf8")
    apoio = fonte[:fonte.index("async function accessibility()")]
    apoio = "const dados=JSON.parse(process.env.WOLF_DIARIO_TESTE);delete process.env.WOLF_DIARIO_TESTE;\n" + apoio
    inicio = fonte[fonte.index("async function main(){"):fonte.index(" await accessibility();")]
    inicio = inicio.replace("const url=fs.readFileSync(0,'utf8').trim();",
                            "const {url,senhas}=dados;"
                            "const anexos=JSON.parse(fs.readFileSync('anexos.json','utf8'));")
    inicio = inicio.replace("await new Promise(resolve=>ws.onopen=resolve);",
                            "await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;ws.onclose=reject});")
    roteiro = r"""
 await click('go:company');
 const login=async usuario=>{
   console.log('Perfil',usuario);
   if(await js("!!$('emp-sair')"))await js("$('emp-sair').click()");
   await wait("!!$('emp-login')");
   const d={organizacao:'empresa',projeto:'alpha',usuario,senha:senhas[usuario]};
   await js("(()=>{const f=$('emp-login');for(const [k,v] of Object.entries("+JSON.stringify(d)+"))f.elements[k].value=v;f.requestSubmit()})()");
   await wait("!!$('emp-sair')");
   await js("document.querySelector('nav [data-area=diario]').click()");
 };
 const form=k=>"document.querySelector('form[data-diario="+k+"]')";
 const abrir=async k=>wait('!!'+form(k));
 const enviar=async(k,d)=>{
   console.log('Etapa',k);
   await abrir(k);
   await js("(()=>{const f="+form(k)+";for(const [k,v] of Object.entries("+JSON.stringify(d)+")){const t=f.elements[k];if(t.type==='checkbox')t.checked=v;else t.value=v}if(!f.checkValidity())throw Error('form');f.requestSubmit()})()");
 };
 const layout=async k=>{
   for(const w of [320,1440]){
     await size(w,850);
     await check(k+' '+w,"$('emp-detalhes').scrollWidth<=$('emp-detalhes').clientWidth+2&&document.documentElement.scrollWidth<=innerWidth");
   }
 };
 await login('operador');
 await enviar('iniciar',{});
 for(let i=0;i<5;i++){
   const etapa=(i+1)+' de 5';
   await wait("$('emp-detalhes').innerText.includes('"+etapa+"')");
   if(i===1){
     await login('operador');
     await abrir('passo');
     await check('retomada',"$('emp-detalhes').innerText.includes('2 de 5')");
   }
   if(i===4)await layout('decisao');
   await enviar('passo',i===4?{erros:0,decisao:'prosseguir'}:{erros:0});
 }
 await wait("!!document.querySelector('[data-diario-estado=observada]')");
 await login('auditor');
 await abrir('prever');
 await js("(()=>{const f="+form('prever')+";for(const [k,b] of Object.entries("+JSON.stringify(anexos)+")){const t=new DataTransfer();t.items.add(new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],k));f.elements[k].files=t.files}})()");
 await enviar('prever',{confirmar:true});
 await abrir('conferir');
 await check('custo desconhecido',"$('emp-detalhes').innerText.includes('Desconhecido')");
 await layout('previa');
 await js("(()=>{const c="+form('conferir')+".elements.custo;c.value='0';c.dispatchEvent(new Event('input',{bubbles:true}))})()");
 await check('previa removida','!!'+form('prever')+'&&!'+form('conferir'));
 await enviar('prever',{});
 await abrir('conferir');
 await check('sem aceite implicito',"!"+form('conferir')+".elements.revisado.checked");
 await enviar('conferir',{revisado:true});
 await abrir('auditar');
 await check('criterios',"$('emp-detalhes').innerText.includes('Sem ganho de acertos')");
 await layout('resultado');
 await check('runtime',String(err.length===0));
}
"""
    fim = fonte[fonte.index("main().then"):]
    caso = base.HomologacaoTeste()
    try:
        caso.setUp()
        caso.acao("gestor", "preparar", **caso.avaliar)
        pasta = caso.raiz
        script = pasta / "diario.cjs"
        script.write_text(apoio + inicio + roteiro + fim, "utf8")
        with (patch("packages.providers.assinaturas._cliente", side_effect=AssertionError),
              estudio.Estudio(estudio.preparar(pasta / "dados"), projetos=pasta) as servidor):
            th = Thread(target=servidor.atender)
            th.start()
            try:
                dados = dict(url=servidor.origem + "/#" + servidor.chave, senhas=caso.senhas)
                anexos = anexar(relatorio=caso.html, avaliacao=json.dumps(caso.revisao).encode())
                (pasta/"anexos.json").write_text(json.dumps(anexos), "utf8")
                r = subprocess.run([shutil.which("node.exe"), str(script), estudio.navegador(),
                                    str(pasta / "perfil"), str(pasta)],
                                   env={**os.environ, "WOLF_DIARIO_TESTE":json.dumps(dados)},
                                   cwd=pasta, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                assert r.returncode == 0
            finally:
                servidor.fim = True
                th.join()
    finally:
        caso.doCleanups()


if __name__ == "__main__":
    navegador()
