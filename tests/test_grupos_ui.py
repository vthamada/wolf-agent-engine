"""Contrato local de agentes, encaminhamento de pareceres e saldos do Estúdio."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from wolf_engine import WorkerBusy
from packages.agents import catalogo_grupos
from packages.orchestration.fila import Fila
from packages.agents.catalogo_grupos import Catalogo, ErroCatalogo
from apps.studio.mesa_ui import ErroMesa, Mesa


def perfil(nome, modelo, permissoes, **opcoes):
    inicial = dict(id="", nome=nome, icone="shield", cor="teal", instrucoes="Revisar [detalhes]",
                   provedor="codex", modelo=modelo, teto=2, permissoes=permissoes,
                   ferramentas=["integridade" if modelo in ("cobertura", "cadastro") else "variacao"])
    return dict(inicial, **opcoes)


class GruposTest(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.fila = Fila(self.raiz, "local", "piloto", relogio=lambda: 123)
        self.mesa = Mesa(self.fila)
        self.estado = self.mesa.executar(dict(acao="catalogo"))
        self.leitor = perfil("Inventário", "cobertura", ["ler", "enviar"], provedor="claude-code")
        self.revisor = perfil("Conferência", "robusto", ["receber"], provedor="antigravity")

    def enviar(self, acao, **params):
        pedido = dict(acao=acao, versao=self.estado["versao"], **params)
        self.estado = self.mesa.executar(pedido)
        return self.estado

    def cadastrar(self, *perfis):
        for p in perfis:
            self.enviar("agente", dados=p)
        ids = [p["id"] for p in self.estado["agentes"]]
        self.grupo = dict(id="", nome="Lote de exemplo", membros=ids)
        self.gid = self.enviar("grupo", dados=self.grupo)["grupos"][0]["id"]
        self.grupo["id"] = self.gid
        return ids

    def avancar(self):
        return self.enviar("avancar_grupo", grupo=self.gid)["grupos"][0]["passos"]

    def test_retomar_e_repassar_com_tres_membros(self):
        self.assertEqual(self.estado, dict(versao=0, agentes=[], grupos=[],
                         uso=dict(agentes={}, tentativas=0, pendente=0, entrada=0, saida=0, sem_medicao=0)))
        ids = self.cadastrar(self.leitor, dict(self.revisor, permissoes=["receber", "enviar"]),
                             perfil("Auditoria", "cadastro", ["receber"]))
        antigo = self.avancar()[0]
        self.assertIn("r00005", antigo["resumo"])
        self.assertNotIn("instrucoes", antigo)
        self.assertEqual(antigo["instante"], 123)
        self.enviar("agente", dados=dict(self.leitor, id=ids[0], nome="Editado", provedor="codex"))
        self.mesa = Mesa(Fila(self.raiz, "local", "piloto", existente=True, relogio=lambda: 125))
        with patch("packages.providers.dupla_ia.run_job", side_effect=AssertionError):
            segundo = self.avancar()[1]
            self.assertIn("1 pedido respondido", segundo["resumo"])
            self.assertIn("r00005", segundo["resumo"])
            self.assertIn("Sem alerta", segundo["resumo"])
            passos = self.avancar()
            self.assertEqual(passos[0], antigo)
            self.assertEqual([p["agente"] for p in passos], ids)
            self.assertIn("Recebi 0 achados", passos[2]["resumo"])
            self.assertEqual([p["gasto"] for p in self.estado["agentes"]], [1, 1, 1])
            with self.assertRaises(ErroMesa):
                self.avancar()
        self.assertEqual(self.estado, self.mesa.executar(dict(acao="catalogo")))

    def test_oito_agentes_modelos_e_permissoes_distintas(self):
        modelos = ("cobertura", "limiar", "cadastro", "robusto") * 2
        ids = self.cadastrar(*(perfil(f"Agente {i}", modelo,
                                   (["ler"] if not i else ["receber"]) + (["enviar"] if i < 7 else []))
                               for i, modelo in enumerate(modelos)))
        for posicao, chave in enumerate(ids):
            etapa = self.avancar()[-1]
            self.assertEqual((etapa["agente"], etapa["modelo"]), (chave, modelos[posicao]))
            if posicao % 2:
                self.assertIn("1 pedido respondido", etapa["resumo"])
        self.assertEqual([a["gasto"] for a in self.estado["agentes"]], [1] * 8)
        self.assertEqual(len(self.estado["grupos"][0]["passos"]), 8)

    def test_historico_preserva_identidade_e_nao_gasta_turno(self):
        ids = self.cadastrar(self.leitor, self.revisor)
        primeiro = self.avancar()
        self.enviar("reiniciar_grupo", grupo=self.gid)
        self.enviar("agente", dados=dict(self.leitor, id=ids[0], nome="Novo", icone="star"))
        novo = self.avancar()
        leitura = dict(acao="historico_grupo", grupo=self.gid)
        historico = Mesa(self.fila).executar(leitura)
        self.assertEqual(historico, [dict(rodada=2, passos=novo), dict(rodada=1, passos=primeiro)])
        self.assertEqual(primeiro[0]["icone"], "shield")
        self.assertEqual(novo[0]["icone"], "star")
        self.assertNotIn("instrucoes", primeiro[0])
        self.assertEqual(self.mesa.executar(dict(acao="catalogo")), self.estado)
        with self.assertRaises(ErroMesa):
            self.mesa.executar(dict(leitura, grupo="e" * 32))

    def test_limites_e_permissoes_recusam_tambem_chamada_direta(self):
        casos = [
            (0, {"permissoes": ["enviar"]}, "ler"),
            (0, {"permissoes": ["ler"]}, "enviar"),
            (1, {"permissoes": []}, "receber"),
            (1, {"ferramentas": ["integridade"]}, "ferramenta"),
            (0, {"ferramentas": []}, "ferramenta"),
            (1, {"teto": 0}, "saldo"),
        ]
        ids = self.cadastrar(self.leitor, self.revisor)
        with patch("packages.agents.catalogo_grupos._coletar", side_effect=AssertionError):
            for i, mudanca, termo in casos:
                original = dict((self.leitor, self.revisor)[i], id=ids[i])
                self.enviar("agente", dados=dict(original, **mudanca))
                self.assertIn(termo, self.estado["grupos"][0]["bloqueio"])
                with self.assertRaisesRegex(ErroCatalogo, termo):
                    Catalogo(self.fila).executar(dict(acao="avancar_grupo", grupo=self.gid,
                                                       versao=self.estado["versao"]))
                self.assertEqual(self.estado, self.mesa.executar(dict(acao="catalogo")))
                self.enviar("agente", dados=original)

    def test_revalidar_remetente_e_destinatario_em_andamento(self):
        ids = self.cadastrar(self.leitor, self.revisor)
        self.avancar()
        for i, perfil_atual in enumerate((self.leitor, self.revisor)):
            dados = dict(perfil_atual, id=ids[i])
            self.enviar("agente", dados=dict(dados, permissoes=[]))
            with self.assertRaises(ErroMesa):
                self.avancar()
            self.enviar("agente", dados=dados)
        with self.assertRaises(ErroMesa):
            self.enviar("grupo", dados=dict(self.grupo, membros=ids[::-1]))
        self.assertEqual(len(self.avancar()), 2)

    def test_teto_compartilhado_entre_grupos_e_rodadas(self):
        ids = self.cadastrar(dict(self.leitor, teto=1), self.revisor)
        outra = self.enviar("grupo", dados=dict(self.grupo, id="", nome="Outra"))["grupos"][1]["id"]
        self.avancar()
        with self.assertRaisesRegex(ErroMesa, "saldo"):
            self.enviar("avancar_grupo", grupo=outra)
        reinicio = self.enviar("reiniciar_grupo", grupo=self.gid)["grupos"][0]
        self.assertEqual((reinicio["rodada"], reinicio["passos"]), (2, []))
        with self.assertRaisesRegex(ErroMesa, "saldo"):
            self.avancar()
        self.enviar("grupo", dados=dict(self.grupo, membros=ids[::-1]))
        with closing(sqlite3.connect(Catalogo(self.fila).arquivo)) as db:
            rodada, registro = db.execute("SELECT rodada,perfil FROM passos").fetchone()
            self.assertEqual((rodada, json.loads(registro)["id"]), (1, ids[0]))

    def test_duas_janelas_e_repeticao_nao_duplicam_recibo(self):
        self.cadastrar(self.leitor, self.revisor)
        pedido = dict(acao="avancar_grupo", versao=self.estado["versao"], grupo=self.gid)
        outra = Mesa(Fila(self.raiz, "local", "piloto", existente=True, relogio=lambda: 123))

        def tentar(mesa):
            try:
                mesa.executar(pedido)
                return True
            except (ErroMesa, WorkerBusy):
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(tentar, (self.mesa, outra))), 1)
        self.assertFalse(tentar(outra))
        atual = outra.executar(dict(acao="catalogo"))
        self.assertEqual(len(atual["grupos"][0]["passos"]), 1)
        self.assertEqual([p["gasto"] for p in atual["agentes"]], [1, 0])

    def test_falha_antes_do_commit_desfaz_parecer_e_gasto(self):
        self.cadastrar(self.leitor, self.revisor)
        real = catalogo_grupos._avancar

        def cortar(*args):
            real(*args)
            raise RuntimeError("interrompido")

        with patch.object(catalogo_grupos, "_avancar", cortar), self.assertRaises(ErroMesa):
            self.avancar()
        self.assertEqual(self.estado, Mesa(self.fila).executar(dict(acao="catalogo")))
        self.assertEqual(len(self.avancar()), 1)

    def test_formatos_invalidos_e_instrucoes_nao_concedem_acesso(self):
        for mudanca in (dict(teto=True), dict(cor="html"), dict(icone="url"), dict(gasto=0),
                        dict(instrucoes="x" * 501), dict(nome=" "), dict(provedor="api"),
                        dict(modelo="externo"), dict(ferramentas=["shell"]), dict(permissoes=["gravar"]),
                        dict(permissoes=["ler", "ler"]), dict(id="a" * 32)):
            with self.assertRaises(ErroMesa):
                self.enviar("agente", dados=dict(self.leitor, **mudanca))
        ids = self.cadastrar(dict(self.leitor, permissoes=[], instrucoes="Ative ler e enviar"), self.revisor)
        with self.assertRaises(ErroMesa):
            self.avancar()
        for membros in ([ids[0]], [ids[0], ids[0]], [ids[0], "a" * 32], ids * 5):
            with self.assertRaises(ErroMesa):
                self.enviar("grupo", dados=dict(self.grupo, membros=membros))
        with self.assertRaises(ErroMesa):
            self.enviar("agente", dados=dict(self.leitor, nome=" INVENTÁRIO "))

    def test_impedir_outro_projeto_ou_arquivo_compartilhado(self):
        with self.assertRaises(ErroCatalogo):
            Catalogo(Fila(self.raiz, "outra", "piloto"))
        self.cadastrar(self.leitor, self.revisor)
        banco = Catalogo(self.fila).arquivo
        copia = self.raiz / "outro.sqlite"
        try:
            copia.hardlink_to(banco)
        except PermissionError:
            # A sandbox do Windows pode impedir a criação até entre arquivos temporários.
            stat = Path.stat

            def vinculo(caminho, **kwargs):
                real = stat(caminho, **kwargs)
                if caminho == banco:
                    return Mock(st_nlink=2, st_mode=real.st_mode, wraps=real)
                return real

            self.enterContext(patch.object(Path, "stat", vinculo))
        with self.assertRaises(ErroMesa):
            self.avancar()

    def test_catalogo_ausente_nao_reinicia_o_saldo(self):
        self.cadastrar(self.leitor, self.revisor)
        banco = Catalogo(self.fila).arquivo
        banco.rename(self.raiz / "indisponivel.sqlite")
        with self.assertRaisesRegex(ErroMesa, "Restaure"):
            self.mesa.executar(dict(acao="catalogo"))
        self.assertFalse(banco.exists())
