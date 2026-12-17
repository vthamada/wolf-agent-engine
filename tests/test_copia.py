"""Cópia e restauração de partições sintéticas em diretórios descartáveis."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from wolf_engine import WorkerBusy
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila


class TestCopia(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory(prefix="wolf-copia-")))
        self.origem = self.tmp / "origem"
        self.copia = self.tmp / "copia"
        self.raiz = self.tmp / "nova"
        self.t = 100
        self.f = self.abrir(self.origem)

    def abrir(self, raiz):
        return Fila(raiz, "org", "alpha", relogio=lambda: self.t)

    def processar(self, codigo, **opcoes):
        s = self.f.nova(codigo, **opcoes)
        s = self.f.agir(codigo, "autorizar", s["pedido"])
        return self.f.processar(codigo, s["pedido"])

    def recuperar(self):
        return restaurar(self.copia, self.raiz, *self.f.escopo)

    def atualizar_hash(self, banco):
        # Um resumo refeito não é prova de que o banco pertence a esta missão.
        manifesto = self.copia / "manifesto.json"
        info = json.loads(manifesto.read_bytes())
        nome = banco.relative_to(self.copia / "dados").as_posix()
        info["sha256"][nome] = sha256(banco.read_bytes()).hexdigest()
        manifesto.write_bytes(json.dumps(info, sort_keys=True).encode())

    def test_restaurar_equipe_aprovacao_e_espera_com_mesmo_saldo(self):
        a = self.processar("a", fonte="nenhuma", modo="delegado", provedor="eventos")
        a = self.f.agir("a", "aprovar", a["pedido"])
        pedido = self.f.equipe("a")["etapas"]["ausencias"]["pedido"]
        equipe = self.f.equipe("a", "transferir", "ausencias", pedido, destino="reserva")
        b = self.processar("b", depende="a")
        self.assertEqual((b["leituras"], b["estado"]), (5, "espera"))
        info = salvar(self.f, self.copia)
        self.assertEqual(info, dict(organizacao="org", projeto="alpha", missoes=2, equipes=1, bancos=6))
        manifesto = json.loads((self.copia / "manifesto.json").read_bytes())
        self.assertEqual(len(manifesto["sha256"]), 6)
        self.assertNotIn("runner", str(manifesto))
        for nome, digest in manifesto["sha256"].items():
            arquivo = self.copia / "dados" / nome
            self.assertEqual(sha256(arquivo.read_bytes()).hexdigest(), digest)
        self.raiz.mkdir()
        self.assertEqual(self.recuperar(), info)
        f = self.abrir(self.raiz)
        self.assertEqual(f.ver("a"), a)
        self.assertEqual(f.ver("b"), b)
        self.assertEqual(f.equipe("a"), equipe)
        self.assertEqual(f.cota(), self.f.cota())
        self.t += 3
        final = f.processar("b", b["pedido"])
        self.assertEqual((final["leituras"], len(final["resultados"]), f.cota()["gasto"]), (11, 10, 21))
        self.assertEqual(self.f.ver("b")["leituras"], 5)

    def test_reconciliar_recibo_de_revisao_apos_restauracao(self):
        def interromper(fase, *_):
            if fase == "apos_revisao":
                raise InterruptedError()

        s = self.f.nova("a", fonte="nenhuma", modo="central")
        for acao in ("autorizar", "avancar"):
            s = self.f.agir("a", acao, s["pedido"])
        with self.assertRaises(InterruptedError):
            self.f.agir("a", "avancar", s["pedido"], corte=interromper)
        salvar(self.f, self.copia)
        self.recuperar()
        f = self.abrir(self.raiz)
        s = f.ver("a")
        self.assertEqual(s["estado"], "incerta")
        s = f.agir("a", "reconciliar", s["pedido"])
        self.assertEqual((s["reconciliacao"], s["chamadas"], s["leituras"]), ("confirmado", 1, 10))

    def test_csv_sintetico_independente_do_arquivo_original(self):
        entrada = self.tmp / "dados.csv"
        entrada.write_bytes(b"item,valor\r\nA,0\r\nB,\r\n")
        self.f.nova("cadastro", arquivo=entrada)
        entrada.rename(self.tmp / "movido.csv")
        info = salvar(self.f, self.copia)
        self.assertEqual(info["bancos"], 2)
        self.recuperar()
        f = self.abrir(self.raiz)
        s = f.agir("cadastro", "autorizar", f.ver("cadastro")["pedido"])
        s = f.processar("cadastro", s["pedido"])
        self.assertEqual([r["quality"] for r in s["resultados"]], ["known", "missing"])

    def test_trava_e_destinos_sem_sobrescrita(self):
        with self.f._conexao():
            with self.assertRaises(WorkerBusy):
                salvar(self.f, self.copia)
        self.assertFalse(self.copia.exists())
        with self.assertRaises(ValueError):
            salvar(self.f, self.f.pasta / "copia")
        salvar(self.f, self.copia)
        with self.assertRaises(ValueError):
            salvar(self.f, self.copia)
        with self.assertRaises(ValueError):
            restaurar(self.copia, self.origem, *self.f.escopo)
        self.recuperar()
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertEqual(self.abrir(self.raiz).listar(), [])

    def test_escopo_nome_externo_e_digest_invalidos(self):
        self.f.nova("a")
        salvar(self.f, self.copia)
        for escopo in (("outra", "alpha"), ("org", "beta")):
            with self.assertRaises(ValueError):
                restaurar(self.copia, self.raiz, *escopo)
        manifesto = self.copia / "manifesto.json"
        original = manifesto.read_bytes()
        falso = json.loads(original)
        falso["sha256"]["../invasao"] = "a" * 64
        manifesto.write_bytes(json.dumps(falso, sort_keys=True).encode())
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertFalse((self.tmp / "invasao").exists())
        manifesto.write_bytes(original)
        with self.assertRaises(ValueError):
            restaurar(self.copia, self.copia / ".." / "nova", *self.f.escopo)
        with (self.copia / "dados" / "indice.sqlite").open("ab") as adulterado:
            adulterado.write(b"alterado")
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertFalse(self.raiz.exists())

    def test_troca_de_missao_e_reescrita_dos_resumos(self):
        self.f.nova("a")
        self.f.nova("b")
        salvar(self.f, self.copia)
        a, b = (self.copia / "dados").rglob("missao.sqlite")
        b.write_bytes(a.read_bytes())
        self.atualizar_hash(b)
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertFalse(self.raiz.exists())

    def test_rejeita_tabela_inesperada_apos_recalcular_hash(self):
        salvar(self.f, self.copia)
        indice = self.copia / "dados" / "indice.sqlite"
        with closing(sqlite3.connect(indice)) as db:
            db.execute("CREATE TABLE externa (dado TEXT)")
        self.atualizar_hash(indice)
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertFalse(self.raiz.exists())

    def test_indice_com_reserva_exige_rodada_na_copia_e_na_reabertura(self):
        self.f = Fila(self.origem, *self.f.escopo, relogio=lambda: self.t, hermes=self.fail)
        self.f.configurar_time("dupla", {
            "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
            "variacao": dict(provedor="hermes", modelo="robusto", alternativa=None, timeout=15),
        }, 3)
        # Publicar com Hermes permite o formato 15 sem rodadas.
        salvar(self.f, self.tmp / "publicada")
        restaurar(self.tmp / "publicada", self.tmp / "anterior", *self.f.escopo)
        self.assertEqual(self.abrir(self.tmp / "anterior").revisoes(), [])
        for codigo in ("base", "exemplo", "revisao"):
            s = self.processar(codigo, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{codigo}.csv")
            self.f.agir(codigo, "aprovar", s["pedido"])
        s = self.f.analise("exemplo", "revisao", "criar", equipe="dupla", versao=1, base="base")
        self.f.analise("exemplo", "revisao", "passo", pedido=s["pedido"])
        salvar(self.f, self.copia)
        copia = self.copia / "dados" / "indice.sqlite"
        self.f.proteger("gestor", token_urlsafe(20))
        for perda in ("DELETE FROM analises", "DROP TABLE analises"):
            for indice, formato in ((copia, 25), (self.f.indice, 26)):
                with closing(sqlite3.connect(indice)) as db, db:
                    self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (formato,))
                    db.execute(perda)
            self.atualizar_hash(copia)
            with self.subTest(perda=perda, formato=25), self.assertRaises(ValueError):
                self.recuperar()
            self.assertFalse(self.raiz.exists())
            with self.subTest(perda=perda, formato=26), self.assertRaises(ValueError):
                self.abrir(self.origem)

    def test_arquivo_estranho_e_vinculo_fisico(self):
        estranho = self.f.pasta / "fora.txt"
        estranho.write_bytes(b"dado-sintetico")
        with self.assertRaises(ValueError):
            salvar(self.f, self.copia)
        estranho.rename(self.tmp / "fora.txt")
        salvar(self.f, self.copia)
        extra = self.copia / "dados" / "fora.txt"
        extra.touch()
        with self.assertRaises(ValueError):
            self.recuperar()
        extra.rename(self.tmp / "extra.txt")
        with self.subTest(caso="vinculo-fisico"):
            try:
                (self.tmp / "alias").hardlink_to(self.copia / "dados" / "indice.sqlite")
            except PermissionError:
                self.skipTest("o ambiente não permite criar um vínculo físico de teste")
            with self.assertRaises(ValueError):
                self.recuperar()
            self.assertFalse(self.raiz.exists())
