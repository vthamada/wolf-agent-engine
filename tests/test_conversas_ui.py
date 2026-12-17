"""Ensaios de canais e delegação com catálogo, lote e relógio sintéticos."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from wolf_engine import WorkerBusy
from packages.agents import mensagens_grupo
from packages.agents import catalogo_grupos
from packages.orchestration.fila import Fila
from packages.agents.catalogo_grupos import Catalogo, ErroCatalogo
from apps.studio.mesa_ui import ErroMesa, Mesa


class ConversasTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.fila = Fila(self.pasta, "local", "piloto", relogio=lambda: 1000)
        self.mesa = Mesa(self.fila)
        self.banco = Catalogo(self.fila).arquivo
        self.exemplo = dict(acao="exemplo", versao=0)

    def iniciar(self):
        estado = self.mesa.executar(self.exemplo)
        self.a, self.b, self.c = [p["id"] for p in estado["agentes"]]
        self.grupo = estado["grupos"][0]["id"]
        return estado

    def catalogo(self):
        return self.mesa.executar(dict(acao="catalogo"))

    def consulta(self, canal="grupo", alvo=None):
        return self.mesa.executar(dict(acao="conversa", canal=canal, id=alvo or self.grupo))

    def pedido(self, **opcoes):
        dados = dict(acao="mensagem", versao=self.catalogo()["versao"], canal="grupo",
                     id=self.grupo, origem=0, destino="", tarefa="analisar")
        dados.update(opcoes)
        return dados

    def enviar(self, **opcoes):
        return self.mesa.executar(self.pedido(**opcoes))["recibos"][-1]

    def editar(self, chave, **mudancas):
        estado = self.catalogo()
        perfil = next(p for p in estado["agentes"] if p["id"] == chave)
        perfil.pop("gasto")
        return self.mesa.executar(dict(acao="agente", versao=estado["versao"], dados=dict(perfil, **mudancas)))

    def equipe(self, chave, nome, membros):
        return self.mesa.executar(dict(acao="grupo", versao=self.catalogo()["versao"],
                                      dados=dict(id=chave, nome=nome, membros=membros)))

    def test_exemplo_uma_vez_sem_debito_e_sem_gravacao_parcial(self):
        with patch.object(catalogo_grupos, "_coletar", side_effect=AssertionError):
            salvar = catalogo_grupos._salvar

            def cortar(db, d, *args):
                salvar(db, d, *args)
                if d["acao"] == "grupo":
                    raise RuntimeError("Interrupção sintética.")

            with patch.object(catalogo_grupos, "_salvar", cortar), self.assertRaises(ErroMesa):
                self.iniciar()
            self.assertEqual(self.catalogo(), dict(versao=0, agentes=[], grupos=[],
                             uso=dict(agentes={}, tentativas=0, pendente=0, entrada=0, saida=0, sem_medicao=0)))
            estado = self.iniciar()
            self.assertEqual([a["nome"] for a in estado["agentes"]], ["Atlas", "Iris", "Orion"])
            self.assertEqual([a["gasto"] for a in estado["agentes"]], [0, 0, 0])
            self.assertEqual(estado["grupos"][0]["membros"], [self.a, self.b, self.c])
            self.assertEqual(estado["grupos"][0]["passos"], [])
            for versao in (0, 1, False):
                with self.assertRaises(ErroMesa):
                    self.mesa.executar(dict(self.exemplo, versao=versao))
            self.assertEqual(self.catalogo(), estado)

    def test_direto_restringe_destino_e_preserva_identidade(self):
        self.iniciar()
        r = self.enviar(canal="direto", id=self.a, destino=self.a, tarefa="integridade")
        self.assertFalse(r["automatico"])
        self.assertEqual(set(r), {"seq", "instante", "agente", "nome", "icone", "cor",
                                  "modelo", "provedor", "resumo", "tarefa", "origem", "automatico"})
        self.editar(self.a, nome="Outro", icone="star", provedor="claude-code")
        self.assertEqual(self.consulta("direto", self.a)["recibos"], [r])
        self.assertEqual((r["nome"], r["icone"], r["provedor"]), ("Atlas", "shield", "codex"))
        self.assertEqual(self.consulta("direto", self.b)["recibos"], [])
        self.assertEqual(self.consulta()["recibos"], [])
        with self.assertRaises(ErroMesa):
            self.enviar(origem=r["seq"])
        for opcoes in (dict(id=self.a, destino=""), dict(id=self.a, destino=self.b),
                       dict(id=self.a, destino=self.a, origem=r["seq"]), dict(id=self.b, destino=self.b)):
            with self.assertRaises(ErroMesa):
                self.enviar(canal="direto", **opcoes)

    def test_coordenador_reabre_delega_e_nao_recoleta(self):
        self.iniciar()
        raiz = self.enviar(tarefa="integridade")
        self.assertTrue(raiz["automatico"])
        self.assertEqual(raiz["agente"], self.a)
        self.assertIn("r00005", raiz["resumo"])
        self.mesa = Mesa(Fila(self.pasta, "local", "piloto", existente=True, relogio=lambda: 1234))
        with patch.object(catalogo_grupos, "_coletar", side_effect=AssertionError):
            resposta = self.enviar(tarefa="variacao", origem=raiz["seq"])
            self.assertEqual((resposta["agente"], resposta["instante"]), (self.b, 1234))
            self.assertTrue(resposta["automatico"])
            self.assertIn("1 pedido respondido", resposta["resumo"])
            self.assertIn("r00005", resposta["resumo"])
            fim = self.enviar(destino=self.c, origem=resposta["seq"])
            self.assertFalse(fim["automatico"])
            self.assertEqual(self.consulta()["recibos"], [raiz, resposta, fim])
        estado = self.catalogo()
        self.assertEqual([p["gasto"] for p in estado["agentes"]], [1, 1, 1])
        self.assertEqual(estado["grupos"][0]["passos"], [])

    def test_mencao_sem_substituicao_e_coordenador_escolhe_primeiro_elegivel(self):
        self.iniciar()
        self.editar(self.c, permissoes=["ler", "receber"])
        self.editar(self.a, ferramentas=[])
        with self.assertRaises(ErroMesa):
            self.enviar(destino=self.a)
        with self.assertRaises(ErroMesa):
            self.enviar(tarefa="variacao")
        r = self.enviar()
        self.assertEqual(r["agente"], self.c)
        self.editar(self.a, ferramentas=["integridade"])
        with self.assertRaises(ErroMesa):
            self.enviar(destino=self.a, tarefa="variacao")
        self.assertEqual(self.enviar()["agente"], self.a)

    def test_revogacao_ciclos_duplicatas_e_ramos(self):
        self.iniciar()
        raiz = self.enviar()
        self.editar(self.a, permissoes=["ler"])
        with self.assertRaisesRegex(ErroMesa, "enviar"):
            self.enviar(origem=raiz["seq"], destino=self.b)
        self.editar(self.a, permissoes=["ler", "enviar", "receber"])
        self.editar(self.b, permissoes=["enviar"])
        with self.assertRaisesRegex(ErroMesa, "receber"):
            self.enviar(origem=raiz["seq"], destino=self.b)
        self.editar(self.b, permissoes=["receber", "enviar"])
        filho = self.enviar(origem=raiz["seq"], destino=self.b)
        for origem, destino in ((raiz, self.a), (filho, self.a), (filho, self.b), (raiz, self.b)):
            with self.assertRaises(ErroMesa):
                self.enviar(origem=origem["seq"], destino=destino)
        outro = self.enviar(origem=raiz["seq"], destino=self.c)
        self.assertEqual(self.consulta()["recibos"], [raiz, filho, outro])
        with self.assertRaises(ErroMesa):
            self.enviar(origem=raiz["seq"])

    def test_isolamento_e_troca_da_composicao(self):
        self.iniciar()
        raiz = self.enviar()
        outro = self.equipe("", "Segunda equipe", [self.a, self.b])["grupos"][-1]["id"]
        with self.assertRaises(ErroMesa):
            self.enviar(id=outro, origem=raiz["seq"], destino=self.b)
        with self.assertRaises(ErroMesa):
            self.enviar(id=outro, destino=self.c)
        self.assertEqual(self.consulta(alvo=outro)["recibos"], [])
        self.equipe(self.grupo, "Renomeado", [self.a, self.b, self.c])
        self.assertEqual(self.consulta()["recibos"], [raiz])
        self.equipe(self.grupo, "Renomeado", [self.c, self.a])
        self.equipe(self.grupo, "Renomeado", [self.a, self.b, self.c])
        self.assertEqual(self.consulta()["recibos"], [])
        with self.assertRaises(ErroMesa):
            self.enviar(origem=raiz["seq"], destino=self.b)
        self.assertEqual(self.catalogo()["agentes"][0]["gasto"], 1)

    def test_migrar_catalogo_05_apenas_no_commit_e_compartilhar_saldo(self):
        self.iniciar()
        self.editar(self.a, teto=2)
        self.mesa.executar(dict(acao="avancar_grupo", versao=self.catalogo()["versao"], grupo=self.grupo))
        inicial = self.catalogo()
        self.assertEqual(self.consulta()["recibos"], [])
        real = mensagens_grupo._entregar

        def cortar(*args):
            real(*args)
            raise RuntimeError("Interrupção simulada.")

        with patch.object(mensagens_grupo, "_entregar", cortar), self.assertRaises(ErroMesa):
            self.enviar()
        with closing(sqlite3.connect(self.banco)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (0,))
            self.assertEqual(sorted(r[0] for r in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")),
                             sorted(catalogo_grupos._SQL))
        self.assertEqual(self.catalogo(), inicial)
        self.enviar(canal="direto", id=self.a, destino=self.a)
        self.assertEqual(self.catalogo()["grupos"][0]["passos"], inicial["grupos"][0]["passos"])
        self.assertEqual(self.catalogo()["agentes"][0]["gasto"], 2)
        with self.assertRaisesRegex(ErroMesa, "saldo"):
            self.enviar(destino=self.a)
        reinicio = self.mesa.executar(dict(acao="reiniciar_grupo", grupo=self.grupo, versao=self.catalogo()["versao"]))
        self.assertIn("saldo", reinicio["grupos"][0]["bloqueio"])

    def test_repeticao_e_concorrencia_debitam_uma_vez(self):
        self.iniciar()
        outra = Catalogo(Fila(self.pasta, "local", "piloto", existente=True, relogio=lambda: 1001))
        d = self.pedido()

        def enviar(catalogo):
            try:
                catalogo.executar(d)
                return True
            except (WorkerBusy, ErroCatalogo):
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(enviar, [Catalogo(self.fila), outra])), 1)
        self.assertFalse(enviar(outra))
        self.assertEqual(self.catalogo()["agentes"][0]["gasto"], 1)
        self.assertEqual(len(self.consulta()["recibos"]), 1)

    def test_recusa_corpos_livres_e_formatos_invalidos(self):
        antes = self.iniciar()
        catalogo = Catalogo(self.fila)
        valido = self.pedido()
        with patch.object(catalogo_grupos, "_coletar", side_effect=AssertionError):
            for mudanca in (dict(canal="externo"), dict(destino=[]), dict(destino="Atlas"),
                            dict(destino="e"*32), dict(id="e"*32), dict(versao=True),
                            dict(tarefa="texto"), dict(texto="isca"), dict(agente=self.a),
                            dict(origem=-1), dict(origem=True), dict(origem=2**63)):
                with self.assertRaises(ErroCatalogo):
                    catalogo.executar(dict(valido, **mudanca))
            with self.assertRaises(ErroMesa):
                self.enviar(texto="isca")
        self.assertEqual(self.catalogo(), antes)

    def test_limite_50_recibos_cronologicos(self):
        self.iniciar()
        self.editar(self.a, teto=51)
        lote = catalogo_grupos._coletar()
        with patch.object(catalogo_grupos, "_coletar", return_value=lote):
            for _ in range(51):
                self.enviar(destino=self.a)
        itens = self.consulta()["recibos"]
        self.assertEqual([r["seq"] for r in itens], list(range(2, 52)))
        self.assertEqual(self.catalogo()["agentes"][0]["gasto"], 51)
