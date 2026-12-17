"""Operação em pasta descartável, relógio controlado e sem contas externas."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

from packages.enterprise import operacao
from packages.enterprise.operacao import Operacao


class OperacaoTest(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.t = 100
        self.op = self.abrir()

    def abrir(self, **opcoes):
        return Operacao(self.raiz, relogio=lambda: self.t, **opcoes)

    def criar(self, evento="m1", grupo="alpha", prioridade=1, solo=False):
        return self.op.executar(dict(acao="criar", evento=evento, grupo=grupo, prioridade=prioridade, solo=solo))

    def estado(self):
        return self.op.executar(dict(acao="estado"))

    def missao(self, chave=1):
        return next(m for m in self.estado()["missoes"] if m["id"] == chave)

    def agir(self, acao="avancar", chave=1):
        m = self.missao(chave)
        self.op.executar(dict(acao=acao, id=m["id"], versao=m["versao"]))
        return self.missao(chave)

    def test_dependencias_revisao_redistribuicao_aprovacao(self):
        self.criar()
        self.assertEqual(self.agir()["agente"], "Lia")
        self.agir()
        self.assertEqual(self.agir()["agente"], "Iris")
        self.op = self.abrir()
        for _ in range(6):
            m = self.agir()
        self.assertEqual([h["etapa"] for h in m["historico"] if h["estado"] == "confirmada"],
                         ["plano", "saldo", "movimento", "revisao-0", "ajuste-saldo-1",
                          "ajuste-movimento-1", "revisao-1", "sintese"])
        self.assertEqual([m[k] for k in ("estado", "agente", "tentativas", "entregas", "resultado")],
                         ["aprovacao", "Operador", 9, 8, 14])
        with self.assertRaises(ValueError):
            self.agir()
        self.assertEqual(self.agir("aprovar")["estado"], "concluida")
        self.op = self.abrir()
        with patch.object(operacao, "_simular", side_effect=AssertionError):
            self.assertEqual(self.criar()["missoes"][0]["resultado"], 14)
            self.assertEqual(self.estado()["uso"]["consumido"], 9)

    def test_solo_e_rejeicao(self):
        self.criar(solo=True)
        for _ in range(8):
            m = self.agir()
        self.assertEqual({r["agente"] for r in m["historico"]}, {"Nina"})
        self.assertEqual(m["resultado"], 14)
        self.assertEqual(self.agir("rejeitar")["estado"], "rejeitada")

    def test_prioridade_pausa_cancelamento_versao(self):
        self.criar()
        self.criar("m2", "beta", 9)
        pedido = dict(acao="avancar", id=2, versao=1)
        self.op.executar({"acao": "proxima"})
        self.assertEqual(self.missao(2)["tentativas"], 1)
        with self.assertRaises(ValueError):
            self.op.executar(pedido)
        self.agir("pausar", 2)
        self.op.executar({"acao": "proxima"})
        self.assertEqual(self.missao()["tentativas"], 1)
        self.agir("retomar", 2)
        self.agir("cancelar", 2)
        self.assertEqual(self.missao(2)["acoes"], [])
        self.assertEqual(self.estado()["uso"]["consumido"], 2)

    def test_reserva_sem_envio_recupera(self):
        self.criar()
        with patch.object(self.op, "_iniciar", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.agir()
        self.assertEqual(self.estado()["uso"]["reservado"], 1)
        self.op = self.abrir()
        self.t += 60
        self.assertEqual(self.missao()["estado"], "pronta")
        self.assertEqual(self.agir()["tentativas"], 1)
        self.assertEqual(self.estado()["uso"]["reservado"], 0)

    def test_queda_depois_envio_nunca_reenvia(self):
        self.criar()
        with patch.object(self.op, "_confirmar", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.agir()
        self.t += 61
        self.op = self.abrir()
        with patch.object(operacao, "_simular", side_effect=AssertionError):
            self.assertEqual(self.missao()["estado"], "incerta")
            self.assertIsNone(self.missao()["historico"][0]["entrada"])
            with self.assertRaises(ValueError):
                self.agir()
            self.assertEqual(self.agir("conciliar")["estado"], "bloqueada")
            self.assertEqual(self.estado()["uso"], dict(teto=240, reservado=0, consumido=1, sem_medicao=1))
            self.assertEqual(self.criar()["missoes"][0]["tentativas"], 1)

    def test_evento_e_dados_de_outro_projeto(self):
        self.criar()
        self.assertEqual(self.abrir(projeto="beta").executar({"acao": "estado"})["missoes"], [])
        self.assertEqual(self.abrir(organizacao="beta").executar({"acao": "estado"})["missoes"], [])
        with self.assertRaises(ValueError):
            self.criar("m1", "beta")
        for d in (dict(acao="estado", projeto="outro"), dict(acao="avancar", id=1, versao=True),
                  dict(acao="criar", grupo="alpha", evento="m2", prioridade=1, provedor="api")):
            with self.assertRaises(ValueError):
                self.op.executar(d)
        self.criar("MarcadorPrivadoNaoPersistir")
        self.assertNotIn(b"MarcadorPrivadoNaoPersistir", self.op.arquivo.read_bytes())

    def test_sem_troca_para_api_e_alternativa_autorizada(self):
        self.criar()
        with self.assertRaises(ValueError):
            self.op.perfil("Nina", "plano", "api")
        self.op.disponibilidade("plano", False)
        with self.assertRaises(ValueError):
            self.agir()
        self.assertEqual(self.missao()["tentativas"], 0)
        self.op.perfil("Nina", "plano", "plano-b")
        self.assertEqual(self.agir()["historico"][0]["provedor"], "plano-b")

    def test_revogacao_entre_reserva_e_envio(self):
        self.criar()
        iniciar = self.op._iniciar

        def revogar(seq):
            self.op.disponibilidade("plano", False)
            return iniciar(seq)

        with patch.object(self.op, "_iniciar", side_effect=revogar), patch.object(
                operacao, "_simular", side_effect=AssertionError):
            m = self.agir()
            self.assertEqual((m["estado"], m["tentativas"]), ("pausada", 0))

    def test_disputa_ultimo_saldo(self):
        self.op = self.abrir(teto=1)
        self.op.perfil("Nina", "plano", concorrencia=2)
        self.criar()
        self.criar("m2", "beta")
        barreira = Barrier(2)

        def disputar(i):
            op = self.abrir()
            barreira.wait(timeout=8)
            try:
                op.executar(dict(acao="avancar", id=i, versao=1))
            except ValueError as erro:
                self.assertIn("Limite", str(erro))
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(disputar, (1, 2))), 1)
        self.assertEqual(self.estado()["uso"], dict(teto=1, reservado=0, consumido=1, sem_medicao=0))

    def test_limites_por_janela_e_relogio_monotono(self):
        self.op.limitar("grupo", "alpha", "dia", 1)
        self.op.limitar("agente", "Nina", "semana", 1)
        self.op.limitar("projeto", "*", "mes", 2)
        self.criar()
        self.agir()
        self.criar("m2", "beta")
        for i in (1, 2):
            with self.assertRaises(ValueError):
                self.agir(chave=i)
        self.t += 86400
        self.agir()
        self.t = 20
        self.assertEqual(self.estado()["agora"], 86500)
        self.t += 2*86400
        with self.assertRaises(ValueError):
            self.agir()

    def test_agenda_manual_autorizacao_e_deduplicacao(self):
        self.op.programar("horario", "beta", 110, 10, 240, 2)
        with self.assertRaises(ValueError):
            self.op.disparar("horario")
        self.t = 156
        self.op.disparar("horario")
        self.assertEqual(len(self.op.disparar("horario")["missoes"]), 1)
        with self.assertRaises(ValueError):
            self.agir()
        self.op.perfil("Nina", "local")
        self.assertEqual(self.agir()["entregas"], 1)
        self.t = 166
        self.assertEqual(len(self.op.disparar("horario")["missoes"]), 2)
        self.t = 176
        with self.assertRaises(ValueError):
            self.op.disparar("horario")
        self.op.revogar("horario")
        self.assertEqual({m["estado"] for m in self.estado()["missoes"]}, {"cancelada"})
        with self.assertRaises(ValueError):
            self.op.disparar("horario")

    def test_espera_limite_e_suspensao(self):
        self.criar()
        with patch.object(operacao, "_simular", return_value=None):
            self.assertEqual(self.agir()["proxima"], 102)
            self.agir("pausar")
            self.assertEqual(self.agir("retomar")["estado"], "espera")
            self.t = 102
            self.assertEqual(self.agir()["proxima"], 106)
            self.t = 106
            with self.assertRaises(ValueError):
                self.agir()
            self.t = 132
            self.assertEqual(self.agir()["estado"], "bloqueada")
            self.assertEqual(self.missao()["tentativas"], 3)

    def test_limite_de_correcoes(self):
        self.criar()
        simular = operacao._simular

        def sempre_rever(etapa, agente, dados):
            return 3 if etapa.startswith("revisao") else simular(etapa, agente, dados)

        with patch.object(operacao, "_simular", side_effect=sempre_rever):
            for _ in range(11):
                m = self.agir()
        self.assertEqual(m["estado"], "bloqueada")
        self.assertIsNone(m["resultado"])
        self.assertEqual(m["entregas"], 10)

    def test_cancelamento_durante_envio(self):
        self.criar()

        def cancelar(etapa, agente, dados):
            self.assertEqual(self.agir("cancelar")["estado"], "cancelando")
            return 12

        with patch.object(operacao, "_simular", side_effect=cancelar):
            m = self.agir()
        self.assertEqual((m["estado"], m["entregas"]), ("cancelada", 1))

    def test_grafo_recusa_ciclo(self):
        plano = {}
        operacao._passo(plano, "raiz", "Lia")
        with self.assertRaises(ValueError):
            operacao._passo(plano, "raiz", "Lia", ["raiz"])
        with self.assertRaises(ValueError):
            operacao._passo(plano, "filho", "Lia", ["nao-existe"])

    def test_cortes_de_processo(self):
        filho = """from packages.enterprise.operacao import Operacao
import sys, os
op = Operacao(sys.argv[1], relogio=lambda: 100)
op.executar(dict(acao='criar', evento='corte', grupo='alpha', prioridade=5))
if sys.argv[2] != 'confirmada':
    setattr(op, sys.argv[2], lambda *a: os._exit(77))
op.executar(dict(acao='proxima'))
os._exit(77)"""
        for corte in ("_iniciar", "_confirmar", "confirmada"):
            with self.subTest(corte=corte), TemporaryDirectory() as temp:
                env = dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA"), temp)
                env["SystemRoot"] = os.environ["SystemRoot"]
                r = subprocess.run([sys.executable, "-E", "-s", "-B", "-S", "-c", filho, temp, corte],
                                   cwd=Path(__file__).resolve().parents[1], env=env, timeout=30, capture_output=True)
                self.assertEqual(r.returncode, 77)
                op = Operacao(temp, relogio=lambda: 161)
                m = op.executar(dict(acao="estado"))["missoes"][0]
                if corte == "_confirmar":
                    self.assertEqual((m["estado"], m["tentativas"]), ("incerta", 1))
                    with self.assertRaises(ValueError):
                        op.executar(dict(acao="proxima"))
                    continue
                self.assertEqual((m["estado"], m["etapa"]), ("pronta", "saldo" if corte == "confirmada" else "plano"))
                atual = op.executar(dict(acao="proxima"))["missoes"][0]
                self.assertEqual(atual["tentativas"], 2 if corte == "confirmada" else 1)
                self.assertEqual(sum(h["etapa"] == "plano" and h["estado"] == "confirmada"
                                     for h in atual["historico"]), 1)


def comparar():
    """Três medições por configuração em pastas novas com o mesmo relógio lógico."""
    from time import perf_counter
    for n in range(3):
        for solo in (True, False):
            with TemporaryDirectory() as temp:
                inicio = perf_counter()
                op = Operacao(temp, relogio=lambda: 100)
                m = op.executar(dict(acao="criar", evento="revisao", grupo="alpha", prioridade=8, solo=solo))["missoes"][0]
                while m["acoes"]:
                    m = op.executar(dict(acao=m["acoes"][0], id=m["id"], versao=m["versao"]))["missoes"][0]
                print("solo" if solo else "equipe", n, round(perf_counter()-inicio, 3), m["resultado"], m["tentativas"],
                      sum(h["entrada"] for h in m["historico"]), sum(h["saida"] for h in m["historico"]))
