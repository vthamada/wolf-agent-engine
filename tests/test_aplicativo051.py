"""Rascunhos descartáveis em controles Win32 reais e ocultos. Sem conta, rede ou arquivos."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
from ctypes import wintypes as w
import sys
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch

from packages.computer import aplicativo051 as app


def _pedido(estado, acao, **campos):
    return dict(acao=acao, sessao=estado["sessao"], versao=estado["versao"], **campos)


_ABRIR = dict(acao="abrir", confirmar=True)


class Autorizacao(unittest.TestCase):
    def test_opt_in_e_esquema_estrito(self):
        editor = app.Aplicativo(_oculto=True)
        with patch.object(app, "_iniciar") as iniciar:
            for d in (None, {}, dict(acao="abrir"), dict(acao="abrir", confirmar=1),
                      dict(_ABRIR, alvo="arquivo"), dict(_ABRIR, comando="executar"),
                      dict(acao="confirmar", sessao="", versao=0, confirmar=True)):
                self.assertRaises(ValueError, editor.executar, d)
            editor.fechar()
            self.assertRaises(ValueError, editor.executar, _ABRIR)
            iniciar.assert_not_called()


@unittest.skipUnless(sys.platform == "win32", "Requer Win32")
class Rascunho(unittest.TestCase):
    def setUp(self):
        self.editor = app.Aplicativo(_oculto=True)
        self.addCleanup(self.editor.fechar)
        self.pedir = self.editor.executar
        self.inicio = self.pedir(_ABRIR)

    def painel(self):
        return self.pedir(dict(acao="estado"))

    def preparar(self, operacao="escrever", **dados):
        return self.pedir(_pedido(self.painel(), "preparar", operacao=operacao, **dados))

    def aprovar(self, operacao="escrever", **dados):
        estado = self.preparar(operacao, **dados)
        return self.pedir(_pedido(estado, "confirmar", confirmar=True))

    def test_conteudo_do_controle_desfazer_e_limpar(self):
        texto = "Notas 🎵\n\nReunião <10h>"
        pendente = self.preparar(trecho=texto)
        self.assertEqual((pendente["estado"], pendente["texto"], pendente["trecho"]),
                         ("confirmar", "", texto))
        self.assertFalse(self.pedir(_pedido(pendente, "cancelar"))["desfazer"])
        self.assertRaises(ValueError, self.pedir, _pedido(pendente, "confirmar", confirmar=True))
        self.assertEqual(self.aprovar(trecho=texto)["texto"], texto)
        self.assertEqual(self.aprovar(trecho="!")["texto"], texto + "!")
        self.assertEqual(self.aprovar("limpar")["texto"], "")
        self.assertEqual(self.aprovar("desfazer")["texto"], texto + "!")
        self.assertEqual(self.aprovar("desfazer")["texto"], texto)
        self.assertFalse(self.aprovar("desfazer")["desfazer"])
        self.assertRaises(ValueError, self.preparar, "desfazer")
        self.assertRaises(ValueError, self.preparar, "limpar")

    def test_limites_sem_endereco_ou_comando(self):
        for trecho in ("", None, 2, "\x00", "\r", "\u202e", "\ud800", "a" * 501):
            self.assertRaises(ValueError, self.preparar, trecho=trecho)
        self.assertRaises(ValueError, self.preparar, "teclar", trecho="x")
        self.assertRaises(ValueError, self.preparar, trecho="x", hwnd=1)
        self.assertRaises(ValueError, self.pedir, dict(_pedido(self.inicio, "preparar"),
                          operacao="escrever", trecho="x", versao=True))
        self.assertEqual(self.painel(), self.inicio)
        for n in range(8):
            r = self.aprovar(trecho="🎵" * 500)
            self.assertEqual(len(r["texto"]), 500 * (n + 1))
        self.assertRaises(ValueError, self.preparar, trecho="x")
        self.assertRaises(ValueError, self.preparar, "limpar", trecho="x")

    def test_concorrencia_e_repeticao(self):
        p = self.preparar(trecho="único")
        d = _pedido(p, "confirmar", confirmar=True)
        self.assertRaises(ValueError, self.pedir, dict(d, confirmar=1))
        self.assertRaises(ValueError, self.pedir, dict(d, trecho="outro"))
        self.assertRaises(ValueError, self.pedir, dict(d, sessao="outra"))
        self.assertRaises(ValueError, self.pedir, _ABRIR)
        self.assertRaises(ValueError, self.preparar, trecho="outro")
        with ThreadPoolExecutor(max_workers=8) as pool:
            respostas = [pool.submit(self.pedir, d) for _ in range(32)]
        self.assertEqual(sum(isinstance(r.exception(), ValueError) for r in respostas), 31)
        self.assertEqual(self.painel()["texto"], "único")
        self.assertRaises(ValueError, self.pedir, d)

    def test_assumir_parar_e_expirar(self):
        for pausa in (lambda: self.pedir(dict(acao="assumir", sessao=self.inicio["sessao"])),
                      self.editor.parar):
            p = self.preparar(trecho="cancelado")
            manual = pausa()
            self.assertEqual((manual["estado"], manual["trecho"]), ("manual", ""))
            self.assertRaises(ValueError, self.preparar, trecho="cancelado")
            self.pedir(_pedido(manual, "retomar"))
            self.assertRaises(ValueError, self.pedir, _pedido(p, "confirmar", confirmar=True))
        p = self.preparar(trecho="expirado")
        with patch.object(app, "monotonic", return_value=monotonic() + 61):
            self.assertRaises(ValueError, self.pedir, _pedido(p, "confirmar", confirmar=True))
            self.assertEqual(self.painel()["estado"], "ativo")
        self.assertEqual(self.painel()["texto"], "")
        self.aprovar(trecho="temporário")
        with patch.object(app, "monotonic", return_value=monotonic() + 601):
            fim = self.painel()
            self.assertEqual((fim["estado"], fim["texto"], fim["sessao"]), ("encerrado", "", ""))

    def test_encerrar_e_reabrir_sem_herdar_permissao(self):
        p = self.preparar(trecho="anterior")
        fim = self.pedir(dict(acao="encerrar", sessao=p["sessao"]))
        self.assertFalse(fim["trecho"])
        sessao = self.pedir(_ABRIR)
        self.assertNotEqual(sessao["sessao"], p["sessao"])
        self.preparar(trecho="novo")
        self.assertRaises(ValueError, self.pedir, _pedido(p, "confirmar", confirmar=True))
        self.assertRaises(ValueError, self.pedir, _pedido(p, "encerrar"))
        self.assertEqual(self.painel()["texto"], "")

    def test_perda_de_recibo_descarta_sem_repetir(self):
        proc = self.editor._filho
        with patch.object(app, "_recibo", return_value=b"incerto"), patch.object(app, "_iniciar") as iniciar:
            self.assertRaises(ValueError, self.aprovar, trecho="teste")
            self.assertEqual(self.painel()["estado"], "encerrado")
            self.assertIsNotNone(proc.poll())
            iniciar.assert_not_called()

    def test_parar_durante_espera_por_recibo(self):
        p = self.preparar(trecho="teste")
        d = _pedido(p, "confirmar", confirmar=True)
        proc = self.editor._filho
        aguardando = Event()
        # O filho continua em execução, mas o pacote se perde antes da leitura.
        with patch.object(proc.stdin, "write", lambda _: aguardando.set()), ThreadPoolExecutor() as pool:
            tarefa = pool.submit(self.pedir, d)
            self.assertTrue(aguardando.wait(timeout=2))
            pausa = pool.submit(self.editor.parar)
            self.assertEqual(pausa.result(timeout=1)["estado"], "encerrado")
            self.assertIsInstance(tarefa.exception(timeout=1), ValueError)
            self.assertIsNotNone(proc.poll())
            self.assertRaises(ValueError, self.pedir, d)

    def test_perda_do_processo_pai(self):
        proc = self.editor._filho
        self.preparar(trecho="teste")
        proc.stdin.close()
        self.assertEqual(proc.wait(timeout=3), 0)
        self.assertEqual(self.painel()["estado"], "encerrado")

    def test_x_nativo(self):
        # A mensagem permanece na própria thread e usa exclusivamente a janela do ensaio.
        visor = app._Visor(True)
        self.assertTrue(visor.aberta())
        visor.ui.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        self.assertTrue(visor.ui.PostMessageW(visor.janela, 0x10, 0, 0))  # WM_CLOSE
        self.assertFalse(visor.aberta())


if __name__ == "__main__":
    unittest.main()
