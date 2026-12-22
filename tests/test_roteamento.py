"""Rodadas de revisão com publicação, reserva, limite por etapa e autorização real da fila."""
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from apps.desktop.mesa import _acoes, _operar
from packages.providers.processo import despachar
from packages.agents.roteamento import consumo

PAR = ("exemplo", "revisao")


def perfis():
    return {
        "integridade": dict(provedor="acp", modelo="cobertura", alternativa="local", timeout=15),
        "variacao": dict(provedor="processo", modelo="robusto", alternativa="acp", timeout=20),
    }


class RoteamentoTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 200
        self.f = self.abrir()
        for codigo in PAR:
            arquivo = Path(__file__).parents[1] / "fixtures" / f"catalogo-{codigo}.csv"
            s = self.f.nova(codigo, arquivo=arquivo)
            s = self.f.agir(codigo, "autorizar", s["pedido"])
            s = self.f.processar(codigo, s["pedido"])
            self.f.agir(codigo, "aprovar", s["pedido"])

    def abrir(self, pasta=None, projeto="alpha"):
        return Fila(pasta or self.pasta, "local", projeto, relogio=lambda: self.agora)

    def nova(self, teto=3, escolha=None):
        self.f.configurar_time("dupla", escolha or perfis(), teto)
        return self.f.analise(*PAR, "criar", equipe="dupla", versao=1)

    def atuar(self, s, acao="processar", **extras):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **extras)

    def proteger_revisao(self):
        gestor = self.abrir()
        gestor.proteger("admin", token_urlsafe(24))
        senha = token_urlsafe(24)
        gestor.operador("criar", "operador", "operador", senha)
        self.f.entrar("operador", senha)
        return gestor

    def test_auditoria_alternativa_sem_fechamento_prematuro(self):
        s = self.nova()
        gestor = self.proteger_revisao()
        with patch("packages.providers.acp.despachar", side_effect=TimeoutError()):
            final = self.atuar(s)
        self.assertEqual(final["estado"], "revisao")
        trilha = [e for e in reversed(gestor.auditoria()) if e["usuario"] == "operador" and e["acao"] != "entrar"]
        self.assertEqual([(e["acao"], e["resultado"]) for e in trilha], [
            ("analise_processar", "iniciada"), ("reserva_integridade", "concluida"),
            ("parecer_integridade", "erro"), ("reserva_integridade", "concluida"),
            ("parecer_integridade", "concluida"), ("reserva_variacao", "concluida"),
            ("parecer_variacao", "concluida"), ("consolidacao", "concluida"),
            ("analise_processar", "concluida")])
        alvo = trilha[0]["alvo"]
        self.assertRegex(alvo, r"^exemplo/revisao@[1-9][0-9]*$")
        self.assertEqual(trilha[-1]["alvo"], alvo)
        self.assertEqual({e["alvo"] for e in trilha[1:-1]}, {alvo.replace("@", "#1@")})

    def test_auditoria_bloqueio_apos_commit_sem_erro_contraditorio(self):
        s = self.nova(teto=2)
        gestor = self.proteger_revisao()
        retorno = False

        def interromper(fase, etapa):
            nonlocal retorno
            if fase == "apos_retorno":
                retorno = True
            if fase == "apos_commit" and retorno:
                raise RuntimeError("corte")

        with patch("packages.providers.acp.despachar", side_effect=TimeoutError()), self.assertRaisesRegex(RuntimeError, "corte"):
            self.atuar(s, corte=interromper)
        self.assertEqual(gestor.analise(*PAR)["estado"], "bloqueada")
        self.assertEqual([(r["acao"], r["resultado"]) for r in gestor.auditoria()[:2]],
                         [("analise_processar", "concluida"), ("parecer_integridade", "erro")])

    def test_auditoria_criar_reiniciar_e_passo_sem_reserva(self):
        gestor = self.proteger_revisao()

        def cortar(fase, etapa):
            if fase == "apos_commit":
                raise RuntimeError("corte")

        for acao in ("criar", "passo", "reiniciar"):
            opcoes = {}
            if acao != "criar":
                s = self.f.analise(*PAR)
                if acao == "reiniciar":
                    senha = token_urlsafe(24)
                    gestor.operador("criar", "supervisao", "supervisor", senha)
                    sup = self.abrir()
                    sup.entrar("supervisao", senha)
                    s = sup.analise(*PAR, "cancelar", pedido=s["pedido"])
                opcoes["pedido"] = s["pedido"]
            with self.assertRaisesRegex(RuntimeError, "corte"):
                self.f.analise(*PAR, acao, corte=cortar, **opcoes)
            atos = [e for e in gestor.auditoria() if e["acao"] == "analise_" + acao]
            self.assertEqual([r["resultado"] for r in atos], ["concluida", "iniciada"])
            self.assertEqual(atos[0]["alvo"], atos[1]["alvo"])
        self.assertEqual(gestor.analise(*PAR)["rodada"], 2)

    def test_versao_fixa_copia_reenvio_e_troca_na_proxima_rodada(self):
        s = self.nova()
        self.assertEqual((s["equipe"], s["versao"], s["tentativas"], s["saldo"]), ("dupla", 1, [], 3))
        with self.assertRaises(PermissionError):
            self.f.analise(*PAR, "criar")
        alterados = perfis()
        alterados["integridade"]["modelo"] = "cadastro"
        self.f.configurar_time("dupla", alterados, 4, 1)
        self.assertEqual(self.abrir(projeto="outro").times(), [])
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("releitura")):
            antes = self.atuar(s, "passo")
            self.assertEqual(antes["tentativas"][0]["provedor"], "acp")
            self.assertEqual(self.f.analise(*PAR, "criar", equipe="dupla", versao=1), antes)
            salvar(self.f, self.pasta / "copia")
            restaurar(self.pasta / "copia", self.pasta / "restaurada", *self.f.escopo)
            self.f = self.abrir(self.pasta / "restaurada")
            self.assertEqual(self.f.analise(*PAR), antes)
            self.assertEqual(len(self.f.times()), 1)
            self.assertEqual(self.f.times()[0]["versao"], 2)
            with patch("packages.providers.acp.despachar", side_effect=AssertionError("parecer duplicado")):
                final = self.atuar(antes)
        self.assertEqual((len(final["achados"]), final["saldo"], final["leituras"]), (4, 1, 0))
        self.assertEqual([x["estado"] for x in final["tentativas"]], ["confirmada"] * 2)
        aprovada = self.atuar(final, "aprovar")
        with self.assertRaises(PermissionError):
            self.atuar(aprovada, "reiniciar", equipe="dupla", versao=1)
        proxima = _operar(self.f, PAR, "reiniciar", aprovada, equipe=self.f.times()[0])
        self.assertEqual((proxima["perfis"], proxima["saldo"], proxima["rodada"]), (alterados, 4, 2))
        self.assertEqual(self.f.analise(*PAR, rodada=1), aprovada)

    def test_antes_do_catalogo_nao_perde_decisao_e_depois_exige_publicacao(self):
        s = self.f.analise(*PAR, "criar")
        self.f.configurar_time("dupla", perfis(), 2)
        final = self.atuar(self.atuar(s), "aprovar")
        self.assertNotIn("equipe", final)
        with self.assertRaises(PermissionError):
            self.atuar(final, "reiniciar")
        with self.assertRaises(ValueError):
            self.atuar(final, "reiniciar", equipe="dupla", versao=1, perfis=perfis())
        self.assertEqual(self.f.analise(*PAR), final)

    def test_prazo_antes_da_troca_preserva_regra_e_recibos(self):
        s = self.nova()
        with patch("packages.providers.acp.despachar", side_effect=TimeoutError()) as acp:
            s = self.atuar(s, "passo")
        self.assertEqual((s["proximo_provedor"], s["saldo"], s["pareceres"]), ("local", 2, 0))
        self.assertEqual(acp.call_args.kwargs, {"timeout": 15})
        self.f = self.abrir()
        with patch("packages.agents.analise.despachar", wraps=despachar) as outro:
            s = self.atuar(s)
        self.assertEqual([c.args[:3] for c in outro.call_args_list],
                         [("local", "integridade", "cobertura"), ("processo", "variacao", "robusto")])
        self.assertEqual([c.kwargs["timeout"] for c in outro.call_args_list], [15, 20])
        self.assertEqual((s["saldo"], s["estado"], len(s["achados"])), (0, "revisao", 4))
        self.assertEqual([x["estado"] for x in s["tentativas"]], ["tempo", "confirmada", "confirmada"])

    def test_teto_reserva_uma_vaga_para_o_outro_agente(self):
        s = self.nova(teto=2)
        with patch("packages.providers.acp.despachar", side_effect=TimeoutError()), \
                patch("packages.agents.analise.despachar", side_effect=AssertionError("sem vaga")):
            s = self.atuar(s)
        self.assertEqual((s["estado"], s["impedimento"], s["saldo"]), ("bloqueada", "teto", 1))
        self.assertEqual(_acoes(s), ("cancelar",))
        for acao in ("aprovar", "processar", "resolver", "reiniciar"):
            with self.assertRaises(PermissionError):
                self.atuar(s, acao)
        self.assertEqual(self.atuar(s, "cancelar")["estado"], "cancelada")

    def test_sem_alternativa_e_segunda_falha(self):
        p = perfis()
        p["integridade"]["alternativa"] = None
        s = self.nova(escolha=p)
        with patch("packages.providers.acp.despachar", side_effect=TimeoutError()) as acp, \
                patch("packages.agents.analise.despachar", side_effect=TimeoutError()) as outro:
            s = self.atuar(s)
            self.assertEqual(s["impedimento"], "sem_alternativa")
            s = self.atuar(s, "cancelar")
            self.f.configurar_time("dupla", perfis(), 4, 1)
            s = self.atuar(s, "reiniciar", equipe="dupla", versao=2)
            s = self.atuar(s)
            self.assertEqual((s["impedimento"], s["saldo"]), ("tentativas", 2))
            self.assertEqual((acp.call_count, outro.call_count), (2, 1))

    def test_resposta_fora_do_contrato_nao_libera_reserva(self):
        s = self.nova()
        with patch("packages.providers.acp.despachar", return_value=[{"ref": "r00001", "motivo": "entrou"}]), \
                patch("packages.agents.analise.despachar", side_effect=AssertionError("troca indevida")):
            s = self.atuar(s)
        self.assertEqual((s["estado"], s["impedimento"], s["saldo"]), ("bloqueada", "rejeitada", 2))
        self.assertEqual(self.abrir().analise(*PAR), s)
        with closing(sqlite3.connect(self.f.indice)) as db:
            dados = db.execute("SELECT dados FROM analises").fetchone()[0]
            self.assertNotIn("r00001", dados)

    def test_retomada_exige_supervisor_sem_restituicao_de_custo(self):
        self.f.proteger("admin", token_urlsafe(24))
        op, sup = self.abrir(), self.abrir()
        for conta, papel in ((op, "operador"), (sup, "supervisor")):
            senha = token_urlsafe(24)
            self.f.operador("criar", papel, papel, senha)
            conta.entrar(papel, senha)
            with self.assertRaises(PermissionError):
                conta.configurar_time("dupla", perfis(), 3)
        self.f.configurar_time("dupla", perfis(), 3)
        self.assertEqual(self.f.times()[0]["usuario"], "admin")
        with self.assertRaises(PermissionError):
            self.abrir().times()
        s = op.analise(*PAR, "criar", equipe="dupla", versao=1)

        def cair(fase, etapa):
            if fase == "apos_retorno" and etapa == "variacao":
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            op.analise(*PAR, "processar", pedido=s["pedido"], corte=cair)
        pendente = sup.analise(*PAR)
        self.assertEqual((pendente["estado"], pendente["pareceres"], pendente["saldo"]), ("incerta", 1, 1))
        for acao in ("resolver", "passo", "processar"):
            with self.assertRaises(PermissionError):
                op.analise(*PAR, acao, pedido=pendente["pedido"])
        s = sup.analise(*PAR, "resolver", pedido=pendente["pedido"])
        self.assertEqual(s["tentativas"][-1]["estado"], "incerta")
        self.assertEqual(s["proximo_provedor"], "acp")
        with patch("packages.agents.analise.despachar", side_effect=AssertionError("repetiu processo")):
            s = op.analise(*PAR, "processar", pedido=s["pedido"])
        self.assertEqual([x["provedor"] for x in s["tentativas"]], ["acp", "processo", "acp"])
        self.assertEqual((s["saldo"], s["pareceres"]), (0, 2))
        s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
        self.assertEqual([e["usuario"] for e in s["historico"] if e["acao"] in ("resolver", "aprovar")],
                         ["supervisor", "supervisor"])
        self.assertTrue(any(e["acao"] == "analise_resolver" for e in self.f.auditoria()))
        uso = consumo(self.f.revisoes())
        self.assertEqual(sum(e["reservas"] for e in uso), 3)
        perdida, = [e for e in uso if e["sem_recibo"]]
        self.assertEqual((perdida["provedor"], perdida["duracao_ms"], perdida["medidas"]), ("processo", None, 0))
        self.assertNotIn("usuario", str(uso))

    def test_prazo_real_do_subprocesso_e_uso_entre_rodadas(self):
        p = perfis()
        p["integridade"]["timeout"] = 1
        s = self.nova(escolha=p)
        with patch("packages.providers.acp._INICIO", "import time\ntime.sleep(20)"):
            s = self.atuar(s)
        self.assertEqual((s["pareceres"], s["saldo"]), (2, 0))
        self.assertEqual([r["estado"] for r in s["tentativas"]], ["tempo", "confirmada", "confirmada"])
        s = self.atuar(s, "aprovar")
        self.f.configurar_time("dupla", perfis(), 4, 1)
        s = self.atuar(s, "reiniciar", equipe="dupla", versao=2)
        s = self.atuar(s)
        with patch("packages.providers.acp.despachar", side_effect=AssertionError("repetiu análise")):
            uso = consumo(self.abrir().revisoes())
        self.assertEqual({e["versao"] for e in uso}, {1, 2})
        self.assertEqual([sum(g[k] for g in uso) for k in ("reservas", "confirmadas", "falhas", "medidas")],
                         [5, 4, 1, 5])

    def test_expiracao_entre_pareceres_preserva_o_primeiro(self):
        self.nova()
        senha = token_urlsafe(24)
        self.f.proteger("gestor", token_urlsafe(24))
        self.f.operador("criar", "operador", "operador", senha)
        self.f.entrar("operador", senha)
        s = self.f.analise(*PAR)
        def esgotar(fase, etapa):
            if fase == "apos_retorno" and etapa == "integridade":
                self.agora += 900

        with self.assertRaises(PermissionError):
            self.atuar(s, corte=esgotar)
        self.f.entrar("operador", senha)
        s = self.f.analise(*PAR)
        self.assertEqual((s["estado"], s["pareceres"], s["saldo"]), ("pronta", 1, 2))
        with patch("packages.providers.acp.despachar", side_effect=AssertionError("repetiu análise")):
            self.assertEqual(self.atuar(s)["pareceres"], 2)

    def test_versao_transplantada_ou_provedor_modificado_impede_retomada(self):
        s = self.atuar(self.nova(), "passo")
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            dados = json.loads(db.execute("SELECT dados FROM analises").fetchone()[0])
            dados["eventos"][1]["provedor"] = "local"
            db.execute("UPDATE analises SET dados=?,resumo=?", (json.dumps(dados), chave_registro(dados)))
        with self.assertRaises(ValueError):
            self.atuar(s)
        with self.assertRaises(ValueError):
            salvar(self.f, self.pasta / "invalida")

    def test_terminal_consulta_publicacao_e_processamento(self):
        def chamar(cmd, esperado=0):
            saida = StringIO()
            with redirect_stdout(saida), redirect_stderr(StringIO()):
                codigo = main(["--pasta", str(self.pasta), *cmd.split()])
            self.assertEqual(codigo, esperado)
            if codigo == 0:
                return json.loads(saida.getvalue())

        nome = "publicar-equipe dupla --versao 0 --teto 3 "
        comando = nome + "--integridade acp cobertura local 15 --variacao processo robusto acp 20"
        self.assertEqual(chamar(comando)["perfis"], perfis())
        self.assertEqual(chamar("equipes"), [chamar(comando)])
        prefixo = "analise exemplo revisao "
        chamar(prefixo + "criar", 3)
        chamar(prefixo + "criar --equipe dupla", 2)
        s = chamar(prefixo + "criar --equipe dupla --versao 1")
        s = chamar(prefixo + "processar --pedido " + s["pedido"])
        self.assertEqual((s["pareceres"], s["saldo"], s["estado"]), (2, 1, "revisao"))
        self.assertEqual([e["confirmadas"] for e in chamar("consumo")], [1, 1])
