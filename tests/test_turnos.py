"""Duas janelas, um projeto. A posse acompanha a conexão ativa do responsável."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from extensions.local.analistas import analisar
from wolf_engine import WorkerBusy
from packages.orchestration import turnos
from packages.security.cofre import salvar_cifrada
from packages.memory.copia import salvar, restaurar
from packages.orchestration.fila import Fila


PAR = ("exemplo", "revisao")
OUTRO = ("base", "revisao")
LOCAL = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
    "variacao": dict(provedor="local", modelo="robusto", alternativa=None, timeout=15),
}
MISTA = dict(LOCAL, integridade=dict(LOCAL["integridade"], provedor="hermes", alternativa="local", timeout=60))


class TurnosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory(prefix="wolf-turnos-")))
        self.t = 100
        self.op = self.abrir(self.transporte)
        for nome in ("base", *PAR):
            arquivo = Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv"
            s = self.op.nova(nome, arquivo=arquivo)
            s = self.op.agir(nome, "autorizar", s["pedido"])
            s = self.op.processar(nome, s["pedido"])
            self.op.agir(nome, "aprovar", s["pedido"])
        self.op.configurar_time("dupla", MISTA, 3)
        self.op.configurar_time("local", LOCAL, 2)
        self.inicial = self.op.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
        self.entrou = Event()
        self.sair = Event()
        self.envios = []

    def abrir(self, canal=None):
        return Fila(self.pasta, "org", "alpha", relogio=lambda: self.t, hermes=canal)

    def transporte(self, etapa, modelo, linhas, fim, *, consulta):
        self.envios.append(etapa)
        self.entrou.set()
        if not self.sair.wait(40):
            raise RuntimeError("A barreira expirou.")
        return analisar(etapa, modelo, linhas, consulta=consulta)

    @contextmanager
    def turno(self, **opcoes):
        with ThreadPoolExecutor(max_workers=1) as pool:
            futuro = pool.submit(self.op.analise, *PAR, "passo", pedido=self.inicial["pedido"], **opcoes)
            try:
                self.assertTrue(self.entrou.wait(15))
                yield futuro
            finally:
                self.sair.set()

    def proteger(self, outra=None):
        gestor = self.abrir()
        gestor.proteger("gestor", token_urlsafe(20))
        senha = token_urlsafe(20)
        gestor.operador("criar", "operador", "operador", senha)
        self.op.entrar("operador", senha)
        if outra is not None:
            outra.entrar("operador", senha)
        return gestor

    def test_leitura_e_recibos_enquanto_vivo_depois_confirmado(self):
        with self.turno() as dono:
            leitor = self.abrir()
            s = leitor.analise(*PAR)
            self.assertEqual((s["estado"], s["etapas"]["integridade"], s["saldo"]), ("executando", "executando", 2))
            self.assertEqual(leitor.revisoes()[0]["estado"], "executando")
            self.assertEqual(leitor.analise(*PAR, rodada=1), s)
            reserva, = s["tentativas"]
            evidencia = leitor.conferir_tentativa(*PAR, 1, reserva["reserva"])
            self.assertEqual(evidencia["estado_rodada"], "executando")
            self.assertEqual(evidencia["desfecho"], "reservada")
            self.assertFalse(evidencia["tem_recibo"])
            with self.assertRaises(WorkerBusy):
                self.op.sair()
            self.t += 86400
            for acao in ("passo", "processar", "resolver", "cancelar", "aprovar", "reiniciar"):
                with self.assertRaises(WorkerBusy):
                    leitor.analise(*PAR, acao, pedido=s["pedido"])
            self.assertEqual(leitor.analise(*PAR), s)
            self.assertFalse(dono.done())
        confirmou = dono.result()
        self.assertEqual(confirmou["historico"][-1]["instante"], self.t)
        self.assertEqual(confirmou["tentativas"][0]["reserva"], reserva["reserva"])
        self.assertEqual(confirmou["tentativas"][0]["estado"], "confirmada")
        self.assertEqual(self.envios, ["integridade"])
        with self.assertRaises(PermissionError):
            leitor.analise(*PAR, "resolver", pedido=s["pedido"])

    def test_avanca_outro_par_e_preserva_publicacao_original(self):
        with self.turno() as dono:
            segundo = self.abrir()
            s = segundo.analise(*OUTRO, "criar", equipe="local", versao=1)
            s = segundo.analise(*OUTRO, "processar", pedido=s["pedido"])
            self.assertEqual((s["estado"], s["saldo"], s["pareceres"]), ("revisao", 0, 2))
            self.assertEqual({r["estado"] for r in segundo.revisoes()}, {"executando", "revisao"})
            segundo.configurar_time("dupla", LOCAL, 2, versao=1)
            self.assertFalse(dono.done())
        self.assertEqual(dono.result()["versao"], 1)
        self.assertEqual(segundo.analise(*PAR)["perfis"], MISTA)
        self.assertEqual(segundo.analise(*OUTRO), s)

    def test_sem_copia_de_turno_ativo_e_sem_travas_na_restauracao(self):
        destino = self.pasta / "copia"
        with self.turno() as dono:
            segundo = self.abrir()
            with self.assertRaises(WorkerBusy):
                salvar(segundo, destino)
            self.assertFalse(destino.exists())
        salvou = dono.result()
        salvar(segundo, destino)
        self.assertFalse(list(destino.rglob("turno-*")))
        nova = self.pasta / "nova"
        restaurar(destino, nova, *segundo.escopo)
        self.assertEqual(Fila(nova, *segundo.escopo, relogio=lambda: self.t).analise(*PAR), salvou)

    def test_journal_antes_da_trava_e_journal_sem_trava(self):
        destino = self.pasta / "copia"
        journal = self.op.pasta / ("turno-" + "0" * 64 + ".runner.sqlite-journal")
        journal.touch()
        listar = Path.iterdir

        def primeiro(pasta):
            return iter(sorted(listar(pasta), key=lambda p: p != journal))

        with self.turno(), patch.object(Path, "iterdir", primeiro):
            with self.assertRaises(WorkerBusy):
                salvar(self.abrir(), destino)
        with self.assertRaises(ValueError):
            salvar(self.abrir(), destino)
        self.assertFalse(destino.exists())

    def test_revogacao_no_transporte_recusa_resposta_e_copia_cifrada(self):
        gestor = self.proteger()
        with self.turno() as dono:
            with (patch("packages.security.cofre.cifra.disponivel", return_value=True),
                  patch("packages.security.cofre.cifra.cifrar", side_effect=AssertionError),
                  self.assertRaises(WorkerBusy)):
                salvar_cifrada(gestor, self.pasta / "teste.wolf", token_urlsafe(20))
            gestor.operador("suspender", "operador")
            gestor.operador("reativar", "operador")
        with self.assertRaises(PermissionError):
            dono.result()
        self.conferir_incerta(gestor)
        self.assertEqual(gestor.auditoria()[0]["resultado"], "negada")
        self.assertEqual(gestor.auditoria()[0]["acao"], "analise_passo")

    def test_duas_janelas_mesma_conta_mesmo_segundo(self):
        outra = self.abrir()
        gestor = self.proteger(outra)
        with self.turno() as dono:
            with self.assertRaises(WorkerBusy):
                outra.analise(*PAR, "passo", pedido=self.inicial["pedido"])
        self.assertEqual(dono.result()["pareceres"], 1)
        registros = [r for r in reversed(gestor.auditoria()) if r["acao"] == "analise_passo"]
        self.assertEqual([r["resultado"] for r in registros], ["iniciada", "iniciada", "erro", "concluida"])
        a, b, c, d = [r["alvo"] for r in registros]
        self.assertNotEqual(a, b)
        self.assertEqual((a, b), (d, c))

    def test_expiracao_durante_transporte_nao_autoriza_entrega(self):
        self.proteger()
        with self.turno() as dono:
            self.t += 900
        with self.assertRaises(PermissionError):
            dono.result()
        with self.assertRaises(PermissionError):
            self.op.analise(*PAR)
        with closing(sqlite3.connect(self.op.indice)) as db:
            self.assertEqual(db.execute("SELECT resultado FROM auditoria WHERE acao='analise_passo' "
                                        "ORDER BY seq DESC LIMIT 1").fetchone(), ("negada",))

    def test_ativacao_durante_turno_aberto_e_perda_de_autoridade(self):
        with self.turno() as dono:
            gestor = self.abrir()
            gestor.proteger("gestor", token_urlsafe(20))
        with self.assertRaises(PermissionError):
            dono.result()
        self.conferir_incerta(gestor)

    def conferir_incerta(self, fila):
        s = fila.analise(*PAR)
        self.assertEqual((s["estado"], s["saldo"], s["pareceres"]), ("incerta", 2, 0))
        self.assertIsNone(s["tentativas"][0]["recibo"])
        self.assertEqual(self.envios, ["integridade"])
        return s

    def test_queda_na_fronteira_de_retorno_preserva_debito_e_exige_decisao(self):
        def corte(fase, etapa):
            if fase == "apos_retorno":
                raise InterruptedError()

        with self.turno(corte=corte) as dono:
            outro = self.abrir()
            viva = outro.analise(*PAR)
        with self.assertRaises(InterruptedError):
            dono.result()
        s = self.conferir_incerta(outro)
        self.assertEqual(viva["tentativas"], s["tentativas"])
        with self.assertRaises(PermissionError):
            outro.analise(*PAR, "passo", pedido=s["pedido"])
        s = outro.analise(*PAR, "resolver", pedido=s["pedido"])
        s = outro.analise(*PAR, "processar", pedido=s["pedido"])
        self.assertEqual([r["estado"] for r in s["tentativas"]], ["incerta", "confirmada", "confirmada"])
        self.assertEqual((s["saldo"], len(s["achados"]), s["leituras"]), (0, 5, 0))

    def test_resposta_nao_sobrescreve_registro_alterado_durante_turno(self):
        with self.turno() as dono:
            with closing(sqlite3.connect(self.op.indice)) as db, db:
                anterior, = db.execute("SELECT dados FROM analises").fetchone()
                db.execute("UPDATE analises SET dados=?", (anterior + " ",))
        with self.assertRaises(PermissionError):
            dono.result()
        with closing(sqlite3.connect(self.op.indice)) as db:
            self.assertEqual(db.execute("SELECT dados FROM analises").fetchone(), (anterior + " ",))
        self.conferir_incerta(self.abrir())

    def test_trava_invalida_rejeitada_antes_da_reserva(self):
        arquivo = turnos._arquivo(self.op.pasta, *PAR)
        arquivo.mkdir()
        with self.assertRaises(ValueError):
            self.op.analise(*PAR, "passo", pedido=self.inicial["pedido"])
        self.assertFalse(self.envios)
        self.assertEqual(self.op.analise(*PAR), self.inicial)
        with self.assertRaises(ValueError):
            salvar(self.op, self.pasta / "copia")

    def test_perda_do_controle_geral_na_devolucao_nao_confirma(self):
        with patch.object(turnos.Indice, "turno", self.devolucao_recusada):
            self.sair.set()
            with self.assertRaises(WorkerBusy):
                self.op.analise(*PAR, "processar", pedido=self.inicial["pedido"])
        self.conferir_incerta(self.abrir())

    @staticmethod
    @contextmanager
    def devolucao_recusada(db, *args):
        db.controle.rollback()
        yield
        raise WorkerBusy("Controle geral ocupado.")
