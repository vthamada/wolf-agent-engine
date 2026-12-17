"""Monitor de revisão Git. Repositórios mínimos descartáveis sem cliente Git."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from packages.browser.revisao049 import observar, validar_pasta


class RevisaoLocal(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory())) / "Meu projeto"
        self.alvo = str(self.raiz)
        self.git = self.raiz / ".git"
        self.head = self.git / "HEAD"
        self.ref = self.git / "refs" / "heads" / "equipe" / "p0"
        self.ref.parent.mkdir(parents=True)
        self.head.write_bytes(b"ref: refs/heads/equipe/p0\n")
        self.ref.write_bytes(b"A" * 40 + b"\n")

    def ler(self):
        return observar(self.alvo, lambda: True)

    def test_ramo_e_detached(self):
        self.assertEqual(validar_pasta(self.alvo), self.alvo)
        with patch("subprocess.Popen", side_effect=AssertionError):
            self.assertEqual(self.ler(), "a" * 40)
            self.ref.write_bytes(b"b" * 40 + b"\r\n")
            self.assertEqual(self.ler(), "b" * 40)
            self.head.write_bytes(b"f" * 64)
            self.assertEqual(self.ler(), "f" * 64)

    def test_compactada(self):
        arquivo = self.git / "packed-refs"
        linha = b"b" * 40 + b" refs/heads/equipe/p0\n"
        arquivo.write_bytes(b"# pack-refs with: peeled\n" + b"c" * 40 + b" refs/heads/equipe/p00\n" + linha)
        self.assertEqual(self.ler(), "a" * 40)
        self.ref.unlink()
        self.assertEqual(self.ler(), "b" * 40)
        for valor in (linha * 2, b"# vazio\n", linha + b"a" * (4 << 20)):
            arquivo.write_bytes(valor)
            with self.assertRaises(ValueError):
                self.ler()

    def test_alvo_recusado(self):
        for alvo in (None, "", ".", "pasta", "//host/pasta", r"\\host\pasta",
                     r"\\?\C:\pasta", self.alvo + "/../Meu projeto", self.alvo + ":fluxo",
                     self.alvo + "/NUL", self.alvo + "/.git"):
            with self.assertRaises(ValueError):
                validar_pasta(alvo)

    @skipUnless(os.name == "nt", "Mapeamento Windows")
    def test_rede(self):
        with patch("ctypes.windll.kernel32.GetDriveTypeW", return_value=4):
            with self.assertRaises(ValueError):
                validar_pasta(self.alvo)

    def test_referencias_invalidas(self):
        for ramo in (b"../../fora", b"teste//outro", b"NUL.git", b".invalido", b"p..p",
                     b"equipe/p0.lock", b"nome:arquivo", b"nome\\arquivo", b"ref\noutra",
                     b"-opcao", b"/tmp/x", b"pasta./p0", b"x" * 1024):
            self.head.write_bytes(b"ref: refs/heads/" + ramo)
            with self.assertRaises(ValueError):
                self.ler()
        for conteudo in (b"ref: refs/remotes/origin/main", b"x" * 40, b"0" * 40, b"a" * 41, b""):
            self.head.write_bytes(conteudo)
            with self.assertRaises(ValueError):
                self.ler()

    def test_gitdir_recusado(self):
        raiz = self.raiz.parent / "outra"
        raiz.mkdir()
        (raiz / ".git").write_bytes(b"gitdir: ../Meu projeto/.git\n")
        with self.assertRaises(ValueError):
            validar_pasta(str(raiz))

    def test_falha_sem_expor_caminho(self):
        self.ref.unlink()
        with self.assertRaises(OSError) as contexto:
            self.ler()
        self.assertNotIn(self.alvo, str(contexto.exception))

    def test_arquivo_compartilhado(self):
        try:
            os.link(self.ref, self.raiz.parent / "revisao")
        except PermissionError:
            self.skipTest("Perfil sem autorização para criar links físicos.")
        with self.assertRaises(ValueError):
            self.ler()

    def test_atalho(self):
        externa = self.raiz.parent / "externa"
        self.ref.parent.rename(externa)
        try:
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(externa), str(self.ref.parent))
            else:
                self.ref.parent.symlink_to(externa, target_is_directory=True)
        except PermissionError:
            self.skipTest("Perfil sem autorização para criar atalhos.")
        with self.assertRaises(ValueError):
            self.ler()

    def test_interrupcao_e_troca_de_head(self):
        with self.assertRaises(InterruptedError):
            observar(self.alvo, lambda: False)
        with self.assertRaises(InterruptedError):
            observar(self.alvo, iter([True, True, True, False]).__next__)

        def mudar():
            if mudar.chamadas == 3:
                self.head.write_bytes(b"b" * 40)
            mudar.chamadas += 1
            return True

        mudar.chamadas = 0
        with self.assertRaises(ValueError):
            observar(self.alvo, mudar)
