"""Limites internos e composição dos instaladores, sem rede ou perfil real."""
import ast
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from apps.desktop import atualizacao
from scripts.desktop.comum import APLICATIVO, produto
from scripts.empacotar import MODULOS, ROOT, aplicativo, com_pacotes
from scripts.empacotar_estudio import ESTUDIO, criar
from scripts.empacotar_provedores import criar as criar_provedores


def dependencias(dados):
    for no in ast.walk(ast.parse(dados)):
        if isinstance(no, ast.Import):
            yield from (alias.name for alias in no.names)
        elif isinstance(no, ast.ImportFrom) and not no.level:
            yield no.module
            for alias in no.names:
                yield no.module + "." + alias.name


class Arquitetura(unittest.TestCase):
    def test_direcao_das_dependencias(self):
        proibidos = {"ensaios", "tests", "scripts", "wolf_local", "infrastructure"}
        for pasta in ("apps", "packages", "extensions", "integrations"):
            for caminho in (ROOT / pasta).rglob("*.py"):
                with self.subTest(arquivo=caminho.relative_to(ROOT)):
                    imports = {d.split(".")[0] for d in dependencias(caminho.read_bytes())}
                    self.assertFalse(imports & proibidos)
                    if pasta != "apps":
                        self.assertFalse(imports & {"apps", "estudio", "wolf", "homologar", "wolf_servico"})
        for nome in ("wolf_engine.py", "wolf_run.py"):
            imports = {d.split(".")[0] for d in dependencias((ROOT / nome).read_bytes())}
            self.assertFalse(imports & (proibidos | {"apps", "packages", "extensions", "integrations"}))

    def test_imports_dos_executaveis(self):
        with TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "provedores.zip"
            criar_provedores(caminho)
            with ZipFile(caminho) as kit:
                provedores = kit.read("WOLF-Provedores.pyz")
        for edicao, dados in (("cli", aplicativo()), ("desktop", produto()[APLICATIVO]),
                              ("provedores", provedores)):
            with ZipFile(BytesIO(dados)) as app:
                nomes = set(app.namelist())
                self.assertEqual(len(nomes), len(app.namelist()))
                self.assertIsNone(app.testzip())
                self.assertFalse(any(n.startswith(("ensaios/", "tests/", "scripts/", ".private/")) for n in nomes))
                for nome in sorted(nomes):
                    if not nome.endswith(".py"):
                        continue
                    with self.subTest(edicao=edicao, arquivo=nome):
                        for dep in dependencias(app.read(nome)):
                            if dep.split(".")[0] in ("packages", "apps", "extensions", "integrations"):
                                arquivo = dep.replace(".", "/") + ".py"
                                if (ROOT / arquivo).is_file():
                                    self.assertIn(arquivo, nomes)
                        for pai in Path(nome).parents:
                            if pai != Path("."):
                                self.assertIn(pai.as_posix() + "/__init__.py", nomes)

    def test_manifesto_sem_duplicacao(self):
        self.assertFalse(set(MODULOS) & set(ESTUDIO))
        with self.assertRaises(ValueError):
            com_pacotes(("wolf.py",), MODULOS)
        with self.assertRaises(ValueError):
            com_pacotes(("wolf.py", "wolf.py"))

    def test_atualizador_exige_um_unico_caminho(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            original = pasta / "original.zip"
            criar(original)
            with ZipFile(original) as kit:
                itens = {n: kit.read(n) for n in kit.namelist() if n != "SHA256SUMS.txt"}
            with ZipFile(BytesIO(itens[APLICATIVO])) as app:
                atualizador = app.read("apps/desktop/atualizacao.py")
            for antigo, novo in ((True, False), (False, True), (True, True), (False, False)):
                interno = BytesIO()
                with ZipFile(interno, "w") as app:
                    if antigo:
                        app.writestr("wolf_local/atualizacao.py", atualizador)
                    if novo:
                        app.writestr("apps/desktop/atualizacao.py", atualizador)
                itens[APLICATIVO] = interno.getvalue()
                pacote = pasta / "ensaio.zip"
                with ZipFile(pacote, "w") as kit:
                    for nome, dados in itens.items():
                        kit.writestr(nome, dados)
                    kit.writestr("SHA256SUMS.txt", "".join(
                        f"{sha256(d).hexdigest()}  {n}\n" for n, d in itens.items()))
                resumo = sha256(pacote.read_bytes()).hexdigest()
                with self.subTest(antigo=antigo, novo=novo):
                    if antigo != novo:
                        self.assertIn(APLICATIVO, atualizacao._pacote(pacote, resumo))
                    else:
                        with self.assertRaises(ValueError):
                            atualizacao._pacote(pacote, resumo)
