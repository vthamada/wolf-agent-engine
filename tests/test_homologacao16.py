"""Piloto descartável, sem dados de empresa nem aceite operacional."""
from contextlib import redirect_stdout
from hashlib import sha256
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.orchestration.fila import Fila
from integrations.olist.conferencia_estoque import relatorio
from packages.enterprise.homologacao import executar, main


class HomologacaoTeste(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.t = 1740000000
        self.usuarios = {}
        self.senhas = {}
        gestor = Fila(self.raiz, "empresa", "alpha", relogio=lambda:self.t)
        self.usuarios["gestor"] = gestor
        self.senhas["gestor"] = token_urlsafe(18)
        gestor.proteger("gestor", self.senhas["gestor"])
        for nome in ("operador", "auditor", "supervisor"):
            senha = token_urlsafe(18)
            self.senhas[nome] = senha
            gestor.operador("criar", nome, nome, senha)
            f = Fila(self.raiz, "empresa", "alpha", existente=True, relogio=lambda:self.t)
            f.entrar(nome,senha)
            self.usuarios[nome] = f
        self.v = 0
        t = "2026-12-14T12:00:00Z"
        linhas = [dict(sku="produto-restrito-"+str(i),variante="38",olist=0,ml=i%2,
                       motivo="comparavel",quando_olist=t,quando_ml=t) for i in range(12)]
        arquivo = self.raiz/"leitura.html"
        meta = relatorio(linhas, arquivo)
        self.html = arquivo.read_bytes()
        m = dict(acertos=12,omissoes=0,falsos_positivos=0,inconclusivos=0,pendentes=0)
        self.revisao = dict(referencia=meta["referencia"],decisao="aceitar",metricas=m,segundos=71,
                            data=t, observacoes="nota-privada",avaliacoes=["igual","divergente"]*6)
        self.avaliar = dict(modo="treino",operador="operador",auditor="auditor",supervisor="supervisor",
                            relatorio=sha256(self.html).hexdigest(),revisao="a"*40,percentual=10,
                            metas=dict(disponibilidade_bp=9950,rto_s=60,rpo_s=0,cobertura_bp=10000,tempo_s=90),
                            avaliar_regra=True)
        provas = ("treinamento","carga","rede","disco","restauracao","parada","suporte")
        self.auditar = dict(janela_s=1000, indisponivel_s=5, recuperacao_s=56, perda_s=0)
        self.provas = {k:k.encode() for k in provas}

    def acao(self, nome, acao, arquivos=None, **d):
        if acao == "auditar" and arquivos is None:
            arquivos = self.provas
        r=executar(self.usuarios[nome],dict(acao=acao,versao=self.v,**d),arquivos=arquivos)
        self.v=r["versao"]
        self.assertFalse(r["aceite_registrado"] or r["implantado"])
        return r

    def percorrer(self, erros=0, dificuldades=None):
        self.acao("gestor","preparar",**self.avaliar)
        self.acao("operador","iniciar")
        if self.avaliar["modo"] == "empresarial":
            for etapa in ("responsavel", "fonte", "tentativa", "retomada", "decisao"):
                self.t += 8
                r = self.acao("operador", "passo", etapa=etapa, erros=erros if etapa=="fonte" else 0,
                              dificuldade=etapa in (dificuldades or []),
                              **({"decisao": "prosseguir"} if etapa == "decisao" else {}))
            self.revisao["data"] = datetime.fromtimestamp(self.t, timezone.utc).isoformat()
        else:
            self.t += 40
            r=self.acao("operador","concluir",erros=erros,dificuldades=dificuldades or [])
        self.assertEqual(r["percurso"]["segundos"],40)

    def conferir(self,custo=0):
        return self.acao("auditor","conferir",(self.html,json.dumps(self.revisao).encode()),
                         custo_micros_usd=custo)

    def test_ondas_e_confidencialidade(self):
        with self.assertRaises(ValueError):
            self.acao("gestor","preparar",**dict(self.avaliar,percentual=100))
        self.percorrer()
        r=self.conferir()
        self.assertEqual(r["conferencia"]["ensaio"]["teste"],4)
        self.assertFalse(r["conferencia"]["ensaio"]["ativada"])
        self.assertEqual(r["conferencia"]["custo_micros_usd"],0)
        self.acao("auditor","auditar",**self.auditar)
        with self.assertRaises(PermissionError):
            self.acao("gestor","decidir",decisao="aceitar",confirmar=True)
        r=self.acao("supervisor","decidir",decisao="aceitar",confirmar=True)
        self.assertEqual(r["estado"],"piloto")
        self.avaliar["percentual"]=100
        self.percorrer()
        self.revisao["observacoes"]="outra nota"
        with self.assertRaises(ValueError):
            self.conferir()
        self.revisao["data"]="2026-12-14T14:00:00Z"
        self.conferir()
        self.acao("auditor","auditar",**self.auditar)
        r=self.acao("supervisor","decidir",decisao="aceitar",confirmar=True)
        self.assertEqual(r["estado"],"concluida")
        h=executar(self.usuarios["auditor"],dict(acao="estado",evento=6))
        self.assertEqual((h["estado"],h["evento"]["papel"]),("piloto","supervisor"))
        for f in self.raiz.rglob("*.sqlite"):
            for palavra in (b"nota-privada", b"produto-restrito-"):
                self.assertNotIn(palavra,f.read_bytes())

    def test_correcao_e_pendencias(self):
        self.percorrer(1,["tentativa"])
        with self.assertRaises(ValueError):
            self.acao("auditor","conferir",(self.html+b"x",json.dumps(self.revisao).encode()),custo_micros_usd=0)
        self.avaliar["avaliar_regra"]=False
        self.conferir(None)
        with self.assertRaises(ValueError):
            self.acao("auditor","auditar",dict(self.provas, rede=b""),**self.auditar)
        r=self.acao("auditor","auditar",**dict(self.auditar,perda_s=1,indisponivel_s=6))
        self.assertEqual(set(r["pendencias"]),{"disponibilidade","perda","percurso","custo"})
        with self.assertRaises(ValueError):
            self.acao("supervisor","decidir",decisao="aceitar",confirmar=True)
        self.acao("supervisor","decidir",decisao="corrigir",confirmar=True)
        self.percorrer()
        self.revisao["data"]="2026-12-14T14:00:00Z"
        self.revisao["decisao"]="interromper"
        self.revisao["avaliacoes"][0]="divergente"
        self.revisao["metricas"].update(acertos=11, falsos_positivos=0, omissoes=1)
        r=self.conferir()
        self.assertNotIn("ensaio",r["conferencia"])
        self.assertIn("referencia",self.acao("auditor","auditar",**self.auditar)["pendencias"])
        self.acao("supervisor","decidir",decisao="interromper",confirmar=True)

    def test_incidente_revogacao_versao(self):
        self.percorrer()
        self.conferir()
        self.acao("auditor","auditar",**self.auditar)
        self.usuarios["gestor"].operador("suspender","operador")
        with self.assertRaises(PermissionError):
            self.acao("supervisor","decidir",decisao="aceitar",confirmar=True)
        self.acao("auditor","incidente",motivo="rede")
        self.t+=61
        r=self.acao("auditor","resolver",{"recuperacao":b"recuperada"},perda_s=0)
        self.assertFalse(r["dentro_das_metas"])
        self.assertEqual(r["estado"],"suspensa")
        with self.assertRaises(ValueError):
            executar(self.usuarios["supervisor"],dict(acao="decidir",versao=5,decisao="aceitar",confirmar=True))
        outro=Fila(self.raiz,"outra","alpha",relogio=lambda:self.t)
        outro.proteger("gestor",token_urlsafe(18))
        self.assertEqual(executar(outro,dict(acao="estado"))["estado"],"inicial")
        sem=Fila(self.raiz,"empresa","alpha",existente=True,relogio=lambda:self.t)
        with self.assertRaises(PermissionError):
            executar(sem,dict(acao="estado"))

    def test_cli(self):
        self.percorrer()
        a,b = self.raiz/"pedido.json", self.raiz/"avaliacao.json"
        a.write_text(json.dumps(dict(acao="conferir",versao=self.v,custo_micros_usd=0)))
        b.write_text(json.dumps(self.revisao))
        with (patch("sys.stdin.isatty",return_value=True),patch("getpass.getpass",return_value=self.senhas["auditor"]),
              redirect_stdout(StringIO()) as saida):
            main([str(self.raiz),"empresa","alpha","auditor",str(a),"--relatorio",str(self.raiz/"leitura.html"),
                  "--avaliacao",str(b)])
        self.assertEqual(json.loads(saida.getvalue())["estado"],"conferida")
        self.assertNotIn("nota-privada",saida.getvalue())
        a.write_text(json.dumps(dict(acao="auditar",versao=self.v+1,**self.auditar)))
        for k, prova in self.provas.items():
            (self.raiz/(k+".txt")).write_bytes(prova)
        with (patch("sys.stdin.isatty",return_value=True),patch("getpass.getpass",return_value=self.senhas["auditor"]),
              redirect_stdout(StringIO()) as saida):
            main([str(self.raiz),"empresa","alpha","auditor",str(a),"--provas",str(self.raiz)])
        r=json.loads(saida.getvalue())
        self.assertEqual(r["provas"]["rede"],sha256(self.provas["rede"]).hexdigest())
        self.assertEqual(r["pendencias"],[])

    def test_triagem_com_ganho_e_treino_de_classe_unica(self):
        self.percorrer()
        # Prova com as duas classes. O treino só vê igualdade.
        self.revisao.update(decisao="corrigir", avaliacoes=["divergente"]+["igual"]*11)
        self.revisao["metricas"].update(acertos=5, omissoes=1, falsos_positivos=6)
        r = self.conferir()
        ensaio = r["conferencia"]["ensaio"]
        self.assertTrue(ensaio["ambas_classes"])
        self.assertGreater(ensaio["candidata"]["acertos"], ensaio["referencia"]["acertos"])
        self.assertEqual(ensaio["impedimentos"], ["classes_treino"])
        self.assertFalse(ensaio["recomendar_revisao"] or ensaio["ativada"])

    def test_percurso_empresarial_exige_registro_de_cada_etapa(self):
        self.acao("gestor", "preparar", **dict(self.avaliar, modo="empresarial"))
        self.acao("operador", "iniciar")
        self.t += 20
        with self.assertRaises(ValueError):
            self.acao("operador", "concluir", erros=0, dificuldades=[])
        self.assertEqual(executar(self.usuarios["gestor"], dict(acao="estado"))["estado"], "observacao")

    def test_conferencia_futura_recusada_na_previa_e_na_gravacao(self):
        self.avaliar["modo"] = "empresarial"
        self.percorrer()
        self.revisao["data"] = datetime.fromtimestamp(self.t + 1, timezone.utc).isoformat()
        for acao in ("prever", "conferir"):
            with self.assertRaises(ValueError):
                self.acao("auditor", acao, (self.html, json.dumps(self.revisao).encode()), custo_micros_usd=0)
        self.t += 1
        self.assertEqual(self.conferir()["estado"], "conferida")

    def test_interrupcao_ou_tempo_ausente_nao_aciona_evolution(self):
        for d in (dict(decisao="interromper"), dict(decisao="corrigir", segundos=0)):
            with self.subTest(d=d):
                self.percorrer()
                self.revisao.update(**d)
                with patch("packages.enterprise.homologacao.ensaiar", side_effect=AssertionError):
                    self.assertNotIn("ensaio", self.conferir()["conferencia"])
                self.acao("auditor", "auditar", **self.auditar)
                self.acao("supervisor", "decidir", decisao="corrigir", confirmar=True)
                self.revisao["data"] = "2026-12-14T14:00:00Z"

    def test_referencia_incompleta_e_tempo_zero(self):
        self.avaliar["modo"] = "empresarial"
        self.percorrer()
        self.revisao.update(decisao="pendente", segundos=0)
        self.revisao["avaliacoes"][0] = ""
        self.revisao["metricas"].update(acertos=11, pendentes=1)
        with patch("packages.enterprise.homologacao.ensaiar", side_effect=AssertionError):
            resumo = self.conferir()["conferencia"]
        self.assertNotIn("ensaio", resumo)
        self.assertEqual(resumo["cobertura_bp"], 9166)
        auditoria = self.acao("auditor", "auditar", **self.auditar)
        self.assertEqual(set(auditoria["pendencias"]), {"tempo_manual", "referencia", "cobertura"})
        with self.assertRaises(ValueError):
            self.acao("supervisor", "decidir", decisao="aceitar", confirmar=True)

    def test_recomendacao_independente_de_aceite_e_promocao(self):
        self.percorrer()
        # Ambas as classes no treino e no teste. A regra inversa acerta os quatro pares reservados.
        self.revisao.update(decisao="corrigir", avaliacoes=["divergente", "igual"]*6)
        self.revisao["metricas"].update(acertos=0, omissoes=6, falsos_positivos=6)
        ensaio = self.conferir()["conferencia"]["ensaio"]
        self.assertEqual(ensaio["impedimentos"], [])
        self.assertEqual(ensaio["candidata"]["acertos"], 4)
        self.assertTrue(ensaio["recomendar_revisao"])
        self.assertFalse(ensaio["ativada"])
        r = self.acao("auditor", "auditar", **self.auditar)
        self.assertEqual(r["pendencias"], ["referencia"])
        with self.assertRaises(ValueError):
            self.acao("supervisor", "decidir", decisao="aceitar", confirmar=True)
