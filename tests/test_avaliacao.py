"""Reavalia uma aprovação sintética sem enviar rótulos humanos aos classificadores."""

from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ensaios import avaliar_triagem as prova
from extensions.local import triagem
from packages.orchestration.avaliacao import avaliar


def fechar(s):
    achados = s["achados"]
    altas = sum(r["prioridade_humana"] == "alta" for r in achados)
    erros = sum("prioridade" in r and r["prioridade_humana"] != r["prioridade"] for r in achados)
    s["conferencia"] = dict(total=len(achados), conferidos=len(achados), pendentes=0,
                            altas=altas, normais=len(achados) - altas, divergencias=erros)


def caso(historico=False):
    itens, linhas = {}, dict(integridade=[], variacao=[])
    s = dict(estado="concluida", rodada=2, perfis=dict(integridade={}, variacao={}), achados=[])
    if historico:
        s.update(base="base-teste", consultas=[])

    def adicionar(qa, a, qb, b, etapa, motivo, prioridade, *, base=None):
        ref = f"r{len(itens) + 1:05d}"
        codigo = "produto-" + ref
        itens[ref] = dict(item=codigo, qualidade_antes=qa, qualidade_depois=qb, antes=a, depois=b)
        linhas["integridade"].append([ref, qa, None, qb, None])
        if qa == qb == "known":
            linhas["variacao"].append([ref, qa, a, qb, b])
        if historico and qa in ("missing", "failed") and qb == "known":
            s["consultas"].append(dict(item=codigo, origem=qa, depois=b, valor_base=base, motivo=motivo,
                                       estado="sem_base" if base is None else "respondida",
                                       qualidade_base="missing" if base is None else "known"))
        if etapa:
            r = dict(**itens[ref], etapa=etapa, motivo=motivo, prioridade_humana=prioridade)
            if base is not None:
                r.update(base=s["base"], valor_base=base)
            s["achados"].append(r)

    # A ordem dos achados discrimina o caso de empate e o de dois falsos resultados.
    adicionar("missing", None, "missing", None, "integridade", "ausente", "alta")
    adicionar("known", 11, "failed", None, "integridade", "falhou", "normal")
    adicionar("known", 2, "known", 0, "variacao", "ficou_zero", "alta")
    if historico:
        adicionar("missing", None, "known", 3, "variacao", "queda", "alta", base=10)
        adicionar("failed", None, "known", 5, None, "sem_alerta", None, base=5)
        adicionar("failed", None, "known", 4, None, None, None)
    adicionar("known", 10, "known", 9, "supervisor", "diminuiu", "alta")
    fechar(s)
    return s, linhas, itens


def escolher(resultado, a, b):
    return next(c for c in resultado["combinacoes"] if c["integridade"] == a and c["variacao"] == b)


class AvaliacaoTest(unittest.TestCase):
    def test_controle_sem_classe_sem_metodo_e_sugestao_mista(self):
        s, linhas, itens = caso()
        s["perfis"]["integridade"]["triagem"] = "bayes:padrao"
        s["achados"][0]["prioridade"] = "normal"
        s["achados"][1]["prioridade"] = "alta"
        fechar(s)
        r = avaliar(s, linhas, itens, limite=1)
        self.assertEqual((r["total"], r["altas_humanas"], r["manuais"], r["altas_manuais"]), (4, 3, 1, 1))
        self.assertEqual(r["original"], escolher(r, None, None))
        self.assertEqual((r["original"]["altas_no_topo"], r["original"]["altas_sem_classe"]), (1, 3))
        self.assertEqual(r["registrada"], dict(integridade="bayes:padrao", variacao=None, altas_no_topo=0,
                                               acertos_altas=0, falsos_positivos=1, falsos_negativos=1,
                                               classificados=2, sem_classe=2, altas_sem_classe=2, falhas=[]))

    def test_historico_com_sem_alerta_sem_base_e_manuais(self):
        dados = caso(True)
        with patch.object(triagem, "classificar", wraps=triagem.classificar) as modelo:
            r = avaliar(*dados, limite=2)
        self.assertEqual(len(r["combinacoes"]), 36)
        self.assertEqual(r["registrada"], r["original"])
        self.assertEqual(modelo.call_count, 10)
        for chamada in modelo.call_args_list:
            if chamada.args[1] == "variacao":
                self.assertEqual(chamada.kwargs["consulta"], [["r00004", "known", 10, "known", 3],
                                                             ["r00005", "known", 5, "known", 5]])
                self.assertEqual(chamada.kwargs["respostas"], [dict(ref="r00004", motivo="queda"),
                                                               dict(ref="r00005", motivo="sem_alerta")])
            else:
                self.assertEqual(chamada.kwargs["consulta"], [])
                self.assertTrue(all(r[2] is r[4] is None for r in chamada.args[2]))
        regra = escolher(r, "regra:impacto", "regra:impacto")
        self.assertEqual(regra, dict(integridade="regra:impacto", variacao="regra:impacto", altas_no_topo=1,
                                    acertos_altas=2, falsos_positivos=1, falsos_negativos=1,
                                    classificados=4, sem_classe=1, altas_sem_classe=1, falhas=[]))

    def test_avaliacao_retroativa_nao_altera_estado_nem_usa_decisoes_humanas_como_atributos(self):
        a = caso(True)
        copia = deepcopy(a)
        b = deepcopy(a)
        for achado in b[0]["achados"]:
            achado["prioridade_humana"] = "normal"
        fechar(b[0])
        with patch("extensions.local.analistas.analisar", side_effect=AssertionError()) as especialista, \
                patch.object(triagem, "classificar", wraps=triagem.classificar) as modelo:
            r = avaliar(*a)
            t = avaliar(*b)
            especialista.assert_not_called()
            self.assertEqual(modelo.call_args_list[:10], modelo.call_args_list[10:])
            self.assertNotIn("produto-", repr(modelo.call_args_list))
            self.assertNotIn("prioridade", repr(modelo.call_args_list))
        self.assertEqual(a, copia)
        self.assertEqual(t["altas_humanas"], 0)
        self.assertEqual(r["topo"], 5)
        for trecho in ("produto-", "base-teste", "r00004", "motivo", "prioridade_humana"):
            self.assertNotIn(trecho, json.dumps(r))

    def test_falha_em_um_metodo_descarta_toda_etapa_e_preserva_o_controle(self):
        dados = caso()
        s = dados[0]
        s["perfis"]["integridade"]["triagem"] = "regra:impacto"
        s["tentativas"] = [dict(etapa="integridade", estado_triagem="tempo")]
        classificar = triagem.classificar

        def falhar(metodo, etapa, linhas, achados, **kwargs):
            if metodo == "vizinhos:k5" and etapa == "variacao":
                linhas.clear()
                achados.clear()
                raise RuntimeError("marcador-privado")
            if metodo == "bayes:cauteloso" and etapa == "integridade":
                return []
            return classificar(metodo, etapa, linhas, achados, **kwargs)

        antes = deepcopy(dados)
        with patch.object(triagem, "classificar", side_effect=falhar):
            r = avaliar(*dados)
        self.assertEqual(antes, dados)
        self.assertEqual(r["registrada"]["falhas"], ["integridade"])
        self.assertEqual([bool(c["falhas"]) for c in r["combinacoes"]], [False] * 25 + [True] * 11)
        ruim = escolher(r, "bayes:cauteloso", "vizinhos:k5")
        self.assertEqual(ruim["falhas"], ["integridade", "variacao"])
        self.assertEqual((ruim["classificados"], ruim["sem_classe"]), (0, 4))
        parcial = escolher(r, "regra:impacto", "vizinhos:k5")
        self.assertEqual((parcial["classificados"], parcial["sem_classe"]), (2, 2))
        self.assertNotIn("marcador-privado", repr(r))

    def test_sem_achados_preserva_empates_na_ordem_do_catalogo(self):
        s, linhas, itens = caso()
        s["achados"] = []
        fechar(s)
        r = avaliar(s, linhas, itens)
        self.assertEqual((r["total"], r["topo"], r["altas_humanas"]), (0, 0, 0))
        self.assertEqual([(c["integridade"], c["variacao"]) for c in r["combinacoes"]],
                         list(product((None, *triagem.METODOS), repeat=2)))
        self.assertTrue(all(not c["falhas"] and c["altas_no_topo"] == 0 for c in r["combinacoes"]))

    def test_prazo_compartilhado_nao_transforma_falhas_em_prioridade_normal(self):
        with patch("packages.orchestration.avaliacao.monotonic_ns", return_value=0), \
                patch("packages.orchestration.prioridades.monotonic_ns", return_value=60_000_000_000), \
                patch.object(triagem, "classificar") as modelo:
            resultado = avaliar(*caso())
            modelo.assert_not_called()
        self.assertEqual(resultado["combinacoes"][0], resultado["original"])
        for c in resultado["combinacoes"][1:]:
            self.assertTrue(c["falhas"])
            self.assertEqual((c["classificados"], c["falsos_negativos"], c["altas_sem_classe"]), (0, 0, 3))

    def test_recusa_estado_limites_e_conferencia_nao_aprovada(self):
        s, linhas, itens = caso()
        with patch.object(triagem, "classificar") as modelo:
            for limite in (0, 10001, -1, "10", None, True, 2.5):
                with self.assertRaises(ValueError):
                    avaliar(s, linhas, itens, limite=limite)
            for estado in ("revisao", "cancelada", "pronta"):
                with self.assertRaises(PermissionError):
                    avaliar(dict(s, estado=estado), linhas, itens)
            for conf in (None, {}, dict(s["conferencia"], pendentes=1)):
                with self.assertRaises(PermissionError):
                    avaliar(dict(s, conferencia=conf), linhas, itens)
            modelo.assert_not_called()

    def test_recusa_evidencia_de_outro_recorte_e_rotulos_malformados(self):
        with patch.object(triagem, "classificar") as modelo:
            for alterar in (lambda s, l, i: s["achados"][0].update(item="alheio"),
                            lambda s, l, i: s["achados"][0].update(prioridade_humana="secreta"),
                            lambda s, l, i: s["achados"].append(s["achados"][0]),
                            lambda s, l, i: s["achados"][3].update(motivo="alta"),
                            lambda s, l, i: s["achados"][3].update(valor_base=0),
                            lambda s, l, i: s["achados"][3].update(depois=0),
                            lambda s, l, i: s["conferencia"].update(altas=0),
                            lambda s, l, i: l["integridade"].pop(),
                            lambda s, l, i: l["variacao"][0].__setitem__(2, 11),
                            lambda s, l, i: s["consultas"].pop(),
                            lambda s, l, i: s["consultas"][1].update(estado="pendente"),
                            lambda s, l, i: s["consultas"][-1].update(valor_base=0)):
                dados = caso(True)
                alterar(*dados)
                with self.assertRaises(ValueError):
                    avaliar(*dados)
            modelo.assert_not_called()

    def test_144_resultados_conferidos_pelo_avaliador_independente(self):
        for permutacao in prova.ORDEM:
            dados = prova.preparar(*permutacao)
            indices, integridade, a, pares, historico, b = dados
            valores = {r[0]: r[2:] for r in pares + historico}
            itens = {}
            for ref, qa, _, qb, _ in integridade:
                va, _, vb = valores.get(ref, (1, None, 2))
                itens[ref] = dict(item="teste-" + ref, qualidade_antes=qa, qualidade_depois=qb,
                                  antes=va if qa == "known" else None, depois=vb if qb == "known" else None)
            s = dict(estado="concluida", rodada=1, perfis=dict(integridade={}, variacao={}),
                     achados=[], base="anterior", consultas=[])
            for etapa, alertas in (("integridade", a["achados"]), ("variacao", b["achados"]),
                                   ("variacao", b["respostas"])):
                for alerta in alertas:
                    ref, motivo = alerta["ref"], alerta["motivo"]
                    extra = {}
                    if alerta in b["respostas"]:
                        extra = dict(base=s["base"], valor_base=valores[ref][0])
                        s["consultas"].append(dict(item=itens[ref]["item"], motivo=motivo, estado="respondida",
                                                   origem=itens[ref]["qualidade_antes"],
                                                   qualidade_base="known", valor_base=valores[ref][0],
                                                   depois=itens[ref]["depois"]))
                    if motivo != "sem_alerta":
                        classe = "alta" if indices[ref] in prova.gabarito() else "normal"
                        s["achados"].append(dict(**itens[ref], **extra, etapa=etapa, motivo=motivo,
                                                 prioridade_humana=classe))
            fechar(s)
            r = avaliar(s, dict(integridade=integridade, variacao=pares), itens)
            self.assertEqual((r["total"], r["altas_humanas"], r["topo"]), (30, 15, 10))
            self.assertEqual(len(r["combinacoes"]), 36)
            for c in r["combinacoes"]:
                self.assertEqual(c["falhas"], [])
                duplo = c["integridade"], c["variacao"]
                m = prova.pontuar(*prova._classificar(duplo, dados))
                self.assertEqual((c["altas_no_topo"], c["acertos_altas"], c["falsos_positivos"],
                                  c["falsos_negativos"], c["sem_classe"], c["altas_sem_classe"]),
                                 (m["criticos_topo"], m["vp"], m["fp"], m["fn"],
                                  m["sem_classe"], m["criticos_sem_classe"]))

    def test_cinco_rodadas_e_quatro_versoes_reabertas_sem_mudar_a_aprovacao(self):
        from packages.orchestration.fila import Fila

        pasta = Path(self.enterContext(TemporaryDirectory()))
        f = Fila(pasta, "local", "alpha", relogio=lambda: 100)
        par = ("exemplo", "revisao")
        for nome in ("base", *par):
            arquivo = Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv"
            s = f.nova(nome, arquivo=arquivo)
            s = f.agir(nome, "autorizar", s["pedido"])
            s = f.processar(nome, s["pedido"])
            f.agir(nome, "aprovar", s["pedido"])
        perfis = dict(integridade=dict(provedor="local", modelo="cadastro"),
                      variacao=dict(provedor="local", modelo="limiar"))
        s = f.analise(*par, "criar", perfis=perfis)
        for i, metodo in enumerate((None, None, "regra:impacto", "vizinhos:k3", "bayes:padrao")):
            if i:
                equipe = dict(integridade=dict(provedor="local", modelo="cobertura", timeout=15, alternativa=None),
                              variacao=dict(provedor="local", modelo="robusto", timeout=15, alternativa=None))
                if metodo:
                    for perfil in equipe.values():
                        perfil.update(triagem=metodo)
                f.configurar_time("dupla", equipe, 3, i - 1)
                s = f.analise(*par, "reiniciar", pedido=s["pedido"], equipe="dupla", versao=i,
                              base="base" if i > 1 else None)
            s = f.analise(*par, "processar", pedido=s["pedido"])
            s = f.analise(*par, "incluir", pedido=s["pedido"], item=s["outras_mudancas"][0]["item"])
            for classe, lote in (("alta", s["achados"][::2]), ("normal", s["achados"][1::2])):
                s = f.analise(*par, "marcar-" + classe, pedido=s["pedido"], itens=[a["item"] for a in lote])
            s = f.analise(*par, "aprovar", pedido=s["pedido"])
            f = Fila(pasta, "local", "alpha", relogio=lambda: 100)
            for rodada in range(1, i + 2):
                r = f.avaliar_triagem(*par, rodada, limite=2)
                self.assertEqual((r["rodada"], r["manuais"], len(r["combinacoes"])), (rodada, 1, 36))
                self.assertFalse(any(c["falhas"] for c in r["combinacoes"]))
                self.assertIn(r["registrada"], r["combinacoes"])
            self.assertEqual(f.analise(*par), s)
