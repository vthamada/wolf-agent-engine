"""Exercita o contrato entre o painel de equipes e a fila, sem importar Tk."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from packages.orchestration.fila import Fila
from apps.desktop.painel_times import _TRIAGEM, _amostras, _confirmacao, _dados, _origem, _salvar


def campos():
    return {
        "integridade": dict(provedor="No aplicativo", modelo="Cadastro", alternativa="Processo separado", timeout="1"),
        "variacao": dict(provedor="Processo separado", modelo="Robusto", alternativa="Nenhuma", timeout="60"),
    }


class PainelTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.fila = Fila(self.pasta, "local", "alpha")
        self.app = SimpleNamespace(fila=self.fila, ocupada=False, permite=lambda acao: acao == "configurar")

    def test_dois_perfis_independentes_com_acp_e_limites(self):
        valores = campos()
        valores["integridade"]["provedor"] = "ACP simulado"
        valores["variacao"]["alternativa"] = "ACP simulado"
        nome, perfis, teto = _dados("teste-2", valores, "4")
        self.assertEqual((nome, teto), ("teste-2", 4))
        self.assertEqual(perfis, {
            "integridade": dict(provedor="acp", modelo="cadastro", alternativa="processo", timeout=1),
            "variacao": dict(provedor="processo", modelo="robusto", alternativa="acp", timeout=60),
        })

    def test_identificadores_e_limites(self):
        self.assertEqual(_dados("0" * 32, campos(), "2")[2], 2)
        for nome in ("", "-equipe", "geral ", "equipe-Á", "a" * 33, "Nova"):
            with self.assertRaises(ValueError):
                _dados(nome, campos(), "2")
        for teto in ("1", "5", "3.0", " 4", "２", True):
            with self.assertRaises(ValueError):
                _dados("geral", campos(), teto)
        for prazo in ("0", "61", "-1", "3.0", " 1", "１", "9" * 100, False):
            valores = campos()
            valores["integridade"]["timeout"] = prazo
            with self.assertRaises(ValueError):
                _dados("geral", valores, "3")

    def test_hermes_exige_canal_na_escolha_e_na_publicacao(self):
        valores = campos()
        valores["integridade"]["provedor"] = "Hermes ACP"
        valores["variacao"].update(alternativa="Hermes ACP", triagem="Bayes · Padrão")
        for ausente in (False, None, 1, "hermes"):
            with self.assertRaises(ValueError):
                _dados("revisores", valores, "3", hermes=ausente)
        dados = _dados("revisores", valores, "3", hermes=True)
        perfis = dados[1]
        self.assertEqual(perfis["integridade"]["provedor"], "hermes")
        self.assertEqual(perfis["variacao"]["alternativa"], "hermes")
        self.assertEqual(perfis["variacao"]["triagem"], "bayes:padrao")
        for primeira in (False, True):
            aviso = _confirmacao(perfis, primeira)
            for texto in ("0.10 ou posterior", "cópia", "custom:synthetic", "base histórica"):
                self.assertIn(texto, aviso)
            self.assertEqual("catálogo" in aviso, primeira)
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, None, dados)
        self.assertEqual(self.fila.times(), [])
        valores["integridade"]["alternativa"] = "Hermes ACP"
        with self.assertRaises(ValueError):
            _dados("revisores", valores, "3", hermes=True)

    def test_triagem_opcional_nao_muda_os_transportes_ou_perfis_anteriores(self):
        from extensions.local.triagem import METODOS

        self.assertEqual(set(_TRIAGEM) - {None}, set(METODOS))
        sem = _dados("teste", campos(), "3")[1]
        self.assertIsNone(_confirmacao(sem, False))
        self.assertIn("catálogo", _confirmacao(sem, True))
        self.assertIn("0.13 ou posterior", _confirmacao(sem, True))
        for modo in METODOS:
            valores = campos()
            valores["integridade"]["triagem"] = "Desativada"
            valores["variacao"]["triagem"] = _TRIAGEM[modo]
            selecao = _dados("teste", valores, "3")[1]
            self.assertEqual(selecao["integridade"], sem["integridade"])
            self.assertEqual(selecao["variacao"], dict(sem["variacao"], triagem=modo))
            for primeira in (False, True):
                alerta = _confirmacao(selecao, primeira)
                self.assertIn("0.8 ou posterior", alerta)
                self.assertIn("cópia", alerta)
                self.assertEqual("catálogo" in alerta, primeira)
        valores["variacao"]["triagem"] = "Desativada"
        self.assertEqual(_dados("teste", valores, "3")[1], sem)

    def test_triagem_desconhecida_nao_e_ignorada(self):
        for valor in ("", "vizinhos:k3", "Cauteloso", "ACP simulado", "modelo", None, []):
            valores = campos()
            valores["integridade"]["triagem"] = valor
            with self.assertRaises(ValueError):
                _dados("teste", valores, "3")

    def test_treinos_por_especialista_e_sem_troca_implicita(self):
        a = dict(treino=7, anterior="a", atual="b", base="base", rodada=3, etapas={
            "integridade": dict(altas=1, normais=1), "variacao": dict(altas=0, normais=3)})
        b = dict(a, treino=8, etapas={
            "integridade": dict(altas=2, normais=0), "variacao": dict(altas=1, normais=2)})
        treinos = [a, b]
        integridade, variacao = (_amostras(treinos, e) for e in ("integridade", "variacao"))
        self.assertEqual(set(integridade), {None, 7})
        self.assertEqual(set(variacao), {None, 8})
        for dado in ("Treino 7", "a → b", "Rodada 3", "Base base"):
            self.assertIn(dado, _origem(a, "integridade"))
        valores = campos()
        valores["integridade"].update(triagem=_TRIAGEM["bayes:padrao"], treino=integridade[7])
        valores["variacao"].update(triagem=_TRIAGEM["vizinhos:k3"], treino=variacao[8])
        perfis = _dados("revisores", valores, "3", treinos=treinos)[1]
        self.assertEqual(perfis["integridade"]["treino"], 7)
        self.assertEqual(perfis["variacao"]["treino"], 8)
        for trecho in ("0.12", "Integridade · treino 7", "Variação · treino 8", "base histórica"):
            self.assertIn(trecho, _confirmacao(perfis, False))
        for invalido in ([], [a], [b]):
            with self.assertRaises(ValueError):
                _dados("revisores", valores, "3", treinos=invalido)
        for metodo in (None, "regra:impacto", "vizinhos:k5"):
            valores["variacao"]["triagem"] = _TRIAGEM[metodo]
            with self.assertRaisesRegex(ValueError, "Variação"):
                _dados("revisores", valores, "3", treinos=treinos)
        valores["variacao"]["treino"] = variacao[None]
        padrao = _dados("revisores", valores, "3", treinos=treinos)[1]
        self.assertNotIn("treino", padrao["variacao"])
        self.assertEqual(padrao["integridade"], perfis["integridade"])

    def test_escolhas_invalidas_nao_usam_um_padrao_implicito(self):
        for campo, valor in (("modelo", "Robusto"), ("alternativa", "No aplicativo"),
                             ("provedor", "Externo"), ("alternativa", ""), ("extra", "1")):
            valores = campos()
            valores["integridade"][campo] = valor
            with self.assertRaises(ValueError):
                _dados("geral", valores, "3")
        with self.assertRaises(ValueError):
            _dados("geral", {"integridade": campos()["integridade"]}, "2")

    def test_publicacao_recusada_apos_mudanca_de_sessao_ou_projeto(self):
        dados = _dados("geral", campos(), "2")
        self.app.ocupada = True
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, None, dados)
        self.app.ocupada = False
        self.app.fila = Fila(self.pasta, "local", "beta")
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, None, dados)
        self.assertEqual(self.app.fila.times(), [])
        self.app.fila = self.fila
        self.app.permite = lambda acao: acao == "ler"
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, None, dados)
        self.assertEqual(self.fila.times(), [])

    def test_edicao_obsoleta_nao_substitui_outra_publicacao(self):
        dados = _dados("geral", campos(), "2")
        primeira = _salvar(self.app, self.fila, None, dados)
        outro = Fila(self.pasta, "local", "alpha")
        publicada = outro.configurar_time("geral", dados[1], 3, versao=1)
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, primeira, _dados("geral", campos(), "4"))
        self.assertEqual(self.fila.times(), [publicada])
        terceira = _salvar(self.app, self.fila, publicada, _dados("geral", campos(), "4"))
        self.assertEqual((terceira["versao"], terceira["teto"]), (3, 4))
        self.assertEqual((primeira["versao"], primeira["teto"]), (1, 2))

    def test_editar_e_criar_outra_sao_operacoes_distintas(self):
        primeira = _salvar(self.app, self.fila, None, _dados("a", campos(), "2"))
        dados = _dados("b", campos(), "3")
        with self.assertRaises(PermissionError):
            _salvar(self.app, self.fila, primeira, dados)
        segunda = _salvar(self.app, self.fila, None, dados)
        self.assertEqual(self.fila.times(), [primeira, segunda])
        self.assertEqual((primeira["versao"], segunda["versao"]), (1, 1))
