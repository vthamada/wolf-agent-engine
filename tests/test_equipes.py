"""Missão sintética pela API de equipes. Sem clientes ou efeitos externos."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest import TestCase

from packages.agents.equipes import Equipes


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
        if acao in ("atribuir", "liberar", "iniciar", "iniciar_consulta", "corrigir", "consolidar", "auditar", "decidir"):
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

    def test_pareceres_em_paralelo(self):
        from tests.test_wolf_engine import EXPECTED, fixture_job
        from wolf_engine import run_job

        fonte = self.raiz / "origem.sqlite"
        leituras = []
        job = fixture_job("transient", recovery=3)
        for instante in (0, 2, 3):
            lote = run_job(fonte, job, instante, audit=leituras.append)
        esperado = EXPECTED["project_a"]
        self.assertEqual(len(leituras), esperado["read_calls"])
        itens = lote["results"]
        self.assertEqual(len({i["item"] for i in itens}), esperado["unique_results"])
        leituras.clear()
        canais = [["nina", "lia"], ["lia", "nina"], ["nina", "caio"], ["caio", "nina"]]
        self.cmd("criar", **dict(plano(), canais=canais))
        for agente, chave in (("lia", "zeros"), ("caio", "ausentes")):
            self.cmd("consultar", "nina", chave, destino=agente, texto=f"Confira {chave} em {json.dumps(itens)}")
            self.cmd("iniciar_consulta", agente, consulta=chave)
        # O segundo agente termina primeiro. Os pareceres usam apenas a cópia enviada pelo coordenador.
        for agente, chave, alvo in (("caio", "ausentes", None), ("lia", "zeros", 0)):
            estado = self.cmd("estado", agente)["consultas"]
            self.assertEqual(list(estado), [chave])
            copia = json.loads(estado[chave]["pergunta"].split(" em ", 1)[1])
            resposta = [i["item"] for i in copia if i["value"] == alvo
                        and i["quality"] == ("missing" if alvo is None else "known")]
            self.cmd("responder_consulta", agente, consulta=chave, tentativa=estado[chave]["tentativa"],
                     desfecho="entregue", texto=json.dumps(resposta))
            self.m.reabrir()
            self.assertEqual(run_job(fonte, job, 10, audit=leituras.append), lote)
            repetido = self.cmd("consultar", "nina", chave, destino=agente, texto=f"Confira {chave} em {json.dumps(itens)}")
            self.assertTrue(repetido["repetido"])
            self.assertEqual(repetido["consultas"][chave]["estado"], "entregue")
        r = self.cmd("estado", "nina")
        self.assertEqual((r["consultas_pendentes"], r["turnos"]), ([], 2))
        self.assertEqual(leituras, [])
        self.assertEqual(json.loads(r["consultas"]["ausentes"]["resposta"]), esperado["missing"])
        self.assertEqual(len(json.loads(r["consultas"]["zeros"]["resposta"])), esperado["zero"])
        self.assertNotIn(b"Confira zeros", self.m.e.arquivo.read_bytes())

    def test_pareceres_identicos_preservam_remetente_e_evento(self):
        canais = [["nina", "lia"], ["lia", "nina"], ["nina", "caio"], ["caio", "nina"]]
        self.cmd("criar", **dict(plano(), canais=canais))
        for agente in ("lia", "caio"):
            chave = "pedido-" + agente
            self.cmd("consultar", "nina", chave, destino=agente, texto="Saldo?")
            r = self.cmd("iniciar_consulta", agente, consulta=chave)
            recibo = dict(consulta=chave, tentativa=r["consultas"][chave]["tentativa"],
                          desfecho="entregue", texto="14")
            self.cmd("responder_consulta", agente, "retorno-" + agente, **recibo)
            self.m.reabrir()
            self.assertTrue(self.cmd("responder_consulta", agente, "retorno-" + agente, **recibo)["repetido"])
            with self.assertRaises(ValueError):
                self.cmd("responder_consulta", agente, "retorno-" + agente, **dict(recibo, texto="15"))
        r = self.cmd("estado", "nina")
        self.assertEqual(r["turnos"], 2)
        self.assertEqual({k: (v["destino"], v["resposta"]) for k, v in r["consultas"].items()},
                         {"pedido-lia": ("lia", "14"), "pedido-caio": ("caio", "14")})

    def test_canal_ciclo_e_sigilo(self):
        canais = [["lia", "caio"], ["caio", "lia"], ["caio", "iris"], ["iris", "caio"],
                  ["iris", "lia"], ["lia", "iris"], ["nina", "lia"]]
        self.cmd("criar", **dict(plano(), canais=canais))
        for a, b in (("nina", "lia"), ("lia", "lia"), ("lia", "nina"), ("op", "lia")):
            with self.assertRaises(ValueError):
                self.cmd("consultar", a, destino=b, texto="Parecer")
        self.cmd("consultar", "lia", "q", destino="caio", texto="Confirme a entrada.")
        self.assertTrue(self.cmd("consultar", "lia", "q", destino="caio", texto="Confirme a entrada.")["repetido"])
        with self.assertRaises(ValueError):
            self.cmd("consultar", "lia", "q", destino="caio", texto="Alterada")
        self.assertFalse(self.cmd("estado", "iris")["consultas"])
        for nome in ("nina", "atlas", "op"):
            self.assertNotIn("pergunta", self.cmd("estado", nome)["consultas"]["q"])
        self.cmd("consultar", "caio", destino="iris", texto="Apoio")
        with self.assertRaises(ValueError):
            self.cmd("consultar", "iris", destino="lia", texto="Ciclo indireto")
        with self.assertRaises(ValueError):
            self.cmd("iniciar_consulta", "iris", consulta="q")
        with self.assertRaises(ValueError):
            Equipes(self.raiz, "empresa", "outro").executar(
                dict(acao="estado", missao="lote"), ator="caio", papel="participante")

    def test_reserva_concorrente_e_teto(self):
        self.cmd("criar", **dict(plano(), teto=1, canais=[["lia", "caio"], ["caio", "lia"]]))
        r = self.cmd("consultar", "lia", "q", destino="caio", texto="Confirme.")
        def disputar(evento):
            return self.m.e.executar(dict(acao="iniciar_consulta", evento=evento, missao="lote",
                                          consulta="q", versao=r["versao"]), ator="caio", papel="participante")
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(x["repetido"] for x in pool.map(disputar, ["r", "r"])), [False, True])
        self.cmd("estado")
        with self.assertRaises(ValueError):
            self.cmd("iniciar_consulta", "caio", consulta="q")
        with self.assertRaises(ValueError):
            self.m.iniciar()
        self.assertEqual(self.cmd("estado")["turnos"], 1)

    def test_bloqueio_ate_conciliar(self):
        self.cmd("criar", **dict(plano(), canais=[["lia", "caio"], ["caio", "lia"]]))
        self.m.resposta("lia", "entrada", self.m.iniciar(), "7")
        self.m.resposta("caio", "saida", self.m.iniciar("caio", "saida"), "-5")
        self.cmd("liberar", etapa="saldo")
        self.m.resposta("lia", "saldo", self.m.iniciar("lia", "saldo"), "14")
        self.cmd("consultar", "lia", "q", destino="caio", texto="Confirme.")
        for estado in ("pendente", "executando", "incerta"):
            self.assertEqual(self.cmd("estado")["consultas"]["q"]["estado"], estado)
            with self.assertRaises(ValueError):
                self.cmd("consolidar", "nina", texto="Prematura")
            if estado == "pendente":
                self.cmd("iniciar_consulta", "caio", consulta="q")
            elif estado == "executando":
                self.m.agora += 300
                self.m.reabrir()
        with self.assertRaises(ValueError):
            self.cmd("conciliar_consulta", "caio", consulta="q", tentativa=4, desfecho="entregue", texto="14")
        self.cmd("conciliar_consulta", consulta="q", tentativa=4, desfecho="entregue", texto="14")
        self.assertEqual(self.cmd("estado", "lia")["consultas"]["q"]["resposta"], "14")
        self.assertEqual(self.cmd("consolidar", "nina", texto="14")["estado"], "auditoria")

    def test_corte_processo_no_commit(self):
        filho = """
import os, sqlite3, sys
from pathlib import Path
from unittest.mock import patch
from tests.test_equipes import Missao
pasta, corte = sys.argv[1:]
m = Missao(pasta)
m.executar("estado", "caio")
r = m.executar("iniciar_consulta", "caio", "reserva", consulta="q")
assert not r["repetido"]
with (Path(pasta) / "contagem").open("a") as contador:
    contador.write("1")
class Conexao(sqlite3.Connection):
    def __exit__(self, *args):
        assert args[0] is None
        if corte == "antes":
            os._exit(41)
        super().__exit__(*args)
        os._exit(42)
conectar = sqlite3.connect
with patch("sqlite3.connect", lambda *a, **k: conectar(*a, **k, factory=Conexao)):
    m.executar("responder_consulta", "caio", "recibo", consulta="q", tentativa=1, desfecho="entregue", texto="14")
"""
        for corte, codigo in (("antes", 41), ("depois", 42)):
            with self.subTest(corte=corte), TemporaryDirectory() as pasta:
                m = Missao(pasta)
                m.executar("criar", **dict(plano(), canais=[["lia", "caio"], ["caio", "lia"]]))
                r = m.executar("consultar", "lia", "q", destino="caio", texto="Confirme.")
                p = subprocess.run([sys.executable, "-E", "-s", "-B", "-S", "-c", filho, pasta, corte],
                                   cwd=Path(__file__).parents[1], timeout=30)
                self.assertEqual(p.returncode, codigo)
                m.reabrir()
                replay = m.executar("iniciar_consulta", "caio", "reserva", consulta="q", versao=r["versao"])
                if not replay["repetido"]:
                    with (Path(pasta) / "contagem").open("a") as contador:
                        contador.write("1")
                self.assertEqual((Path(pasta) / "contagem").read_text(), "1")
                with self.assertRaises(ValueError):
                    m.executar("iniciar_consulta", "caio", consulta="q")
                resultado = dict(consulta="q", tentativa=1, desfecho="entregue", texto="14")
                if corte == "antes":
                    self.assertNotIn("resposta", replay["consultas"]["q"])
                    m.agora += 300
                    self.assertEqual(m.executar("estado")["consultas"]["q"]["estado"], "incerta")
                    with self.assertRaises(ValueError):
                        m.iniciar("caio", "saida")
                    m.executar("conciliar_consulta", evento="recibo", **resultado)
                else:
                    self.assertTrue(m.executar("responder_consulta", "caio", "recibo", **resultado)["repetido"])
                with self.assertRaises(ValueError):
                    m.executar("responder_consulta", "caio", "outro", **resultado)
                r = m.executar("estado", "lia")
                self.assertEqual((r["turnos"], r["consultas"]["q"]["resposta"]), (1, "14"))
                self.assertEqual(sum(h["evento"] == "recibo" for h in m.executar("estado")["historico"]), 1)

    def test_suspensao_antes_do_envio(self):
        from secrets import token_urlsafe
        from packages.enterprise.empresa import Empresa

        senha = token_urlsafe(20)
        gestor = Empresa(self.raiz, "empresa", "alpha", criar=True)
        gestor.fila.proteger("gestor", senha)
        for nome, papel in (("nina", "operador"), ("lia", "operador"), ("atlas", "auditor"), ("iris", "supervisor")):
            gestor.fila.operador("criar", nome, papel, senha)
        nina, lia = (Empresa(self.raiz, "empresa", "alpha") for _ in range(2))
        nina.fila.entrar("nina", senha)
        lia.fila.entrar("lia", senha)
        dados = dict(plano(True), canais=[["nina", "lia"], ["lia", "nina"]])
        gestor.executar("equipe", dict(acao="criar", evento="abrir", missao="lote", aprovador="iris", **dados))
        r = nina.executar("equipe", dict(acao="consultar", evento="q", missao="lote", destino="lia", texto="Saldo?"))
        gestor.fila.operador("suspender", "lia")
        with self.assertRaises(PermissionError):
            lia.executar("equipe", dict(acao="iniciar_consulta", evento="r", missao="lote",
                                        consulta="q", versao=r["versao"]))
        r = nina.executar("equipe", dict(acao="estado", missao="lote"))
        self.assertEqual((r["turnos"], r["consultas_pendentes"]), (0, ["q"]))

    def test_cancelamento_das_consultas(self):
        self.cmd("criar", **dict(plano(), canais=[["lia", "caio"], ["caio", "lia"]]))
        for evento in ("a", "b"):
            self.cmd("consultar", "lia", evento, destino="caio", texto="Saldo?")
        self.cmd("iniciar_consulta", "caio", consulta="a")
        r = self.cmd("cancelar")
        self.assertEqual(r["consultas"]["a"]["estado"], "incerta")
        self.assertEqual(r["consultas"]["b"]["estado"], "cancelada")
        with self.assertRaises(ValueError):
            self.cmd("iniciar_consulta", "caio", consulta="b")
        r = self.cmd("conciliar_consulta", consulta="a", tentativa=1, desfecho="falha", texto="Sem envio")
        self.assertEqual((r["estado"], r["consultas_pendentes"]), ("cancelada", []))
