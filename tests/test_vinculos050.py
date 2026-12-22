"""Vínculo, retomada e disparos por evento no perfil descartável do Desktop."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from estudio import preparar
from tests.test_rotinas049 import pedido
from packages.orchestration import rotinas


class Vinculos(unittest.TestCase):
    def setUp(self):
        pasta = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=pasta))
        self.t = 2000000000
        self.s = rotinas.Rotinas(relogio=lambda: self.t)
        self.s.raiz.mkdir(parents=True)
        self.iniciar = self.enterContext(patch.object(self.s, "iniciar"))
        self.modelo = self.enterContext(patch.object(rotinas.modelos_http, "responder",
                                                     return_value=("Parecer", 0, 12, 6)))
        self.catalogo = preparar(self.s.raiz / "dados-estudio-18", desktop=True).livre.catalogo
        self.c = self.catalogo.executar(dict(acao="catalogo"))
        for nome in ("Autor", "Revisor"):
            self.salvar("agente", dict(id="", nome=nome, instrucoes="Papel de " + nome,
                        provedor="ollama", modelo_real="qwen3:4b-instruct", ferramentas=[],
                        permissoes=["enviar", "receber"], teto=0, modelo="cobertura",
                        icone="book", cor="blue"))
        self.ids = [a["id"] for a in self.c["agentes"]]
        self.salvar("grupo", dict(id="", nome="Estudos", membros=self.ids))
        self.grupo = self.c["grupos"][0]["id"]

    def salvar(self, acao, dados):
        self.c = self.catalogo.executar(dict(acao=acao, versao=self.c["versao"], dados=dados))

    def editar(self, **campos):
        a = next(a for a in self.c["agentes"] if a["id"] == self.ids[0])
        self.salvar("agente", {k: v for k, v in a.items() if k != "gasto"} | campos)

    def painel(self):
        return self.s.executar(dict(acao="painel"))

    def criar(self, canal="grupo", modo="analisar", **kwargs):
        d = next(d for d in self.painel()["destinos"] if d["canal"] == canal)
        vinculo = dict(canal=canal, id=d["id"], referencia=d["referencia"], confirmar=True,
                       objetivo="Revisar" if modo == "analisar" else "", modo=modo)
        return pedido(agente=d["nome"], vinculo=vinculo, **kwargs)

    def avisos(self, canal="grupo", chave=None):
        return self.s.executar(dict(acao="canal", canal=canal, id=chave or self.grupo))["avisos"]

    def test_permissoes_e_limite(self):
        d = self.criar()
        for mudanca in ({"confirmar": False}, {"instrucoes": "substituir"}, {"referencia": ""}):
            with self.assertRaises(ValueError):
                self.s.executar(d | dict(vinculo=d["vinculo"] | mudanca))
        for mudanca in (dict(ia={}), dict(limite=11, intervalo=5), dict(agente="Outro")):
            with self.assertRaises(ValueError):
                self.s.executar(d | mudanca)
        self.editar(permissoes=["receber"])
        with self.assertRaises(ValueError):
            self.s.executar(self.criar())
        self.editar(permissoes=["enviar"])
        with self.assertRaises(ValueError):
            self.s.executar(self.criar(modo="aviso"))
        self.assertFalse(self.painel()["rotinas"])

    def test_direto_aviso_sem_inferencia(self):
        d = self.criar("direto", "aviso")
        self.s.executar(d)
        self.s.executar(d)
        self.s.trabalhar()
        self.assertEqual(len(self.avisos("direto", d["vinculo"]["id"])), 1)
        self.assertFalse(self.avisos())
        self.modelo.assert_not_called()

    def test_grupo_pareceres_sem_conteudo_da_fonte(self):
        d = self.criar(tipo="pagina", alvo="https://www.python.org/", termo="inscricoes")
        self.s.executar(d)
        with patch.object(rotinas.navegador049, "observar", return_value="texto bruto inscricoes") as ler:
            self.s.trabalhar()
            self.s.trabalhar()
        ler.assert_called_once()
        self.assertEqual(self.modelo.call_count, 2)
        for i, chamada in enumerate(self.modelo.call_args_list):
            prompt = chamada.args[1]
            for termo in ("texto bruto", d["alvo"], d["termo"]):
                self.assertNotIn(termo, prompt)
            contexto = json.loads(prompt.splitlines()[-1])
            self.assertEqual(contexto["pareceres"], ["Parecer"] * i)
            self.assertEqual(contexto["instrucoes"], self.c["agentes"][i]["instrucoes"])
        aviso, = self.avisos()
        self.assertEqual(len(aviso["equipe"]), 2)
        self.assertFalse(any(self.avisos("direto", chave) for chave in self.ids))
        self.salvar("grupo", dict(id=self.grupo, nome="Estudos", membros=self.ids[::-1]))
        self.assertFalse(self.avisos())

    def test_historico_de_grupo_reaberto_sem_reenvio(self):
        d = self.criar()
        self.s.executar(d)
        self.s.trabalhar()
        r, = self.painel()["rotinas"]
        nova = rotinas.Rotinas(relogio=lambda: self.t)
        consulta = dict(acao="historico", id=r["id"], versao=r["versao"])
        item, = nova.executar(consulta)["execucoes"]
        self.assertEqual([(m["entrada"], m["saida"]) for m in item["respostas"]], [(12, 6), (12, 6)])
        self.assertEqual(nova.executar(consulta)["execucoes"], [item])
        for privado in ("Parecer", "instrucoes", "objetivo", "referencia", "vinculos"):
            self.assertNotIn(privado, json.dumps(item))
        self.assertEqual(self.modelo.call_count, 2)
        self.assertEqual(len(self.avisos()), 1)

    def test_retirada_entre_chamadas(self):
        def retirar(*args, **kwargs):
            self.editar(permissoes=["enviar"])
            return "Parecer", 0, 9, 4
        self.modelo.side_effect = retirar
        self.s.executar(self.criar())
        self.s.trabalhar()
        self.modelo.assert_called_once()
        r, = self.painel()["rotinas"]
        self.assertEqual(r["estado"], "pausada")
        self.assertEqual(len(r["equipe"]), 1)
        self.assertIn("lembrete", r["ultimo"])
        with self.assertRaises(ValueError):
            self.s.executar(dict(acao="retomar", id=r["id"], versao=r["versao"]))
        self.assertFalse(self.painel()["avisos"])

    def test_conexao_alterada_antes_de_iniciar(self):
        self.s.executar(self.criar())
        cfg = rotinas.config_modelos.configuracao("ollama")
        with patch.object(rotinas.config_modelos, "configuracao", return_value=cfg | dict(revisao="outra")):
            with self.s._banco() as db:
                self.assertEqual(self.s._reservar(db), {})
        self.assertEqual(self.painel()["rotinas"][0]["estado"], "pausada")
        self.modelo.assert_not_called()

    def test_chamada_incerta_nao_repetida(self):
        self.modelo.side_effect = [("Parecer", 0, 8, 3), OSError()]
        self.s.executar(self.criar())
        self.s.trabalhar()
        self.s.trabalhar()
        r, = self.painel()["rotinas"]
        self.assertEqual((r["estado"], len(r["equipe"])), ("incerta", 1))
        self.s.executar(dict(acao="conciliar", id=r["id"], versao=r["versao"]))
        self.assertFalse(self.avisos())
        self.assertEqual(self.modelo.call_count, 2)

    def test_evento_simultaneo_e_reinicio(self):
        d = self.criar(por_evento=True)
        self.s.executar(d)
        self.s.trabalhar()
        self.modelo.assert_not_called()
        with self.s._banco() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM rotinas WHERE pendente=1").fetchone()[0], 0)
        evento = str(uuid4())
        with ThreadPoolExecutor(2) as pool:
            resultados = list(pool.map(lambda e: self.s.evento(d["id"], e), [evento] * 2))
        self.assertEqual(sum(r["repetido"] for r in resultados), 1)
        self.s.trabalhar()
        outra = rotinas.Rotinas(relogio=lambda: self.t)
        self.assertTrue(outra.evento(d["id"], evento)["repetido"])
        with self.assertRaises(ValueError):
            outra.evento(d["id"], str(uuid4()))
        outra.trabalhar()
        self.assertEqual(len(self.avisos()), 1)
        self.assertEqual(self.modelo.call_count, 2)

    def test_medir_omissoes_em_serie_controlada(self):
        # Primeira referência, mudanças, falha e recuperação devem chegar ao grupo.
        serie = ["aberto", "aberto", "fechado", "fechado", OSError(), OSError(),
                 "fechado", "aberto", "aberto", "fechado"]
        d = self.criar(modo="aviso", tipo="pagina", alvo="https://example.org/",
                       intervalo=5, limite=len(serie), termo="aberto")
        self.s.executar(d)
        with patch.object(rotinas.navegador049, "observar", side_effect=serie) as ler:
            for _ in serie:
                with self.s._banco() as db:
                    r = self.s._reservar(db)
                self.s._processar(r)
                self.s = rotinas.Rotinas(relogio=lambda: self.t)
                with self.s._banco() as db:
                    self.assertFalse(self.s._reservar(db))
                self.t += 300
        self.assertEqual(ler.call_count, 10)
        self.assertEqual([a["numero"] for a in reversed(self.avisos())], [1, 3, 5, 7, 8, 10])
        self.assertFalse(any(self.avisos("direto", chave) for chave in self.ids))
        self.modelo.assert_not_called()

    def test_disparo_recusa_escopo_e_vencimento(self):
        d = pedido(por_evento=True)
        for mudanca in (dict(atraso=1), dict(intervalo=5), dict(por_evento=1)):
            with self.assertRaises(ValueError):
                self.s.executar(d | mudanca)
        self.s.executar(d)
        with self.assertRaises(ValueError):
            self.s.evento(d["id"], "texto")
        self.s.executar(dict(acao="parar"))
        with self.assertRaises(ValueError):
            self.s.evento(d["id"], str(uuid4()))
        self.s.executar(dict(acao="retomar", id=d["id"], versao=2))
        self.t += 86400
        with self.assertRaises(ValueError):
            self.s.evento(d["id"], str(uuid4()))
        self.assertFalse(self.painel()["avisos"])
