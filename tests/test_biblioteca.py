"""Regressão da biblioteca declarativa com dois projetos e usuários fictícios."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
import sqlite3

from packages.memory.biblioteca import executar, manifesto


class BibliotecaTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.projeto = ("empresa", "alpha")
        self.nome = "margem"

    def estado(self):
        return executar(self.pasta, {"acao": "estado"}, escopo=self.projeto, supervisor=True, ator="operador")

    def acao(self, acao, *, supervisor=True, ator=None, versao=None, **dados):
        d = dict(acao=acao, nome=self.nome, versao=self.estado()["versao"] if versao is None else versao, **dados)
        return executar(self.pasta, d, escopo=self.projeto, supervisor=supervisor,
                        ator=ator or ("operador" if supervisor else "agente"))

    def instalar(self, **campos):
        self.acao("propor", **campos)
        self.acao("testar")
        self.acao("aprovar")
        return self.acao("instalar")

    def test_portabilidade_sem_transferir_aprovacao(self):
        s = self.instalar()
        origem = s["historico"][0]["resumo"]
        m = executar(self.pasta, dict(acao="exportar", nome=self.nome, numero=1), escopo=self.projeto)
        self.assertEqual(m, s["itens"][0]["manifesto"])
        self.assertTrue(self.acao("executar")["saida"]["revisar"])
        self.projeto = ("empresa", "beta")
        self.assertFalse(self.estado()["historico"])
        self.acao("importar", manifesto=json.loads(json.dumps(m)))
        for acao in ["aprovar", "instalar", "executar"]:
            with self.assertRaises(ValueError):
                self.acao(acao)
        self.acao("testar")
        self.acao("aprovar")
        t = self.acao("instalar")
        self.assertNotEqual(origem, t["historico"][0]["resumo"])
        self.assertTrue(self.acao("executar")["saida"]["revisar"])
        self.acao("desativar")
        with self.assertRaises(ValueError):
            self.acao("executar")
        self.projeto = ("empresa", "alpha")
        self.assertEqual(self.estado()["itens"][0]["ativa"], 1)
        self.projeto = ("outra", "alpha")
        self.assertFalse(self.estado()["historico"])

    def test_permissao_explicita_e_reversao_auditada(self):
        self.instalar()
        self.acao("importar", supervisor=False, manifesto=manifesto("margem", 2, "agente", 15, detalhar=True))
        self.acao("testar", supervisor=False)
        with self.assertRaises(ValueError):
            self.acao("aprovar")
        with self.assertRaises(ValueError):
            self.acao("aprovar", supervisor=False, permissoes=["mostrar-indicador"])
        with self.assertRaises(ValueError):
            self.acao("instalar")
        self.assertEqual(self.acao("executar")["saida"], dict(qualidade="known", revisar=True))
        self.acao("aprovar", permissoes=["mostrar-indicador"])
        self.acao("instalar")
        self.assertEqual(self.acao("executar")["saida"],
                         dict(qualidade="known", revisar=False, indicador="17.00%"))
        r = self.acao("reverter")
        self.assertEqual(r["itens"][0]["ativa"], 1)
        self.assertEqual(r["historico"][0]["acao"], "reverter")
        self.assertEqual(r["historico"][0]["versao"], 1)
        self.assertNotIn("indicador", self.acao("executar")["saida"])
        with self.assertRaises(ValueError):
            self.acao("reverter")

    def test_importacao_avulsa_e_reversao_privilegiada(self):
        self.acao("importar", manifesto=manifesto("margem", 4, "gerador", 15, detalhar=True))
        self.acao("testar")
        self.acao("aprovar", permissoes=["mostrar-indicador"])
        self.acao("instalar")
        self.instalar()
        with self.assertRaises(ValueError):
            self.acao("reverter")
        self.assertEqual(self.estado()["itens"][0]["ativa"], 5)
        s = self.acao("reverter", permissoes=["mostrar-indicador"])
        self.assertEqual(s["itens"][0]["ativa"], 4)
        with self.assertRaises(ValueError):
            self.acao("importar", manifesto=manifesto("margem", 3, "gerador", 17))

    def test_operacao_com_candidata_nao_usa_limite_novo(self):
        self.instalar()
        self.acao("propor", limite=10)
        self.acao("testar")
        self.acao("aprovar")
        anterior = self.acao("executar")
        self.assertEqual(anterior["historico"][0]["versao"], 1)
        self.assertTrue(anterior["saida"]["revisar"])
        self.acao("instalar")
        self.assertFalse(self.acao("executar")["saida"]["revisar"])

    def test_aprendizado_e_separacao(self):
        self.nome = "catalogo"
        exemplos = [dict(entrada=dict(mestre=10, canal=10-n), revisar=(n >= 8)) for n in (7, 8)]
        s = self.acao("propor", supervisor=False, exemplos=exemplos)
        self.assertEqual(s["itens"][1]["limite"], 8)
        self.assertEqual(self.acao("testar", supervisor=False)["resultado"][:3], "5/5")
        for d in [dict(supervisor=False), dict(ator="agente")]:
            with self.assertRaises(ValueError):
                self.acao("aprovar", **d)
        self.acao("aprovar")
        with self.assertRaises(ValueError):
            self.acao("instalar", supervisor=False)
        self.acao("instalar")
        self.assertTrue(self.acao("executar", entrada=dict(mestre=0, canal=8))["saida"]["revisar"])
        self.assertFalse(self.acao("executar", entrada=dict(mestre=0, canal=0))["saida"]["revisar"])
        self.assertEqual(self.acao("executar", entrada=dict(mestre=0, canal=None))["saida"]["qualidade"], "missing")
        self.acao("editar", supervisor=False, limite=9)
        self.acao("testar")
        self.assertTrue(self.acao("executar")["saida"]["revisar"])
        self.acao("rejeitar")
        self.assertEqual(self.estado()["itens"][1]["ativa"], 1)

    def test_receita_zero_e_limite_exato(self):
        self.instalar()
        def margem(x, y):
            return self.acao("executar", entrada=dict(receita_centavos=x, custo_centavos=y))["saida"]
        self.assertEqual(margem(0, 0), dict(qualidade="indefinida", revisar=None))
        self.assertEqual(margem(100, None), dict(qualidade="missing", revisar=None))
        self.assertFalse(margem(100, 80)["revisar"])
        self.assertTrue(margem(100000, 80001)["revisar"])
        self.assertTrue(margem(100, 170)["revisar"])
        for valor in [True, -1, 0.5, "texto", 10**13]:
            with self.assertRaises(ValueError):
                margem(valor, 0)
        self.assertNotIn(b"receita_centavos\":100000", next(self.pasta.glob("*.sqlite")).read_bytes())

    def test_recusa_manifestos_e_campos_extras(self):
        m = manifesto("margem", 1, "gerador", 20)
        for campos in (dict(formato="v2"), dict(nome="catalogo"), dict(versao=True), dict(limite=0),
                       dict(dependencias=["modulo"]), dict(permissoes=["gravar"]), dict(codigo="texto"),
                       dict(autor="outro/projeto"), dict(licenca="desconhecida"), dict(entradas=["texto"])):
            with self.assertRaises(ValueError):
                self.acao("importar", manifesto=dict(m, **campos))
        for campos in (dict(papel="agente"), dict(organizacao="beta"), dict(limite=True), dict(exemplos=[])):
            with self.assertRaises(ValueError):
                self.acao("propor", **campos)
        self.assertEqual(self.estado()["versao"], 0)

    def test_adulteracao_do_conteudo(self):
        self.instalar()
        with closing(sqlite3.connect(next(self.pasta.glob("*.sqlite")))) as db, db:
            db.execute("UPDATE versoes SET manifesto=?", (json.dumps(manifesto("margem", 1, "gerador", 10)),))
        with self.assertRaises(ValueError):
            self.acao("executar")

    def test_aprovacao_concorrente_sem_repeticao(self):
        self.acao("propor")
        v = self.acao("testar")["versao"]
        def disputar(_):
            try:
                self.acao("aprovar", versao=v)
            except ValueError:
                return False
            return True
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(disputar, range(2))), 1)
        self.assertEqual(self.estado()["versao"], v + 1)
        with self.assertRaises(ValueError):
            self.acao("instalar", versao=v)
