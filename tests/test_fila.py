"""Prova da fila local em partições temporárias com o relógio controlado."""

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from wolf_engine import WorkerBusy, exclusive_worker
from packages.orchestration.fila import Fila


class Interrupcao(Exception):
    """Interrupção no ponto indicado pelo teste."""


def cortar(fase, item):
    def corte(ponto, alvo, *_):
        if fase == ponto and alvo == item:
            raise Interrupcao()
    return corte


class TestFila(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory(prefix="wolf-fila-")))
        self.t = 100
        self.f = self.abrir()

    def abrir(self, org="org-a", projeto="alpha"):
        return Fila(self.raiz, org, projeto, relogio=lambda: self.t)

    def pronta(self, codigo="m", **opcoes):
        s = self.f.nova(codigo, **opcoes)
        return self.f.agir(codigo, "autorizar", s["pedido"])

    def test_reabrir_mesma_entrada_e_impedir_substituicao(self):
        self.assertEqual(self.f.listar(), [])
        s = self.pronta(fonte="nenhuma")
        s = self.f.processar("m", s["pedido"])
        self.assertEqual((s["estado"], s["leituras"], s["propostas"]), ("aprovacao", 10, []))
        final = self.f.agir("m", "aprovar", s["pedido"])
        self.assertEqual(final["estado"], "concluida")
        self.assertEqual(len(final["propostas"]), 3)
        f = self.abrir()
        self.assertEqual(f.nova("m", fonte="nenhuma"), final)
        with self.assertRaises(PermissionError):
            f.agir("m", "aprovar", s["pedido"])
        with self.assertRaises(ValueError):
            f.nova("m", fonte="permanente")
        self.assertEqual(len(f.listar()), 1)
        self.assertEqual(f.cota()["gasto"], 10)

    def test_rodada_por_prioridade_e_dependencia_ate_aprovacao(self):
        with self.assertRaises(ValueError):
            self.f.nova("filha", depende="desconhecida")
        self.pronta("baixa", fonte="nenhuma", prioridade=3)
        self.pronta("alta", fonte="nenhuma", prioridade=1)
        filha = self.f.nova("filha", depende="alta")
        self.assertEqual(filha["bloqueio"], "alta")
        with self.assertRaises(PermissionError):
            self.f.agir("filha", "autorizar", filha["pedido"])
        self.assertEqual(self.f.rodada(), ["alta", "baixa"])
        self.assertEqual(self.f.ver("alta")["estado"], "coletada")
        for _ in range(2):
            self.assertEqual(self.f.rodada(), ["alta", "baixa"])
        self.assertEqual(self.f.rodada(), [])
        self.assertNotIn("autorizar", self.f.ver("filha")["acoes"])
        self.f.agir("alta", "aprovar", self.f.ver("alta")["pedido"])
        liberada = self.abrir().ver("filha")
        self.assertIsNone(liberada["bloqueio"])
        self.assertIn("autorizar", liberada["acoes"])
        self.assertEqual(liberada["leituras"], 0)

    def test_cancelar_preserva_confirmacoes_e_nao_libera_dependente(self):
        s = self.pronta()
        self.f.nova("filha", depende="m")
        espera = self.f.processar("m", s["pedido"])
        self.f.agir("m", "cancelar", espera["pedido"])
        self.t += 3
        f = self.abrir()
        self.assertEqual(f.rodada(), [])
        self.assertEqual(f.ver("m")["estado"], "cancelada")
        self.assertEqual(f.ver("m")["resultados"], espera["resultados"])
        self.assertNotIn("autorizar", f.ver("filha")["acoes"])
        with self.assertRaises(PermissionError):
            f.agir("m", "avancar", espera["pedido"])
        self.assertEqual(f.cota()["gasto"], 5)

    def test_expira_aprovacao_renovacao_exige_pedido_atual(self):
        s = self.pronta(fonte="nenhuma")
        s = self.f.processar("m", s["pedido"])
        self.t = s["validade"]
        self.assertNotIn("aprovar", self.f.ver("m")["acoes"])
        with self.assertRaises(PermissionError):
            self.f.agir("m", "aprovar", s["pedido"])
        renovada = self.f.agir("m", "renovar", s["pedido"])
        with self.assertRaises(PermissionError):
            self.f.agir("m", "aprovar", s["pedido"])
        self.assertEqual(self.f.agir("m", "aprovar", renovada["pedido"])["estado"], "concluida")
        self.t -= 1
        with self.assertRaises(ValueError):
            self.abrir().listar()

    def test_prazo_da_missao_em_revisao(self):
        s = self.pronta(fonte="nenhuma", modo="central", teto=0, duracao=30)
        s = self.f.processar("m", s["pedido"])
        self.assertEqual((s["estado"], s["chamadas"]), ("revisao", 0))
        self.t = s["prazo"]
        final = self.f.agir("m", "expirar", s["pedido"])
        self.assertEqual((final["estado"], final["leituras"]), ("expirada", 10))
        self.assertEqual(final["trilha"][-1]["acao"], "expirar")

    def test_429_outro_lote_espera_sem_consumir_tentativa(self):
        a = self.pronta("a", adaptador="eventos")
        b = self.pronta("b", fonte="nenhuma")
        a = self.f.processar("a", a["pedido"])
        self.assertEqual((a["leituras"], a["proximo"]), (5, self.t + 3))
        b = self.abrir().processar("b", b["pedido"])
        self.assertEqual((b["estado"], b["restricao"], b["proximo"]), ("espera", "429", a["proximo"]))
        self.assertEqual((b["leituras"], self.f.cota()["gasto"]), (0, 5))
        self.t += 2
        self.assertEqual(self.f.rodada(), [])
        self.t += 1
        b = self.f.processar("b", b["pedido"])
        a = self.f.processar("a", a["pedido"])
        self.assertEqual((a["leituras"], b["leituras"], self.f.cota()["gasto"]), (11, 10, 21))
        self.assertEqual([e["attempt"] for e in b["trilha"] if "tool" in e], [1] * 10)
        self.assertEqual([e["attempt"] for e in a["trilha"] if e.get("item") == "i05"], [1, 2])

    def test_saldo_compartilhado_entre_quatro_missoes(self):
        for codigo in ("a", "b", "c", "d"):
            s = self.pronta(codigo, fonte="nenhuma")
            s = self.f.processar(codigo, s["pedido"])
        self.assertEqual((s["restricao"], s["leituras"], s["proximo"]), ("saldo", 0, self.t + 10))
        self.assertEqual(self.f.cota()["saldo"], 0)
        self.t += 10
        s = self.abrir().processar("d", s["pedido"])
        self.assertEqual([e["attempt"] for e in s["trilha"] if "tool" in e], [1] * 10)

    def test_corte_antes_da_consulta_exige_reconciliacao_e_espera_comum(self):
        a = self.pronta("a", fonte="nenhuma")
        b = self.pronta("b", fonte="nenhuma")
        with self.assertRaises(Interrupcao):
            self.f.agir("a", "avancar", a["pedido"], corte=cortar("before_call", "i05"))
        f = self.abrir()
        s = f.ver("a")
        self.assertEqual((s["acoes"], s["leituras"]), (["reconciliar_cota"], 4))
        self.assertNotIn("avancar", f.ver("b")["acoes"])
        self.assertEqual(f.cota()["pendentes"], 1)
        with self.assertRaises(PermissionError):
            f.processar("b", b["pedido"])
        self.t += 1
        s = f.agir("a", "reconciliar_cota", s["pedido"])
        self.assertEqual(s["proximo"], self.t + 3)
        self.assertEqual((f.cota()["pendentes"], f.cota()["gasto"]), (0, 5))
        self.t += 2
        self.assertNotIn("avancar", f.ver("a")["acoes"])
        f.rodada()
        self.assertEqual((f.ver("b")["leituras"], f.cota()["gasto"]), (0, 5))
        self.t += 1
        a = f.processar("a", f.ver("a")["pedido"])
        b = f.processar("b", f.ver("b")["pedido"])
        self.assertEqual((a["leituras"], b["leituras"], f.cota()["gasto"]), (10, 10, 21))
        self.assertEqual([e["attempt"] for e in a["trilha"] if e.get("item") == "i05"], [2])

    def test_bloqueio_e_retomada_apos_commit(self):
        s = self.pronta(fonte="nenhuma")
        with exclusive_worker(self.f.pasta / "controle"):
            with self.assertRaises(WorkerBusy):
                self.f.agir("m", "avancar", s["pedido"])
        with self.assertRaises(Interrupcao):
            self.f.agir("m", "avancar", s["pedido"], corte=cortar("after_commit", "i05"))
        f = self.abrir()
        self.assertEqual(len(f.ver("m")["resultados"]), 5)
        with self.assertRaises(PermissionError):
            f.processar("m", s["pedido"])
        s = f.processar("m", f.ver("m")["pedido"])
        self.assertEqual((s["leituras"], len(s["resultados"]), f.cota()["gasto"]), (10, 10, 10))
        self.assertEqual([e["item"] for e in s["trilha"] if "tool" in e], [r["item"] for r in s["resultados"]])
        with closing(sqlite3.connect(f.indice)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])

    def test_escopos_isolam_pedidos_identicos_e_rejeitam_indice_trocado(self):
        a = self.f.nova("igual")
        vazia = self.abrir("org-c")
        for outra in (self.abrir("org-b"), self.abrir(projeto="beta")):
            b = outra.nova("igual")
            self.assertNotEqual(a["pedido"], b["pedido"])
            with self.assertRaises(PermissionError):
                outra.agir("igual", "autorizar", a["pedido"])
            self.assertEqual(outra.cota()["gasto"], 0)
            outra.indice.write_bytes(vazia.indice.read_bytes())
            with self.assertRaises(ValueError):
                outra.nova("segunda")
            with self.assertRaises(ValueError):
                self.abrir(*outra.escopo)

    def test_nao_recria_bancos_perdidos(self):
        for i, tipo in enumerate(("missao", "truncada", "indice", "cota", "missao-vazia", "cota-vazia")):
            with self.subTest(tipo=tipo):
                self.f = self.abrir(f"org-{i}")
                s = self.pronta(fonte="nenhuma")
                self.f.processar("m", s["pedido"])
                if tipo.startswith("cota"):
                    arquivo = next(self.f.pasta.glob("cotas-*.sqlite"))
                elif tipo == "indice":
                    arquivo = self.f.indice
                else:
                    arquivo = next(self.f.pasta.rglob("missao.sqlite"))
                arquivo.rename(arquivo.with_suffix(".guardado"))
                if tipo == "truncada":
                    arquivo.touch()
                if tipo.endswith("-vazia"):
                    with closing(sqlite3.connect(arquivo)) as vazio:
                        vazio.execute("VACUUM")
                    self.assertGreater(arquivo.stat().st_size, 512)
                with self.assertRaises((ValueError, PermissionError, sqlite3.DatabaseError)):
                    f = self.abrir(*self.f.escopo)
                    if tipo.startswith("cota"):
                        f.cota()
                    else:
                        f.listar()

    def test_equipe_exige_aprovacao_e_rejeita_entrega_apos_transferencia(self):
        perfil = {"provedor": "direto", "modelo": "sim-b"}
        s = self.pronta(fonte="nenhuma", perfis={"reserva": perfil})
        s = self.f.processar("m", s["pedido"])
        with self.assertRaises(PermissionError):
            self.f.equipe("m")
        self.f.agir("m", "aprovar", s["pedido"])
        e = self.f.equipe("m")
        self.assertEqual(e["perfis"]["reserva"], perfil)
        antigo = e["etapas"]["ausencias"]["pedido"]
        e = self.f.equipe("m", "transferir", "ausencias", antigo, destino="reserva")
        f = self.abrir()
        with self.assertRaises(PermissionError):
            f.equipe("m", "concluir", "ausencias", antigo)
        for etapa in ("ausencias", "falhas", "consolidacao"):
            e = f.equipe("m", "concluir", etapa, e["etapas"][etapa]["pedido"])
        self.assertEqual(e["achados"], {"ausencias": ["i06"], "falhas": []})
        self.assertEqual(e["metricas"]["consolidacoes"], 1)
        self.assertEqual(f.cota()["gasto"], 10)
        banco = next((f.pasta / "equipes").glob("equipe-*.sqlite"))
        # Um banco de equipe válido restaurado sob o nome errado não pode
        # criar outra equipe e reabrir a consolidação em silêncio.
        outra = self.pronta("segunda", fonte="nenhuma")
        outra = f.processar("segunda", outra["pedido"])
        f.agir("segunda", "aprovar", outra["pedido"])
        f.equipe("segunda")
        outro = next(p for p in banco.parent.glob("equipe-*.sqlite") if p != banco)
        banco.write_bytes(outro.read_bytes())
        with self.assertRaises(ValueError):
            f.equipe("m")
        banco.rename(banco.with_suffix(".guardado"))
        with self.assertRaises(ValueError):
            self.abrir().equipe("m")
        self.assertFalse(banco.exists())
