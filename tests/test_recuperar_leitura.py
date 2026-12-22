"""Recuperação explícita de uma resposta após a confirmação do controle de cota."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.test_coleta import Corte, interromper
from wolf_engine import LocalConnector, chave_cota
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila


class RecuperacaoTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.instante = 100
        self.fila = self.abrir()

    def abrir(self, org="local", projeto="alpha", raiz=None):
        return Fila(raiz or self.raiz, org, projeto, relogio=lambda: self.instante)

    def cortar(self, item="i05", fonte="nenhuma", codigo="a", ponto="before_commit", fila=None, **kwargs):
        f = fila or self.fila
        s = f.nova(codigo, fonte=fonte, **kwargs)
        s = f.agir(codigo, "autorizar", s["pedido"])
        with self.assertRaises(Corte):
            f.agir(codigo, "avancar", s["pedido"], corte=interromper(ponto, item))
        return f.coleta(codigo)

    def recuperar(self, c, fila=None, **kwargs):
        return (fila or self.fila).recuperar_leitura(
            c["codigo"], c["pedido"], c["recuperavel"]["comprovante"], **kwargs)

    def missao(self):
        with self.fila._conexao() as db:
            return self.fila._abrir(db, "a")[0]

    def test_prefixo_valor_zero_ausente_e_ultimo_item(self):
        for alvo, esperado, qualidade in (("i01", 4, "known"), ("i02", 0, "known"),
                                          ("i06", None, "missing"), ("i10", 9, "known")):
            with self.subTest(item=alvo):
                self.instante += 20
                c = self.cortar(alvo, codigo=alvo)
                self.assertTrue(self.fila.ver(alvo)["leitura_recuperavel"])
                r = c["recuperavel"]
                self.assertEqual((r["item"], r["leitura"], r["proximo"]), (alvo, qualidade, None))
                self.assertEqual(set(r), {"item", "numero", "leitura", "proximo", "comprovante"})
                custo = self.fila.cota()
                with patch.object(LocalConnector, "call", side_effect=AssertionError):
                    s = self.recuperar(c, self.abrir())
                    with self.assertRaises(PermissionError):
                        self.recuperar(c)
                self.assertEqual(s["resultados"][-1], dict(item=alvo, value=esperado, quality=qualidade))
                self.assertEqual(self.fila.cota(), custo)
                self.assertNotIn("recuperavel", self.fila.coleta(alvo))
                self.assertEqual(s["estado"], "pronta")
                self.assertEqual(s["leituras"], c["leituras"])
                self.assertNotEqual(s["pedido"], c["pedido"])
                fim = self.fila.processar(alvo, s["pedido"])
                self.assertEqual((fim["leituras"], len(fim["resultados"]), fim["estado"]), (10, 10, "aprovacao"))

    def test_prazo_original_inclusive_quando_ja_passou(self):
        for tempo, codigo in ((101, "antes"), (120, "depois")):
            self.instante = tempo - 1
            c = self.cortar(fonte="transitoria", codigo=codigo, ponto="after_call")
            prazo = self.instante + 3
            self.instante += 1 if codigo == "antes" else 10
            s = self.recuperar(c, self.abrir())
            self.assertEqual((s["estado"], s["proximo"], s["leituras"]), ("espera", prazo, 5))
            if self.instante < prazo:
                with self.assertRaises(PermissionError):
                    self.fila.processar(codigo, s["pedido"])
                self.instante = prazo
            fim = self.fila.processar(codigo, s["pedido"])
            self.assertEqual((fim["leituras"], fim["coleta"]), (11, "complete"))

    def test_tres_429_esgotam_sem_envio_extra_e_preservam_bloqueio(self):
        c = self.cortar(fonte="permanente")
        for n in (1, 2, 3):
            self.assertEqual(c["recuperavel"]["numero"], n)
            s = self.recuperar(c, self.abrir())
            self.assertEqual(s["proximo"], self.instante + 3)
            self.assertEqual(s["leituras"], 4 + n)
            self.assertEqual(self.fila.cota()["bloqueio"], s["proximo"])
            self.instante += 2
            with self.assertRaises(PermissionError):
                self.fila.processar("a", s["pedido"])
            self.instante += 1
            if n < 3:
                with self.assertRaises(Corte):
                    self.fila.agir("a", "avancar", s["pedido"], corte=interromper("before_commit"))
                c = self.fila.coleta("a")
        self.assertEqual(s["resultados"][-1], dict(item="i05", quality="failed", value=None))
        fim = self.fila.processar("a", s["pedido"])
        self.assertEqual((fim["leituras"], fim["coleta"], len(fim["resultados"])), (12, "partial", 10))
        self.assertEqual([t["inicio"] for t in self.fila.coleta("a")["tentativas"] if t["item"] == "i05"],
                         [100, 103, 106])

    def test_antes_do_envio_e_csv_sem_recibo_validado(self):
        c = self.cortar(ponto="before_call")
        self.assertNotIn("recuperavel", c)
        with self.assertRaises(PermissionError):
            self.fila.recuperar_leitura("a", c["pedido"], "a" * 64)
        self.fila.agir("a", "reconciliar_cota", c["pedido"])
        self.assertNotIn("recuperavel", self.fila.coleta("a"))
        self.instante += 3
        csv = self.raiz / "teste.csv"
        csv.write_text("item;valor\nsku-a;4\n", encoding="utf8")
        d = self.cortar("i00001", ponto="before_receipt", codigo="b", fonte="transitoria", arquivo=csv)
        self.assertNotIn("recuperavel", d)
        with self.assertRaises(PermissionError):
            self.fila.recuperar_leitura("b", d["pedido"], "b" * 64)

    def test_cota_nao_concluida_apesar_da_observacao(self):
        with patch("wolf_engine._check_response", side_effect=Corte):
            c = self.cortar()
        self.assertEqual((c["leituras"], c["pendentes"]), (1, 1))
        self.assertNotIn("recuperavel", c)
        self.assertEqual(self.fila.ver("a")["acoes"], ["reconciliar_cota"])

    def test_pedido_e_comprovante_de_outra_particao_ou_vencidos(self):
        c = self.cortar()
        for f, codigo in ((self.abrir("outra"), "a"), (self.abrir(projeto="gama"), "a"), (self.fila, "x")):
            outra = self.cortar(fila=f, codigo=codigo)
            with self.assertRaises(PermissionError):
                f.recuperar_leitura(codigo, outra["pedido"], c["recuperavel"]["comprovante"])
            with self.assertRaises(PermissionError):
                f.recuperar_leitura(codigo, c["pedido"], outra["recuperavel"]["comprovante"])
            self.assertEqual(f.coleta(codigo), outra)
        self.instante = self.fila.ver("a")["prazo"]
        self.assertNotIn("recuperavel", self.fila.coleta("a"))
        with self.assertRaises(PermissionError):
            self.recuperar(c)

    def test_cancelamento_invalida_comprovante(self):
        c = self.cortar()
        self.fila.agir("a", "cancelar", c["pedido"])
        with self.assertRaises(PermissionError):
            self.recuperar(c)
        self.assertNotIn("recuperavel", self.fila.coleta("a"))

    def test_dados_alterados_bloqueiam_decisao(self):
        c = self.cortar(fonte="transitoria")
        m = self.missao()
        for sql in ("UPDATE job SET digest='x'", "UPDATE result SET value=1 WHERE item='i02'",
                    "UPDATE trilha SET evento=json_set(evento,'$.revisao',0) WHERE seq=(SELECT max(seq) FROM trilha)"):
            with self.subTest(alteracao=sql), closing(sqlite3.connect(m.banco)) as db:
                copia = m.banco.read_bytes()
                with db:
                    db.execute(sql)
                with self.assertRaises(ValueError):
                    self.recuperar(c)
                db.close()
                m.banco.write_bytes(copia)
        chave = chave_cota(m.job.scope, "i05", 1)
        self.assertEqual(m.cota.consultar(chave)["retry_at"], 103)
        with closing(sqlite3.connect(m.cota.banco)) as db, db:
            db.execute("UPDATE reserva SET retry_at=105 WHERE desfecho='429'")
        with self.assertRaises(ValueError):
            self.recuperar(c)

    def test_permissoes_e_commit_conjunto_com_indice(self):
        c = self.cortar()
        self.fila.proteger("gestor", token_urlsafe(24))
        contas = {}
        for papel in ("operador", "supervisor", "auditor"):
            senha = token_urlsafe(24)
            self.fila.operador("criar", papel, papel, senha)
            contas[papel] = self.abrir()
            contas[papel].entrar(papel, senha)
        for f in (self.fila, contas["operador"], contas["auditor"], self.abrir()):
            with self.assertRaises(PermissionError):
                self.recuperar(c, f)
        sup = contas["supervisor"]
        for fase, total in (("antes_commit", 0), ("apos_commit", 1)):
            with self.assertRaises(Corte):
                self.recuperar(c, sup, corte=interromper(fase))
            eventos = [e for e in sup.ver("a")["trilha"] if e.get("acao") == "recuperar_leitura"]
            log = [e for e in self.fila.auditoria() if e["acao"] == "recuperar_leitura"]
            self.assertEqual(len(eventos), total)
            self.assertEqual(sum(e["resultado"] == "concluida" for e in log), total)
            self.assertEqual(sup.coleta("a")["confirmados"], 4 + total)
        self.assertEqual(eventos[0]["usuario"], "supervisor")
        self.assertEqual(eventos[0]["item"], "i05")
        self.assertNotIn("comprovante", eventos[0])

    def test_backup_restaura_sem_reler_e_recusa_journal_estranho(self):
        c = self.cortar()
        m = self.missao()
        # Resíduo frio com cabeçalho zerado. A cópia não deve transportar o arquivo.
        auxiliar = m.banco.with_name("missao.sqlite-journal")
        auxiliar.write_bytes(bytes(512))
        salvar(self.fila, self.raiz / "copia")
        self.assertFalse(list((self.raiz / "copia").rglob("*-journal")))
        restaurar(self.raiz / "copia", self.raiz / "reaberta", "local", "alpha")
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            self.recuperar(c, self.abrir(raiz=self.raiz / "reaberta"))
        m.banco.with_name("desconhecido.sqlite-journal").write_bytes(bytes(512))
        with self.assertRaises(ValueError):
            salvar(self.fila, self.raiz / "outra")

    def test_cli_exige_comprovante_unico_e_nao_o_inclui_na_trilha(self):
        c = self.cortar()
        ref = c["recuperavel"]["comprovante"]
        args = ["--pasta", str(self.raiz), "recuperar-leitura", "a", "--pedido", c["pedido"]]
        with patch("packages.orchestration.fila.Fila.atualizar_instante", return_value=100), redirect_stderr(StringIO()), \
                redirect_stdout(StringIO()) as out:
            for extra in ([], ["--comprovante", ref] * 2, ["--comprovante", "x"]):
                self.assertNotEqual(main(args + extra), 0)
            out.truncate(0)
            out.seek(0)
            self.assertEqual(main(args + ["--comprovante", ref]), 0)
        self.assertEqual(json.loads(out.getvalue())["leituras"], 5)
        self.assertNotIn(ref, out.getvalue())
