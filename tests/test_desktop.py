"""Regressões de autorização sem chamar provedores ou abrir um piloto."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Thread
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from estudio import preparar, Estudio
from packages.providers import config_modelos as config, modelos_http
from packages.agents import livre
from apps.studio.mesa_ui import ErroMesa


class Desktop(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        env = patch.dict(os.environ, LOCALAPPDATA=pasta.name)
        env.start()
        self.addCleanup(env.stop)
        self.mesa = preparar(self.raiz / "desktop", desktop=True)

    def test_sem_demonstracao(self):
        c = self.mesa.executar({"acao": "catalogo"})
        self.assertEqual((c["agentes"], c["grupos"], c["uso"]["tentativas"]), ([], [], 0))
        with self.mesa._fila._conexao("ler") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM fila").fetchone()[0], 0)

    def test_rotas_do_desktop(self):
        with Estudio(self.mesa, desktop=True) as servidor:
            thread = Thread(target=servidor.atender)
            thread.start()
            try:
                for rota, acao, esperado in (("/", None, 200), ("/mesa", "exemplo", 403),
                                             ("/mesa", "estado", 403), ("/laboratorio", "estado", 403),
                                             ("/empresa/acesso", "estado", 403), ("/mesa", "catalogo", 200),
                                             ("/assinatura", "conexoes", 200)):
                    cliente = HTTPConnection(servidor.host, timeout=15)
                    try:
                        cabecalhos = {"Origin": servidor.origem, "X-Wolf": servidor.chave,
                                      "Content-Type": "application/json"}
                        cliente.request("POST" if acao else "GET", rota, json.dumps(dict(acao=acao))
                                        if acao else None, cabecalhos)
                        resposta = cliente.getresponse()
                        corpo = resposta.read()
                        self.assertEqual(resposta.status, esperado)
                        if not acao:
                            self.assertIn(b'<html lang="pt-BR" data-desktop>', corpo)
                        if acao == "conexoes":
                            self.assertNotIn(b'"chave"', corpo)
                    finally:
                        cliente.close()
            finally:
                servidor.fim = True
                thread.join(10)

    def test_configuracao_e_destino(self):
        dados = self.mesa.livre.executar({"acao": "conexoes"})["conexoes"]
        self.assertEqual(set(dados), set(config.HTTP))
        for p, c in dados.items():
            self.assertNotIn("chave", c)
            self.assertEqual(c["configurado"], p in config.LOCAIS)
            if p != "compatible-api":
                modelos_http.validar_url(p, c["url"])
            with self.assertRaises(ValueError):
                modelos_http.validar_url(p, "http://localhost")
        with self.assertRaises(ValueError):
            modelos_http.validar_url("compatible-api", "https://127.0.0.1/v1")
        with self.assertRaises(ErroMesa):
            self.mesa.livre.executar(dict(acao="configurar_conexao", provedor="openai-api",
                url=config.URLS["openai-api"], chave="", modelos=[], limite=1, max_saida=128))

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_segredo_efemero_cota_atomica_revogacao(self):
        # Segredo criptográfico descartável. Nenhum cliente é criado e nada é transmitido.
        p = "openai-api"
        segredo = secrets.token_urlsafe(48)
        pedido = dict(acao="configurar_conexao", provedor=p, url=config.URLS[p],
                      chave=segredo, modelos=[], limite=1, max_saida=128)
        dados = config.administrar(pedido)
        self.assertNotIn(segredo, json.dumps(dados))
        self.assertNotIn(segredo.encode(), (self.raiz / "WOLF/Conexoes/modelos.sqlite").read_bytes())
        revisao = dados[p]["revisao"]

        recibos = [secrets.token_hex(32) for _ in range(4)]

        def reservar(i):
            try:
                return config.configuracao(p, revisao=revisao, reservar=True, recibo=recibos[i])["reservado"]
            except ValueError:
                return False

        with ThreadPoolExecutor(4) as pool:
            resultados = list(pool.map(reservar, range(4)))
            self.assertEqual(sum(resultados), 1)
            self.assertTrue(reservar(resultados.index(True)))
            self.assertEqual(config.configuracao(p)["usados"], 1)
        atual = config.administrar(dict(pedido, chave="", limite=2))[p]
        self.assertNotEqual(atual["revisao"], revisao)
        self.assertFalse(reservar(0))
        removido = config.administrar(dict(acao="remover_conexao", provedor=p))[p]
        self.assertFalse(removido["configurado"])
        self.assertEqual(removido["usados"], 1)
        with self.assertRaises(ValueError):
            config.configuracao(p)

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_reposicao_local_unica_sem_despacho(self):
        from packages.memory import memoria_livre as memoria
        controle = self.mesa.livre
        c = self.mesa.executar(dict(acao="catalogo"))
        rev = controle.executar(dict(acao="conexoes"))["conexoes"]["ollama"]["revisao"]
        for nome in ("Coordenação", "Revisão", "Custos"):
            dados = dict(id="", nome=nome, icone="shield", cor="teal", modelo="cobertura",
                         instrucoes="Verifique o histórico.", ferramentas=[], permissoes=["enviar", "receber"],
                         provedor="ollama", modelo_real="qwen3:4b-instruct", teto=4)
            c = self.mesa.executar(dict(acao="agente", dados=dados, versao=c["versao"]))
        equipe = {a["id"]: a for a in c["agentes"]}
        ids = list(equipe)
        c = self.mesa.executar(dict(acao="grupo", versao=c["versao"],
                                    dados=dict(id="", nome="Revisão local", membros=ids)))
        perfis = {k: dict(provedor="ollama", modelo="qwen3:4b-instruct", revisao=rev,
                          confirmado=True, teto=3) for k in ids}
        d = dict(acao="coordenar", canal="grupo", id=c["grupos"][0]["id"], texto="Revise o uso.",
                 destino=ids[0], perfis=perfis, teto=6, maximo=6, autorizo=True, versao=c["versao"])
        controle.registro = memoria.Registro.novo(d, ids, equipe, ids[0], 6)
        seq = controle._reservar_lote(d, ids[:1], c["versao"], "plano")[ids[0]]
        with controle.catalogo._abrir(True) as db:
            memoria.iniciar(db, seq)
            material = memoria._material(db, seq)
        controle._fechar(seq, 1, 1, confirmado=True, texto="2|Histórico\n3|Custo", proximo=0, material=material)
        versao = self.mesa.executar(dict(acao="catalogo"))["versao"]
        perdido = controle._reservar_lote(d, ids[1:2], versao, "parecer", seq)[ids[1]]

        def repor(n):
            return dict(acao="repor_local", pendente=n, sem_resposta=True, autorizo=True,
                        versao=self.mesa.executar(dict(acao="catalogo"))["versao"])

        with patch("packages.orchestration.turno._enviar", side_effect=AssertionError):
            with self.assertRaises(ErroMesa):
                controle.executar(repor(perdido))
            with controle.catalogo._abrir(True) as db:
                memoria.iniciar(db, perdido)
            pedido = repor(perdido)
            with self.assertRaises(ErroMesa):
                controle.executar(dict(pedido, sem_resposta=False))
            novo = controle.executar(pedido)["reserva"]
            with self.assertRaises(ErroMesa):
                controle.executar(pedido)
            with controle.catalogo._abrir(True) as db:
                memoria.iniciar(db, novo)
            with self.assertRaisesRegex(ErroMesa, "Limite"):
                controle.executar(repor(novo))
            with controle.catalogo._abrir(False) as db:
                estados = db.execute("SELECT estado FROM turnos_livres ORDER BY seq").fetchall()
                self.assertEqual(estados, [("confirmada",), ("conciliada",), ("pendente",)])

    def test_destinos_por_etapa(self):
        for destinos in ([], [{"numero": 2}, {"numero": 4}]):
            prompt = json.dumps(dict(destinos=destinos))
            for provedor in config.HTTP:
                _, corpo = modelos_http._pedido(provedor, "modelo", prompt, 128)
                if provedor == "ollama":
                    formato = corpo["format"]
                elif provedor == "anthropic-api":
                    formato = corpo["output_config"]["format"]["schema"]
                elif provedor == "gemini-api":
                    formato = corpo["generationConfig"]["responseJsonSchema"]
                else:
                    formato = corpo["response_format"]["json_schema"]["schema"]
                self.assertEqual(formato["properties"]["proximo"]["enum"], [0,2,4] if destinos else [0])

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_vinculo_sem_identificador_em_claro(self):
        email = secrets.token_hex(8) + "@example.invalid"
        ref = config.referencia("codex", email)
        config.conferir_conta("codex", ref, email)
        with self.assertRaises(ValueError):
            config.conferir_conta("claude-code", ref, email)
        with self.assertRaises(ValueError):
            config.conferir_conta("codex", ref, "outra-" + email)
        self.assertNotIn(email.encode(), (self.raiz / "WOLF/Conexoes/modelos.sqlite").read_bytes())

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_franquias_sem_expor_identidade_ou_inferir_saldo(self):
        from packages.providers import antigravity
        email = secrets.token_hex(8) + "@example.invalid"
        def preparar_agi(local, *, conferir, medir):
            conferir(email)
            medir.extend([81, 34])
            return None, None, ["gemini"]
        with patch("packages.providers.assinaturas.modelos_chatgpt", return_value=(email, ["codex"], [67])), \
             patch("packages.providers.claude._conta", return_value=email), patch("packages.providers.claude._cliente"), \
             patch.object(antigravity, "_preparar", side_effect=preparar_agi):
            r = self.mesa.livre.executar(dict(acao="consultar_provedores",
                provedores=["codex", "claude-code", "antigravity"]))
        self.assertEqual(r["franquias"], {"codex":[67], "claude-code":None, "antigravity":[81,34]})
        self.assertEqual(len(set(r["contas"].values())), 3)
        self.assertNotIn(email, json.dumps(r))
        self.assertEqual(antigravity._cota(dict(status="SUCCESS", response=(
            "Gemini Models\tWeekly Limit Remaining\t34%\t-\n"
            "Gemini Models\tFive Hour Limit Remaining\t81%\t-"))), [81, 34])

    def _api(self, **campos):
        p = "openai-api"
        pedido = dict(acao="configurar_conexao", provedor=p, url=config.URLS[p],
                      chave=secrets.token_urlsafe(32), modelos=["gpt-4.1"], limite=9, max_saida=128)
        return config.administrar(pedido | campos)[p]

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_limites_utc_api_na_virada_e_concorrencia(self):
        segunda = 1704067200
        with patch("packages.providers.config_modelos.time.time", return_value=segunda) as hora:
            c = self._api(periodos=dict(dia=1, semana=2, mes=3))
            def reservar(chave):
                try:
                    config.configuracao("openai-api", revisao=c["revisao"], reservar=True, recibo=chave)
                    return True
                except ValueError:
                    return False
            chaves = [secrets.token_hex(32) for _ in range(4)]
            with ThreadPoolExecutor(4) as pool:
                resultados = list(pool.map(reservar, chaves))
            self.assertEqual(sum(resultados), 1)
            self.assertTrue(reservar(chaves[resultados.index(True)]))
            hora.return_value = segunda + 86400
            self.assertTrue(reservar(secrets.token_hex(32)))
            hora.return_value += 86400
            self.assertFalse(reservar(secrets.token_hex(32)))
            hora.return_value = segunda + 7 * 86400
            self.assertTrue(reservar(secrets.token_hex(32)))
            hora.return_value += 86400
            self.assertFalse(reservar(secrets.token_hex(32)))
            hora.return_value = segunda + 31 * 86400
            self.assertTrue(reservar(secrets.token_hex(32)))
            hora.return_value = segunda + 15 * 86400
            self.assertFalse(reservar(secrets.token_hex(32)))
            self.assertEqual(config.configuracao("openai-api")["usados"], 4)
            c = self._api(periodos={"dia":0})
            self.assertFalse(reservar(secrets.token_hex(32)))
            for periodos in ({"ano":3}, {"dia":True}, {"mes":-1}, {"semana":10001}):
                with self.assertRaises(ValueError):
                    self._api(periodos=periodos)

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_migracao_de_reservas_sem_datas_e_revogacao(self):
        with config._banco() as db:
            db.execute("DROP TABLE datas_api")
            db.execute("DROP TABLE reservas")
            db.execute("CREATE TABLE reservas(recibo TEXT PRIMARY KEY, provedor TEXT NOT NULL, revisao TEXT NOT NULL) STRICT")
            db.execute("INSERT INTO reservas VALUES(?,?,?)", (secrets.token_hex(32), "openai-api", "anterior"))
            db.execute("INSERT INTO conexoes VALUES('openai-api',NULL,1)")
        c = self._api(periodos={"dia":1, "mes":2})
        self.assertEqual((c["restantes"], c["uso_periodos"]), (0, {"dia":1, "mes":1}))
        config.administrar(dict(acao="remover_conexao", provedor="openai-api"))
        c = self._api(periodos={"dia":1})
        self.assertEqual((c["restantes"], c["usados"]), (0, 1))

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_nova_chave_exige_confirmar_o_vinculo_antes_da_reserva(self):
        anterior = self._api()
        dados = dict(id="", nome="Análise", icone="shield", cor="teal", modelo="cobertura",
                     instrucoes="Confira o histórico.", ferramentas=[], permissoes=["enviar", "receber"],
                     provedor="openai-api", modelo_real="gpt-4.1", teto=4, conexao_api=anterior["revisao"])
        c = self.mesa.executar(dict(acao="agente", dados=dados, versao=0))
        chave = c["agentes"][0]["id"]
        atual = self._api()
        perfil = dict(provedor="openai-api", modelo="gpt-4.1", teto=1, confirmado=True,
                      revisao=atual["revisao"], pago=True)
        d = dict(acao="livre", canal="direto", id=chave, destino=chave, texto="Como usar o WOLF?",
                 perfis={chave: perfil}, autorizo=True, teto=1, maximo=1, versao=c["versao"])
        with patch("packages.orchestration.turno._enviar", side_effect=AssertionError), self.assertRaisesRegex(ErroMesa, "API"):
            self.mesa.livre.executar(d)
        self.assertEqual(config.configuracao("openai-api")["usados"], 0)
        self.assertEqual(self.mesa.executar(dict(acao="catalogo"))["uso"]["tentativas"], 0)

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_api_compartilhada_cobre_rodada_antes_de_consultar(self):
        cfg = self._api(periodos={"dia":5})
        rev = cfg["revisao"]
        v = 0
        for nome in ("Coordenação", "Revisão", "Custos"):
            dados = dict(id="", nome=nome, icone="shield", cor="teal", modelo="cobertura",
                         instrucoes="Verifique o histórico.", ferramentas=[], permissoes=["enviar","receber"],
                         provedor="openai-api", modelo_real="gpt-4.1", teto=4, conexao_api=rev)
            c = self.mesa.executar(dict(acao="agente", dados=dados, versao=v))
            v = c["versao"]
        ids = [a["id"] for a in c["agentes"]]
        c = self.mesa.executar(dict(acao="grupo", versao=v, dados=dict(id="", nome="Revisão", membros=ids)))
        perfis = {k: dict(provedor="openai-api", modelo="gpt-4.1", revisao=rev,
                          confirmado=True, teto=3, pago=True) for k in ids}
        d = dict(acao="coordenar", canal="grupo", id=c["grupos"][0]["id"], texto="Analise os custos.",
                 destino=ids[0], perfis=perfis, teto=6, maximo=6, autorizo=True, versao=c["versao"])
        with patch("packages.orchestration.turno._enviar", side_effect=AssertionError), self.assertRaisesRegex(ErroMesa, "6 chamada"):
            self.mesa.livre.executar(d)
        self.assertEqual(config.configuracao("openai-api")["usados"], 0)
        self.assertEqual(self.mesa.executar(dict(acao="catalogo"))["uso"]["tentativas"], 0)

    def test_sem_consentimento_de_cobranca(self):
        agente = secrets.token_hex(16)
        perfil = dict(provedor="openai-api", modelo="gpt-4.1", teto=1, confirmado=True,
                      revisao=secrets.token_hex(16))
        pedido = dict(acao="livre", canal="direto", id=agente, destino=agente, texto="Como usar o WOLF?",
                      perfis={agente: perfil}, autorizo=True, teto=1, maximo=1, versao=1)
        with self.assertRaisesRegex(ErroMesa, "cobrança"):
            livre._validar(pedido)
        perfil.update(pago=True)
        livre._validar(pedido)
        perfil.update(provedor="codex")
        with self.assertRaises(ErroMesa):
            livre._validar(pedido)
