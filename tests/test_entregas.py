"""Entrega local em projetos autenticados, sem uso de clientes nem de dados reais."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_equipes import plano
from packages.enterprise.empresa import Empresa


class TestEntregas(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.senha = token_urlsafe(20)
        self.contas = {}
        self.seq = 0
        self.versao = 0
        self.projeto("alpha")

    def projeto(self, projeto):
        gestor = Empresa(self.raiz, "empresa", projeto, criar=True)
        gestor.fila.proteger("gestor", self.senha)
        self.contas[projeto, "gestor"] = gestor
        for nome, papel in (("nina", "operador"), ("lia", "operador"), ("caio", "operador"),
                            ("atlas", "auditor"), ("iris", "supervisor")):
            gestor.fila.operador("criar", nome, papel, self.senha)

    def entrar(self, nome, projeto="alpha"):
        if (projeto, nome) not in self.contas:
            conta = Empresa(self.raiz, "empresa", projeto)
            conta.fila.entrar(nome, self.senha)
            self.contas[projeto, nome] = conta
        return self.contas[projeto, nome]

    def equipe(self, nome, acao, evento=None, **campos):
        self.seq += 1
        d = dict(acao=acao, missao="lote", evento=evento or f"e{self.seq}", **campos)
        if acao in ("iniciar", "iniciar_consulta", "liberar", "consolidar", "auditar", "decidir", "atribuir"):
            d.setdefault("versao", self.versao)
        r = self.entrar(nome).executar("equipe", d)
        self.versao = r["versao"]
        return r

    def criar(self, dupla=False):
        dados = dict(plano(True), canais=[["nina", "lia"], ["lia", "nina"]])
        if dupla:
            dados["especialistas"].append("caio")
            dados["canais"].extend([["caio", "lia"], ["lia", "caio"]])
        self.equipe("gestor", "criar", aprovador="iris", **dados)

    def listar(self, nome="nina", projeto="alpha"):
        return self.entrar(nome, projeto).executar("conversas", dict(acao="listar"))["conversas"]

    def mensagens(self, nome="nina"):
        return [m for c in self.listar(nome) for m in c["mensagens"]]

    def perguntar(self, chave, autor="nina"):
        self.equipe(autor, "consultar", chave, destino="lia", texto="Qual o saldo?")
        inicio = self.equipe("lia", "iniciar_consulta", consulta=chave)
        return dict(consulta=chave, tentativa=inicio["consultas"][chave]["tentativa"])

    def concluir(self, aprovar=True, reatribuir=False):
        for etapa, texto in (("entrada", "7"), ("saida", "-5"), ("saldo", "14")):
            if etapa == "saldo":
                self.equipe("iris", "liberar", etapa=etapa)
            autor = "caio" if reatribuir and etapa == "saida" else "lia"
            inicio = self.equipe(autor, "iniciar", etapa=etapa)
            self.equipe(autor, "responder", tentativa=inicio["turnos"], etapa=etapa,
                        desfecho="entregue", texto=texto, divergencia="")
        self.equipe("nina", "consolidar", texto="Saldo final 14")
        self.equipe("atlas", "auditar", favoravel=True, texto="Conferido")
        self.assertFalse([m for m in self.mensagens() if m["tipo"] == "resultado"])
        decisao = dict(aprovar=aprovar, texto="Decisão sintética", versao=self.versao)
        r = self.equipe("iris", "decidir", "decisao", **decisao)
        self.assertEqual(r["estado"], "aprovada" if aprovar else "rejeitada")
        self.assertTrue(self.equipe("iris", "decidir", "decisao", **decisao)["repetido"])

    def test_aprovacao_sem_entrega_antecipada_ou_repetida(self):
        self.criar()
        conversa, = self.listar()
        self.assertEqual((conversa["missao"], conversa["geracao"], conversa["mensagens"]), ("lote", 1, []))
        self.concluir()
        resultado, = self.mensagens()
        self.assertEqual((resultado["tipo"], resultado["texto"]), ("resultado", "Saldo final 14"))
        self.assertTrue(resultado["id"])
        self.assertEqual(self.mensagens(), [resultado])
        self.assertFalse(self.mensagens("lia"))

    def test_rejeicao_nao_publica_resultado(self):
        self.criar()
        self.concluir(aprovar=False)
        self.assertFalse(self.mensagens())

    def test_reatribuicao_invalida_destino_original(self):
        self.criar(dupla=True)
        self.equipe("nina", "atribuir", etapa="saida", destino="caio")
        self.concluir(reatribuir=True)
        for pessoa in ("nina", "caio", "lia"):
            self.assertFalse(self.mensagens(pessoa))

    def test_parecer_e_conciliacao_somente_para_solicitante(self):
        self.criar(dupla=True)
        primeiro = self.perguntar("a", "caio")
        sala, = self.listar("caio")
        self.assertEqual((sala["geracao"], sala["mensagens"]), (1, []))
        pedido = dict(**primeiro, desfecho="entregue", texto="14")
        self.equipe("lia", "responder_consulta", "r", **pedido)
        self.assertTrue(self.equipe("lia", "responder_consulta", "r", **pedido)["repetido"])
        segundo = self.perguntar("b", "caio")
        self.equipe("lia", "responder_consulta", **segundo, desfecho="incerta", texto="Sem confirmação")
        self.assertEqual(len(self.mensagens("caio")), 1)
        conciliacao = dict(**segundo, desfecho="entregue", texto="14")
        self.equipe("iris", "conciliar_consulta", "c", **conciliacao)
        self.assertTrue(self.equipe("iris", "conciliar_consulta", "c", **conciliacao)["repetido"])
        mensagens = self.mensagens("caio")
        self.assertEqual([(m["tipo"], m["texto"]) for m in mensagens], [("parecer", "14")] * 2)
        self.assertEqual(len({m["id"] for m in mensagens}), 2)
        self.assertEqual(self.mensagens("caio"), mensagens)
        self.assertFalse(self.mensagens("nina"))
        self.assertFalse(self.mensagens("lia"))

    def test_reinicio_descarta_vinculos_sem_reciclar_geracao(self):
        self.criar()
        self.equipe("lia", "responder_consulta", **self.perguntar("a"), desfecho="entregue", texto="Antes")
        self.assertEqual(len(self.mensagens()), 1)
        pendente = self.perguntar("b")
        pedido = dict(acao="reiniciar", missao="lote", geracao=1)
        nova, = self.entrar("nina").executar("conversas", pedido)["conversas"]
        self.assertEqual((nova["geracao"], nova["mensagens"]), (2, []))
        with self.assertRaises((ValueError, PermissionError)):
            self.entrar("nina").executar("conversas", pedido)
        self.equipe("lia", "responder_consulta", **pendente, desfecho="entregue", texto="Anterior")
        self.assertFalse(self.mensagens())
        self.equipe("lia", "responder_consulta", **self.perguntar("c"), desfecho="entregue", texto="Atual")
        self.concluir()
        self.assertEqual([m["texto"] for m in self.mensagens()], ["Atual"])

    def test_suspensao_reativacao_invalida_pendencia(self):
        self.criar()
        p = self.perguntar("a")
        antiga = self.contas.pop(("alpha", "nina"))
        gestor = self.entrar("gestor")
        gestor.fila.operador("suspender", "nina")
        gestor.fila.operador("reativar", "nina")
        with self.assertRaises(PermissionError):
            antiga.executar("conversas", dict(acao="listar"))
        self.equipe("lia", "responder_consulta", **p, desfecho="entregue", texto="Anterior")
        self.assertFalse(self.mensagens())

    def test_interrupcao_antes_e_depois_do_commit_da_entrega(self):
        import subprocess
        import sys
        from packages.agents.equipes import Equipes

        # O filho recebe somente uma senha aleatória descartável pela entrada padrão.
        fonte = """
from contextlib import contextmanager
import json, os, sys
from packages.enterprise.empresa import Empresa
from packages.agents.equipes import Equipes

conta = Empresa(sys.argv[1], "empresa", "alpha")
senha, pedido, fase = json.load(sys.stdin)
conta.fila.entrar("lia", senha)
original = Equipes._banco
@contextmanager
def interromper(self):
    with original(self) as conexao:
        yield conexao
        if fase == "antes":
            os._exit(71)
    os._exit(72)
Equipes._banco = interromper
conta.executar("equipe", pedido)
"""
        import json
        self.criar()
        for fase, codigo in (("antes", 71), ("depois", 72)):
            reserva = self.perguntar(fase)
            envio = dict(acao="responder_consulta", evento="retorno-" + fase, missao="lote",
                         desfecho="entregue", texto="PrivadoSintetico", **reserva)
            filho = subprocess.run([sys.executable, "-E", "-s", "-B", "-S", "-c", fonte, str(self.raiz)],
                                   input=json.dumps([self.senha, envio, fase]), text=True, timeout=60,
                                   cwd=Path(__file__).parents[1], stderr=subprocess.DEVNULL)
            self.assertEqual(filho.returncode, codigo)
            self.contas.pop(("alpha", "nina")).fila.sair()
            self.assertEqual(len(self.mensagens()), 0 if fase == "antes" else 2)
            # Só reaplicar o recibo já produzido pelo especialista, sem nova consulta.
            r = self.entrar("lia").executar("equipe", envio)
            self.assertEqual(r["repetido"], fase == "depois")
            self.versao = r["versao"]
            self.assertEqual(len(self.mensagens()), r["turnos"])
        self.assertEqual(len({m["id"] for m in self.mensagens()}), 2)
        banco = Equipes(self.entrar("lia").fila.pasta, "empresa", "alpha")
        self.assertNotIn(b"PrivadoSintetico", banco.arquivo.read_bytes())
        with self.assertRaises(ValueError):
            banco.executar(dict(acao="estado", missao="lote"), ator="nina", papel="coordenador")

    def test_leitores_concorrentes_recuperam_o_mesmo_recibo(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from time import sleep
        from wolf_engine import WorkerBusy
        self.criar()
        self.equipe("lia", "responder_consulta", **self.perguntar("a"), desfecho="entregue", texto="14")
        contas = [Empresa(self.raiz, "empresa", "alpha") for _ in range(2)]
        for conta in contas:
            conta.fila.entrar("nina", self.senha)
        barreira = Barrier(2, timeout=10)

        def ler(conta):
            barreira.wait()
            for _ in range(50):
                try:
                    return conta.executar("conversas", {"acao": "listar"})
                except WorkerBusy:
                    sleep(.05)
            self.fail("Projeto ocupado")

        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(ler, contas)
        self.assertEqual(a, b)
        self.assertEqual(len(a["conversas"][0]["mensagens"]), 1)

    def test_isolamento_de_projetos_e_papeis(self):
        self.criar()
        self.equipe("lia", "responder_consulta", **self.perguntar("a"), desfecho="entregue", texto="Privado")
        self.projeto("beta")
        self.assertFalse(self.listar("nina", "beta"))
        for nome in ("gestor", "atlas", "iris"):
            with self.assertRaises(PermissionError):
                self.listar(nome)
        for conta, pedido in ((self.entrar("lia"), dict(acao="listar", usuario="nina")),
                              (self.entrar("nina", "beta"), dict(acao="listar", projeto="alpha")),
                              (self.entrar("nina", "beta"), dict(acao="reiniciar", missao="lote", geracao=1))):
            with self.assertRaises((ValueError, PermissionError)):
                conta.executar("conversas", pedido)
        self.assertEqual([m["texto"] for m in self.mensagens()], ["Privado"])
