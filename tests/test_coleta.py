"""Verificação independente das evidências de coleta e da decisão entre bancos."""

from contextlib import closing, redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from wolf_engine import LocalConnector, chave_cota
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila


class Corte(Exception):
    pass


def interromper(fase, alvo="i05"):
    def cortar(ponto, item, *_):
        if (ponto, item) == (fase, alvo):
            raise Corte()
    return cortar


class TestColeta(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.fila = self.abrir()

    def abrir(self, projeto="alpha", raiz=None):
        return Fila(raiz or self.raiz, "local", projeto, relogio=lambda: self.agora)

    def pronta(self, codigo="a", fonte="nenhuma"):
        s = self.fila.nova(codigo, fonte=fonte)
        return self.fila.agir(codigo, "autorizar", s["pedido"])

    def agir(self, acao, ponto=None):
        s = self.fila.ver("a")
        return self.fila.agir("a", acao, s["pedido"], corte=interromper(ponto) if ponto else None)

    def missao(self):
        with self.fila._conexao() as db:
            return self.fila._abrir(db, "a")[0]

    def test_controle_espera_e_reenvio_sem_leituras_adicionais(self):
        self.pronta(fonte="transitoria")
        self.assertEqual(self.fila.coleta("a")["tentativas"], [])
        s = self.agir("avancar")
        c = self.abrir().coleta("a")
        self.assertEqual((c["pedido"], c["reservas"], c["leituras"], c["confirmados"], c["proximo"]),
                         (s["pedido"], 5, 5, 4, 103))
        self.assertEqual(c["tentativas"][-1], dict(item="i05", numero=1, inicio=100, reserva=True,
                         leitura="rate_limited", resultado=None, proximo=103, cota="429", situacao="limitada"))
        self.agora = 103
        self.fila.processar("a", s["pedido"])
        self.agir("aprovar")
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            c = self.fila.coleta("a")
            self.assertEqual(c, self.abrir().coleta("a"))
            self.assertEqual(self.fila.ver("a")["pedido"], c["pedido"])
        self.assertEqual((c["reservas"], c["leituras"], c["confirmados"]), (11, 11, 10))
        self.assertEqual([r["resultado"] for r in c["tentativas"] if r["item"] == "i05"], [None, "known"])
        self.assertEqual(c["tentativas"][1]["resultado"], "known")
        self.assertEqual(c["tentativas"][6]["resultado"], "missing")

    def test_duas_quedas_na_reconciliacao_nao_renovam_espera(self):
        self.pronta()
        self.pronta("b")
        with self.assertRaises(Corte):
            self.agir("avancar", "after_admission")
        c = self.abrir().coleta("a")
        self.assertEqual((c["reservas"], c["leituras"], c["pendentes"]), (5, 4, 1))
        self.assertFalse(c["tentativas"][-1]["reserva"])
        self.assertEqual(self.abrir().coleta("b")["tentativas"], [])
        self.assertNotIn("avancar", self.fila.ver("b")["acoes"])
        for self.agora in (101, 102):
            with self.assertRaises(Corte):
                self.agir("reconciliar_cota", "apos_registro_cota")
            self.fila = self.abrir()
            r = self.fila.coleta("a")["tentativas"][-1]
            self.assertTrue(r["reserva"])
            self.assertEqual((r["inicio"], r["proximo"], r["leitura"], r["cota"]), (100, 104, None, "pendente"))
        self.agora = 107
        with self.assertRaises(Corte):
            self.agir("reconciliar_cota", "apos_confirmar_cota")
        s = self.abrir().ver("a")
        self.assertEqual((s["proximo"], s["intervencoes"]), (104, 2))
        self.assertEqual(len([e for e in s["trilha"] if e.get("acao") == "reconciliar_cota"]), 1)
        self.assertIn("avancar", s["acoes"])
        with self.assertRaises(PermissionError):
            self.agir("reconciliar_cota")
        m = self.missao()
        r = m.cota.consultar(chave_cota(m.job.scope, "i05", 1))
        self.assertEqual((r["fim"], r["retry_at"]), (101, 104))
        with self.assertRaises(ValueError):
            m.cota.resumo(106)
        c = self.fila.coleta("a")
        self.assertEqual((c["incertas"], c["pendentes"]), (1, 0))
        self.fila.processar("a", s["pedido"])
        c = self.fila.coleta("a")
        self.assertEqual((c["reservas"], c["leituras"], c["confirmados"]), (11, 10, 10))

    def test_copia_entre_bancos_e_espera_preservada(self):
        self.pronta()
        with self.assertRaises(Corte):
            self.agir("avancar", "before_call")
        self.agora = 101
        with self.assertRaises(Corte):
            self.agir("reconciliar_cota", "apos_registro_cota")
        resumo = self.fila.coleta("a")
        salvar(self.fila, self.raiz / "copia")
        restaurar(self.raiz / "copia", self.raiz / "restaurada", *self.fila.escopo)
        self.fila = self.abrir(raiz=self.raiz / "restaurada")
        self.assertEqual(resumo, self.fila.coleta("a"))
        self.agora = 103
        s = self.agir("reconciliar_cota")
        self.assertEqual(s["proximo"], 104)
        self.assertNotIn("avancar", s["acoes"])
        self.agora = 104
        self.assertEqual(self.agir("avancar")["leituras"], 10)

    def test_prazo_do_429_ja_gravado_aparece_antes_de_avancar(self):
        self.pronta(fonte="permanente")
        with self.assertRaises(Corte):
            self.agir("avancar", "after_commit")
        salvar(self.fila, self.raiz / "copia")
        restaurar(self.raiz / "copia", self.raiz / "restaurada", *self.fila.escopo)
        for raiz in (self.raiz, self.raiz / "restaurada"):
            self.fila = self.abrir(raiz=raiz)
            for n in (1, 2):
                prazo = 100 + 3 * n
                self.agora = prazo - 1
                s = self.fila.ver("a")
                linha, = self.fila.listar()
                c = self.fila.coleta("a")
                self.assertEqual((s["estado"], s["coleta"], s["proximo"]), ("espera", "waiting", prazo))
                self.assertEqual((linha["estado"], linha["proximo"]), ("espera", prazo))
                self.assertEqual((c["proximo"], c["tentativas"][-1]["proximo"]), (prazo, prazo))
                self.assertNotIn("avancar", s["acoes"])
                self.assertNotIn("avancar", linha["acoes"])
                with self.assertRaises(PermissionError):
                    self.fila.processar("a", s["pedido"])
                self.assertEqual(self.fila.coleta("a"), c)
                self.agora = prazo
                self.assertIn("avancar", self.fila.ver("a")["acoes"])
                if n == 1:
                    with self.assertRaises(Corte):
                        self.agir("avancar", "after_commit")
            # O terceiro 429 esgota i05 e bloqueia a fonte também para i06.
            s = self.agir("avancar")
            self.assertEqual((s["estado"], s["proximo"], s["leituras"]), ("espera", 109, 7))
            self.assertEqual(s["resultados"][-1]["quality"], "failed")
            self.agora = 109
            self.agir("avancar")
            c = self.fila.coleta("a")
            self.assertEqual((c["leituras"], c["confirmados"]), (12, 10))
            self.assertIsNone(c["proximo"])
            self.assertEqual([t["inicio"] for t in c["tentativas"] if t["item"] == "i05"], [100, 103, 106])

    def test_tres_reservas_sem_chamada_nao_sao_tres_erros_da_fonte(self):
        self.pronta(fonte="permanente")
        for _ in range(3):
            with self.assertRaises(Corte):
                self.agir("avancar", "before_call")
            self.agora += 1
            self.agir("reconciliar_cota")
            self.agora += 3
        self.agir("avancar")
        c = self.abrir().coleta("a")
        self.assertEqual((c["reservas"], c["leituras"], c["confirmados"]), (12, 9, 10))
        alvo = [t for t in c["tentativas"] if t["item"] == "i05"]
        self.assertEqual([t["leitura"] for t in alvo], [None, None, None])
        self.assertEqual([t["resultado"] for t in alvo], [None, None, "failed"])
        self.assertEqual([t["situacao"] for t in alvo], ["incerta", "incerta", "esgotada"])

    def test_antes_e_depois_do_commit(self):
        self.pronta()
        with self.assertRaises(Corte):
            self.agir("avancar", "before_commit")
        c = self.fila.coleta("a")
        t = c["tentativas"][-1]
        self.assertEqual((t["leitura"], t["resultado"], t["situacao"]), ("known", None, "incerta"))
        with self.assertRaises(Corte):
            self.agir("avancar", "after_commit")
        c = self.abrir().coleta("a")
        self.assertEqual((c["reservas"], c["leituras"], c["confirmados"]), (6, 6, 5))
        self.assertEqual(c["tentativas"][-1]["resultado"], "known")
        self.assertEqual(self.agir("avancar")["leituras"], 11)
        self.assertEqual(len(self.fila.coleta("a")["tentativas"]), 11)

    def test_isolamento_de_escopo_e_permissoes(self):
        self.pronta()
        outro = self.abrir("beta")
        outro.nova("a")
        senha = token_urlsafe(24)
        self.fila.proteger("gestor", token_urlsafe(24))
        self.fila.operador("criar", "auditor", "auditor", senha)
        acesso = token_urlsafe(24)
        self.fila.operador("criar", "operador", "operador", acesso)
        self.fila = self.abrir()
        self.fila.entrar("operador", acesso)
        with self.assertRaises(Corte):
            self.agir("avancar", "before_call")
        auditor = self.abrir()
        with self.assertRaises(PermissionError):
            auditor.coleta("a")
        auditor.entrar("auditor", senha)
        c = auditor.coleta("a")
        self.assertEqual(c["pendentes"], 1)
        self.assertEqual(outro.coleta("a")["reservas"], 0)
        with self.assertRaises(PermissionError):
            auditor.agir("a", "reconciliar_cota", c["pedido"])
        auditor.sair()
        with self.assertRaises(PermissionError):
            auditor.coleta("a")

    def test_csv_e_terminal_nao_expoem_itens_valores_ou_caminho(self):
        csv = self.raiz / "lote-ficticio.csv"
        csv.write_text("item;valor\nexemplo-a;808172\nexemplo-b;\n", encoding="utf8")
        self.fila.nova("lote", arquivo=csv)
        csv.unlink()
        s = self.fila.ver("lote")
        s = self.fila.agir("lote", "autorizar", s["pedido"])
        self.fila.processar("lote", s["pedido"])
        with redirect_stdout(StringIO()) as saida, redirect_stderr(StringIO()):
            self.assertEqual(main(["--pasta", str(self.raiz), "coleta", "lote"]), 0)
        c = json.loads(saida.getvalue())
        self.assertEqual([r["item"] for r in c["tentativas"]], ["i00001", "i00002"])
        self.assertTrue(all(r["cota"] is None for r in c["tentativas"]))
        for texto in ("exemplo-a", "exemplo-b", "808172", "lote-ficticio", "valor", "value"):
            self.assertNotIn(texto, json.dumps(c["tentativas"]))

    def test_adulteracao_da_decisao_nao_libera_cota(self):
        self.pronta()
        with self.assertRaises(Corte):
            self.agir("avancar", "before_call")
        with self.assertRaises(Corte):
            self.agir("reconciliar_cota", "apos_registro_cota")
        with closing(sqlite3.connect(self.missao().banco)) as db, db:
            db.execute("UPDATE attempt SET retry_at=101 WHERE item='i05'")
        with self.assertRaises(ValueError):
            self.agir("reconciliar_cota")
        self.assertEqual(self.fila.cota()["pendentes"], 1)
        with self.assertRaises(ValueError):
            self.fila.coleta("a")
        with self.assertRaises(ValueError):
            salvar(self.fila, self.raiz / "copia")
        self.assertFalse((self.raiz / "copia").exists())

    def test_auditoria_divergente_recusa_copia(self):
        self.pronta()
        self.agir("avancar")
        with closing(sqlite3.connect(self.missao().banco)) as db, db:
            db.execute("DELETE FROM trilha WHERE json_extract(evento,'$.item')='i05'")
        with self.assertRaises(ValueError):
            self.fila.coleta("a")
        with self.assertRaises(ValueError):
            salvar(self.fila, self.raiz / "copia")
