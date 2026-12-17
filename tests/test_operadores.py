"""Testes do controle da interface de acessos, sem importar Tk na suíte automática."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from packages.orchestration.fila import Fila
from apps.desktop.operadores import _acoes, _alterar, _autenticar, _eventos, _validar_senha


class OperadoresTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.fila = Fila(self.pasta, "local", "alpha", relogio=lambda: self.agora)
        self.addCleanup(self.fila.sair)

    def test_permissoes_das_telas_por_papel(self):
        self.assertEqual(_acoes(self.fila.identidade()), ("proteger",))
        for papel in (None, "desconhecido", "auditor", "operador", "supervisor", "gestor"):
            with self.subTest(papel=papel):
                self.assertEqual(_acoes(dict(protegido=True, nome=None, papel=papel)), ())
                opcoes = set(_acoes(dict(protegido=True, nome="teste", papel=papel)))
                if papel in (None, "desconhecido"):
                    self.assertFalse(opcoes)
                elif papel in ("operador", "supervisor"):
                    self.assertEqual(opcoes, {"senha", "sair"})
                elif papel == "auditor":
                    self.assertEqual(opcoes, {"senha", "sair", "trilha"})
                else:
                    self.assertEqual(opcoes, {"senha", "sair", "trilha", "criar", "redefinir", "suspender", "reativar"})

    def test_senha_confere_caracteres_bytes_e_espacos(self):
        for tamanho in (15, 128):
            _validar_senha("ç" * tamanho, "ç" * tamanho)
        for senha in ("x" * 14, "ç" * 129, "x" * 257):
            with self.assertRaises(ValueError):
                _validar_senha(senha, senha)
        segredo = token_urlsafe(20)
        with self.assertRaises(ValueError):
            _validar_senha(segredo, segredo + " ")

    def test_nao_ativa_sem_confirmacao_e_exige_sessao_vigente(self):
        aberta = self.fila.identidade()
        segredo = token_urlsafe(20)
        with self.assertRaises(PermissionError):
            _alterar(self.fila, aberta, "proteger", "admin", senha=segredo, confirmacao=segredo)
        with self.assertRaises(ValueError):
            _alterar(self.fila, aberta, "proteger", "admin", senha=segredo, confirmacao="", confirmado=True)
        self.assertEqual(self.fila.identidade(), aberta)
        _alterar(self.fila, aberta, "proteger", "admin", senha=segredo, confirmacao=segredo, confirmado=True)
        gestor = self.fila.identidade()
        self.assertEqual(gestor["papel"], "gestor")
        self.agora = gestor["validade"]
        with self.assertRaises(PermissionError):
            _alterar(self.fila, gestor, "criar", "conta", papel="operador", senha=segredo, confirmacao=segredo)
        self.assertEqual(_acoes(self.fila.identidade()), ())

    def test_administracao_troca_e_encerramento(self):
        self.fila.proteger("admin", token_urlsafe(20))
        gestor = self.fila.identidade()
        segredo, nova, final = (token_urlsafe(20) for _ in range(3))
        _alterar(self.fila, gestor, "criar", "conta", papel="operador", senha=segredo, confirmacao=segredo)
        with self.assertRaises(PermissionError):
            _alterar(self.fila, gestor, "suspender", "conta")
        _alterar(self.fila, gestor, "suspender", "conta", confirmado=True)
        _alterar(self.fila, gestor, "reativar", "conta", confirmado=True)
        self.assertFalse(_alterar(self.fila, gestor, "redefinir", "conta", senha=nova, confirmacao=nova))
        self.assertEqual(self.fila.identidade(), gestor)
        self.fila.sair()
        campo = Mock()
        campo.get.return_value = segredo
        self.assertFalse(_autenticar(self.fila, "conta", campo))
        campo.delete.assert_called_once_with(0, "end")
        campo.get.return_value = nova
        self.assertTrue(_autenticar(self.fila, "conta", campo))
        operador = self.fila.identidade()
        for acao in ("suspender", "reativar", "criar", "redefinir", "senha"):
            with self.assertRaises(PermissionError):
                _alterar(self.fila, operador, acao, "admin", senha=final, confirmacao=final, confirmado=True)
        self.assertTrue(_alterar(self.fila, operador, "senha", "conta", senha=final, confirmacao=final))
        self.assertIsNone(self.fila.identidade()["nome"])
        campo.get.return_value = final
        self.assertTrue(_autenticar(self.fila, "conta", campo))

    def test_erro_de_entrada_nao_expoe_dados_do_formulario(self):
        fila, campo = Mock(), Mock()
        campo.get.return_value = token_urlsafe(20)
        fila.entrar.side_effect = PermissionError(campo.get.return_value)
        saida = StringIO()
        with redirect_stderr(saida), redirect_stdout(saida):
            self.assertFalse(_autenticar(fila, "teste", campo))
        self.assertEqual(saida.getvalue(), "")
        campo.delete.assert_called_once_with(0, "end")

    def test_trilha_limitada_e_campos_permitidos(self):
        eventos = [dict(instante=i + 100000, usuario="conta", acao="agir", alvo=str(i), resultado="negada",
                        campo_externo="descartar") for i in range(105)]
        linhas = _eventos(eventos)
        self.assertEqual(len(linhas), 100)
        self.assertEqual(linhas[0][1:], ("conta", "agir", "104", "negada"))
        self.assertEqual(linhas[-1][3], "5")
        self.assertNotIn("descartar", str(linhas))

    def test_desfecho_do_mesmo_segundo_nao_fecha_comando_anterior(self):
        def evento(acao, alvo, resultado="concluida"):
            return dict(instante=100000, usuario="conta", acao=acao, alvo=alvo, resultado=resultado)

        linhas = _eventos([
            evento("analise_processar", "a/b@20"),
            evento("consolidacao", "a/b#2@20"),
            evento("parecer_variacao", "a/b#2@20"),
            evento("reserva_variacao", "a/b#2@20"),
            evento("analise_processar", "a/b@20", "iniciada"),
            evento("parecer_integridade", "a/b#2@17"),
            evento("reserva_integridade", "a/b#2@17"),
            evento("analise_processar", "a/b@17", "iniciada"),
        ])
        self.assertEqual([linha[2:] for linha in linhas], [
            ("Processar", "@20 · a/b", "Finalizado"),
            ("Consolidação", "@20 · R2 · a/b", "Registrada"),
            ("Parecer · Variação", "@20 · R2 · a/b", "Registrado"),
            ("Reserva · Variação", "@20 · R2 · a/b", "Reservada"),
            ("Processar", "@20 · a/b", "Iniciado"),
            ("Parecer · Integridade", "@17 · R2 · a/b", "Registrado"),
            ("Reserva · Integridade", "@17 · R2 · a/b", "Reservada"),
            ("Processar", "@17 · a/b", "Sem desfecho"),
        ])

    def test_parecer_com_erro_e_historico_sem_identificador(self):
        eventos = [
            dict(acao="analise_passo", alvo="a/b@12", resultado="concluida"),
            dict(acao="parecer_integridade", alvo="a/b#1@12", resultado="erro"),
            dict(acao="analise_passo", alvo="a/b@12", resultado="iniciada"),
            dict(acao="analise_reiniciar", alvo="a/b@11", resultado="negada"),
            dict(acao="analise_criar", alvo="a/b", resultado="iniciada"),
        ]
        linhas = _eventos([dict(e, instante=100000, usuario="conta") for e in eventos])
        self.assertEqual([linha[-1] for linha in linhas], ["Finalizado", "Falhou", "Iniciado", "Negado", "Iniciado"])
        self.assertEqual(linhas[0][2], "Um passo")
        self.assertEqual(linhas[-1][2:], ("Criar revisão", "a/b", "Iniciado"))
