"""Missão sintética pela API de equipes. Sem clientes ou efeitos externos."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest import TestCase

from wolf_local.equipes import Equipes


def plano(solo=False):
    return dict(objetivo="Conferir saldo de 12 + 7 - 3 - 2", coordenador="nina", auditor="atlas",
                especialistas=["lia"] if solo else ["lia", "caio", "iris"],
                canais=[] if solo else [["lia", "caio"]], prazo=600, teto=12, rodadas=2, etapas=[
                    dict(id="saldo", criterio="Somar os movimentos", responsavel="lia", deps=["entrada", "saida"], risco=True),
                    dict(id="entrada", criterio="Conferir entrada", responsavel="lia", deps=[], risco=False),
                    dict(id="saida", criterio="Conferir venda e devolução",
                         responsavel="lia" if solo else "caio", deps=[], risco=False)])


class Missao:
    def __init__(self, pasta, mid="lote", limite=1):
        self.pasta, self.mid, self.limite = pasta, mid, limite
        self.agora = 100
        self.versao = self.seq = 0
        self.reabrir()

    def reabrir(self):
        self.e = Equipes(self.pasta, "empresa", "projeto", concorrencia=self.limite, relogio=lambda: self.agora)

    def executar(self, acao, ator="op", evento=None, **campos):
        papel = {"op": "operador", "nina": "coordenador", "atlas": "auditor"}.get(ator, "especialista")
        d = dict(acao=acao, missao=self.mid, **campos)
        if acao != "estado":
            self.seq += 1
            d.update(evento=evento or f"e{self.seq}")
        if acao in ("atribuir", "liberar", "iniciar", "corrigir", "consolidar", "auditar", "decidir"):
            d.setdefault("versao", self.versao)
        r = self.e.executar(d, ator=ator, papel=papel)
        self.versao = r["versao"]
        return r

    def iniciar(self, ator="lia", etapa="entrada"):
        s = self.executar("iniciar", ator, etapa=etapa)
        return s["etapas"][etapa]["tentativas"][-1]["id"]

    def resposta(self, ator, etapa, tentativa, texto, desfecho="entregue", **kw):
        return self.executar("responder", ator, etapa=etapa, tentativa=tentativa, texto=texto,
                             desfecho=desfecho, divergencia="", **kw)


def roteiro(pasta, solo):
    m = Missao(pasta)
    m.executar("criar", **plano(solo))
    a = m.iniciar()
    if not solo:
        b = m.iniciar("caio", "saida")
        m.resposta("caio", "saida", b, "Falha de leitura confirmada", "falha")
        m.executar("atribuir", "nina", etapa="saida", destino="iris")
    m.resposta("lia", "entrada", a, "6", evento="entrega")
    m.reabrir()
    repetido = m.resposta("lia", "entrada", a, "6", evento="entrega")
    if not repetido["repetido"]:
        raise AssertionError("Confirmação repetida.")
    outro = "lia" if solo else "iris"
    m.resposta(outro, "saida", m.iniciar(outro, "saida"), "-3")
    for k, agente, texto in (("entrada", "lia", "7"), ("saida", outro, "-5")):
        m.executar("corrigir", "nina", etapa=k, texto="Confira novamente com a origem.")
        m.resposta(agente, k, m.iniciar(agente, k), texto)
    m.executar("liberar", etapa="saldo")
    r = m.executar("iniciar", "lia", etapa="saldo")
    saldo = 12 + sum(int(v) for v in r["insumos"].values())
    m.executar("responder", "lia", tentativa=r["turnos"], etapa="saldo", texto=str(saldo),
               desfecho="entregue", divergencia="Conferir devolução.")
    m.executar("consolidar", "nina", texto=f"Saldo apurado {saldo}")
    m.executar("auditar", "atlas", favoravel=saldo == 14, texto="Revisão independente da referência.")
    return m.executar("decidir", aprovar=True, texto="Aceite do operador sintético.")


def comparar():
    for ciclo in range(3):
        for solo in (True, False):
            with TemporaryDirectory() as raiz:
                inicio = perf_counter()
                r = roteiro(raiz, solo)
                print(ciclo+1, "solo" if solo else "equipe", round(perf_counter()-inicio, 3),
                      r["turnos"], r["etapas"]["saldo"]["tentativas"][-1]["texto"], r["estado"])


class TestEquipes(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.m = Missao(self.raiz)
        self.cmd = self.m.executar

    def test_retomada(self):
        r = roteiro(self.raiz, False)
        self.assertEqual((r["estado"], r["turnos"], r["ausentes"]), ("aprovada", 6, []))
        self.assertEqual(r["divergencias"], {"saldo": "Conferir devolução."})
        self.assertEqual([v["autor"] for v in r["etapas"]["saida"]["tentativas"]], ["caio", "iris", "iris"])
        self.assertEqual(sum(len(v["correcoes"]) for v in r["etapas"].values()), 2)
        self.assertNotIn(b"Conferir", self.m.e.arquivo.read_bytes())
        with self.assertRaises(ValueError):
            self.cmd("decidir", aprovar=False, texto="Outra decisão")

    def test_limites_e_ciclos(self):
        for campo in ("ciclo", "profundo", "pessoa"):
            d = plano()
            if campo == "ciclo":
                d["etapas"][1]["deps"] = ["saldo"]
            elif campo == "profundo":
                d["etapas"] = [dict(d["etapas"][1], id=f"t{x}", deps=[f"t{x-1}"] if x else []) for x in range(9)]
            else:
                d["auditor"] = "lia"
            with self.assertRaises(ValueError):
                self.cmd("criar", **d)
        r = self.cmd("criar", **dict(plano(), teto=1))
        self.assertIn("saldo", r["ausentes"])
        with self.assertRaises(ValueError):
            self.cmd("consolidar", "nina", texto="Ignorar pendências")
        self.m.iniciar()
        with self.assertRaises(ValueError):
            self.m.iniciar("caio", "saida")
        self.m.agora += 601
        self.assertEqual(self.cmd("estado")["estado"], "expirada")

    def test_incerteza(self):
        self.cmd("criar", **plano())
        self.m.iniciar()
        self.m.agora += 301
        self.m.reabrir()
        self.assertIn("entrada", self.cmd("estado")["intervencoes"])
        with self.assertRaises(ValueError):
            self.cmd("atribuir", "nina", etapa="entrada", destino="iris")
        self.cmd("conciliar", etapa="entrada", tentativa=1, desfecho="entregue", texto="7", divergencia="")
        self.assertEqual(self.cmd("estado")["turnos"], 1)
        with self.assertRaises(ValueError):
            self.m.iniciar()

    def test_concorrencia(self):
        self.cmd("criar", **plano())
        outra = Missao(self.raiz, "outra")
        outra.executar("criar", **plano())
        def disputar(m):
            try:
                return m.iniciar()
            except ValueError:
                return 0
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(disputar, [self.m, outra])), 1)

    def test_mensagens_e_escopos(self):
        self.cmd("criar", **plano())
        self.cmd("mensagem", "lia", destino="caio", texto="Reveja o movimento")
        self.assertFalse(self.cmd("estado", "iris")["mensagens"])
        self.assertEqual(len(self.cmd("estado", "caio")["mensagens"]), 1)
        with self.assertRaises(ValueError):
            self.cmd("mensagem", "caio", destino="lia", texto="Resposta")
        for unidade, empresa, papel in (("outro", "empresa", "especialista"), ("projeto", "outra", "especialista"),
                                       ("projeto", "empresa", "auditor")):
            with self.assertRaises(ValueError):
                Equipes(self.raiz, empresa, unidade).executar(dict(acao="estado", missao="lote"), ator="lia", papel=papel)

    def test_participante_nao_eleva_papel(self):
        self.cmd("criar", **plano())
        def membro(nome):
            return self.m.e.executar(dict(acao="estado", missao="lote"), ator=nome, papel="participante")
        self.assertEqual(len(membro("lia")["etapas"]), 2)
        self.assertEqual(len(membro("nina")["etapas"]), 3)
        for recusado in ("op", "atlas", "estranho"):
            with self.assertRaises(ValueError):
                membro(recusado)
        with self.assertRaises(ValueError):
            self.m.e.executar(dict(acao="criar", missao="outra", evento="abrir", **plano()),
                               ator="op", papel="participante")

    def test_cancelamento(self):
        self.cmd("criar", **plano())
        self.m.iniciar()
        self.assertEqual(self.cmd("cancelar")["etapas"]["entrada"]["estado"], "incerta")
        with self.assertRaises(ValueError):
            self.m.iniciar("caio", "saida")
        r = self.cmd("conciliar", etapa="entrada", tentativa=1, desfecho="falha", texto="Sem envio", divergencia="")
        self.assertEqual(r["estado"], "cancelada")

    def test_risco_e_dependencias(self):
        self.cmd("criar", **plano())
        with self.assertRaises(ValueError):
            self.m.iniciar("lia", "saldo")
        self.m.resposta("lia", "entrada", self.m.iniciar(), "6")
        self.m.resposta("caio", "saida", self.m.iniciar("caio", "saida"), "-5")
        with self.assertRaises(ValueError):
            self.m.iniciar("lia", "saldo")
        with self.assertRaises(ValueError):
            self.cmd("liberar", "lia", etapa="saldo")
        self.cmd("liberar", etapa="saldo")
        self.m.resposta("lia", "saldo", self.m.iniciar("lia", "saldo"), "13")
        self.cmd("consolidar", "nina", texto="13")
        with self.assertRaises(ValueError):
            self.cmd("auditar", "nina", favoravel=True, texto="Autorizo")
        self.cmd("auditar", "atlas", favoravel=False, texto="Revisar entradas")
        r = self.cmd("corrigir", "nina", etapa="entrada", texto="Verificar")
        self.assertEqual(set(r["ausentes"]), {"entrada", "saldo"})
        self.assertFalse(r["etapas"]["saldo"]["liberada"])
        for n in range(2):
            self.m.resposta("lia", "entrada", self.m.iniciar(), "7")
            if not n:
                self.cmd("corrigir", "nina", etapa="entrada", texto="Outra correção")
        with self.assertRaises(ValueError):
            self.cmd("corrigir", "nina", etapa="entrada", texto="Excesso")
