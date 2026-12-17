"""Projeção do histórico de coleta sem exigir Tk ou acesso à fonte."""

import unittest

from apps.desktop.painel_coleta import _aviso, _detalhe, _hora, _linha, _opcao, _pagina, _pergunta, _resumo


def tentativa(**campos):
    t = dict(item="i05", numero=1, inicio=100, reserva=True, leitura="known", resultado="known",
             cota="ok", proximo=None, situacao="confirmada")
    return dict(t, **campos)


class PainelColetaTest(unittest.TestCase):
    def test_csv_exige_comprovante_de_arquivo_e_conserva_a_referencia_interna(self):
        for leitura in ("known", "missing"):
            t = tentativa(item="i00003", leitura=leitura, situacao="incerta", cota=None, resultado=None)
            r = dict(item=t["item"], numero=1, leitura=leitura, proximo=None, comprovante="b"*64,
                     origem="arquivo", caminho="fonte-local.csv", sku="codigo-externo", valor=123456)
            s = dict(pedido="a"*64, recuperavel=r, relogio=100, tentativas=[t], pendentes=0, proximo=None)
            self.assertIs(_opcao(s, t, True), r)
            self.assertIsNone(_opcao(s, t, False))
            self.assertIsNone(_opcao(s, dict(t, cota="ok"), True))
            self.assertIsNone(_opcao(s, dict(t, situacao="pendente"), True))
            self.assertIsNone(_opcao(dict(s, recuperavel=dict(r, item=r["sku"])), dict(t, item=r["sku"]), True))
            self.assertIn("CSV", _aviso(s))
            texto = _pergunta("teste", r, 3)
            self.assertIn("CSV", texto)
            self.assertIn("i00003", texto)
            for privado in (r["caminho"], r["sku"], str(r["valor"]), r["comprovante"], s["pedido"]):
                self.assertNotIn(privado, texto + _aviso(s))
        limitado = dict(r, leitura="rate_limited", proximo=103)
        self.assertIsNone(_opcao(dict(s, recuperavel=limitado), dict(t, leitura="rate_limited"), True))

    def test_comprovante_antes_da_cota_dispensa_reconciliacao(self):
        for leitura, prazo in (("known", None), ("missing", None), ("rate_limited", 103)):
            t = tentativa(leitura=leitura, situacao="pendente", cota="pendente", resultado=None)
            r = dict(item=t["item"], numero=1, leitura=leitura, proximo=prazo, comprovante="b"*64,
                     origem="antes_cota")
            s = dict(pedido="a"*64, recuperavel=r, relogio=100, tentativas=[t], pendentes=1)
            self.assertIs(_opcao(s, t, True), r)
            self.assertIsNone(_opcao(s, t, False))
            for linha in (dict(t, reserva=False), dict(t, cota="ok"), dict(t, cota=None),
                          dict(t, leitura=None), dict(t, situacao="incerta"), dict(t, resultado="known")):
                self.assertIsNone(_opcao(s, linha, True))
            self.assertNotIn("Reconciliar cota", _aviso(s))
            self.assertIn("Recuperar leitura", _aviso(s))
            self.assertIn("conclui a cota pendente", _pergunta("teste", r, 3))
            if prazo:
                self.assertIn(_hora(prazo), _pergunta("teste", r, 3))
            antigo = dict(r)
            del antigo["origem"]
            for invalido in (None, antigo, dict(r, origem=None), dict(r, origem="outra"),
                             dict(r, origem="arquivo"), dict(r, comprovante=None)):
                sem_recibo = dict(s, recuperavel=invalido)
                self.assertIsNone(_opcao(sem_recibo, t, True))
                self.assertIn("Reconciliar cota", _aviso(sem_recibo))

    def test_csv_posiciona_a_tentativa_recuperavel_na_pagina_filtrada(self):
        linhas = [tentativa(item=f"i{n:05}") for n in range(1, 202)]
        alvo = ("i00201", 1)
        self.assertEqual(_pagina(linhas, "Todas", "", 1, alvo), ([linhas[-1]], 201, 3, 3))
        self.assertEqual(_pagina(linhas, "Todas", "i00201", 1, alvo), ([linhas[-1]], 1, 1, 1))
        self.assertEqual(_pagina(linhas, "Todas", "i00001", 1, alvo), ([linhas[0]], 1, 1, 1))
        self.assertEqual(_pagina(linhas, "HTTP 429", "", 1, alvo), ([], 0, 1, 1))

    def test_somente_a_tentativa_indicada_pela_fila_e_com_permissao(self):
        t = tentativa(resultado=None, situacao="incerta")
        r = dict(item="i05", numero=1, leitura="known", proximo=None, comprovante="b"*64)
        s = dict(pedido="a"*64, recuperavel=r)
        self.assertIs(_opcao(s, t, True), r)
        self.assertIsNone(_opcao(s, t, False))
        self.assertIsNone(_opcao(s, None, True))
        for dados in ({}, dict(s, recuperavel=None), dict(s, pedido=""),
                      dict(s, recuperavel=dict(r, comprovante="z"*64))):
            self.assertIsNone(_opcao(dados, t, True))
        for linha in (tentativa(), dict(t, numero=2), dict(t, item="i04"), dict(t, leitura="missing"),
                      dict(t, situacao="pendente"), dict(t, cota="pendente"), dict(t, cota="429"),
                      dict(t, reserva=False), dict(t, resultado="known")):
            self.assertIsNone(_opcao(s, linha, True))

    def test_decisao_identifica_item_sem_exibir_valor_ou_resumos(self):
        for leitura, rotulo in (("known", "Conhecido"), ("missing", "Ausente")):
            t = tentativa(resultado=None, leitura=leitura, situacao="incerta")
            r = dict(item="i05", numero=1, leitura=leitura, proximo=None, comprovante="b"*64,
                     valor="valor-privado", pedido="a"*64)
            s = dict(recuperavel=r, pedido=r["pedido"])
            self.assertIs(_opcao(s, t, True), r)
            texto = _pergunta("missao-1", r, 3)
            for trecho in ("i05", "missao-1", "1/3", rotulo, "não consome", "não aprova"):
                self.assertIn(trecho, texto)
            for trecho in ("HTTP 429", r["valor"], r["pedido"], r["comprovante"]):
                self.assertNotIn(trecho, texto)

    def test_429_usa_o_prazo_do_comprovante_e_indica_a_ultima_tentativa(self):
        t = tentativa(leitura="rate_limited", cota="429", situacao="incerta", resultado=None)
        r = dict(item="i05", numero=1, leitura="rate_limited", proximo=103, comprovante="b"*64)
        s = dict(recuperavel=r, pedido="a"*64)
        self.assertIs(_opcao(s, t, True), r)
        self.assertIsNone(_opcao(s, dict(t, cota="ok"), True))
        self.assertIsNone(_opcao(dict(s, recuperavel=dict(r, proximo=None)), t, True))
        texto = _pergunta("teste", r, 3)
        self.assertIn(_hora(103), texto)
        self.assertIn("HTTP 429", texto)
        self.assertNotIn("falha", texto)
        self.assertIn("falha", _pergunta("teste", dict(r, numero=3), 3))

    def test_reserva_cota_antes_de_registrar_tentativa(self):
        t = tentativa(reserva=False, leitura=None, resultado=None, cota="pendente", situacao="pendente")
        self.assertEqual(_linha(t, 3)[3:], ("Só cota", "Sem registro", "—", "Pendente", "—", "Pendente"))
        self.assertIn("falta o registro", _detalhe(t))
        self.assertIn("Reconciliar cota", _aviso(dict(relogio=100, pendentes=1, proximo=110)))

    def test_desfecho_ausente_incerto_e_falha_final_sao_distintos(self):
        t = tentativa(leitura="missing", resultado="missing")
        observado = dict(t, resultado=None, situacao="incerta")
        reservado = dict(observado, leitura=None, cota="incerta")
        esgotado = dict(reservado, numero=3, resultado="failed", situacao="esgotada")
        self.assertEqual(_linha(t, 3)[4:6], ("Ausente", "Ausente"))
        self.assertEqual(_linha(observado, 3)[4:6], ("Ausente", "—"))
        self.assertEqual(_linha(reservado, 3)[4:6], ("Sem registro", "—"))
        self.assertEqual(_linha(esgotado, 3)[4:6], ("Sem registro", "Falha"))
        self.assertIn("ausência", _detalhe(t))
        self.assertIn("sem resultado confirmado", _detalhe(observado))
        self.assertIn("incerto", _detalhe(reservado))
        self.assertIn("esgotado", _detalhe(esgotado))

    def test_hora_e_espera_pertencem_ao_retrato_da_consulta(self):
        s = dict(pendentes=0, relogio=100, proximo=103, tentativas=[tentativa()])
        self.assertIn("Faltavam 3 s", _aviso(s))
        self.assertNotIn("Faltavam", _aviso(dict(s, relogio=103)))
        self.assertIn("Nenhuma", _aviso(dict(s, tentativas=[], proximo=None)))
        t = tentativa(leitura="rate_limited", resultado=None, cota="429", proximo=103, situacao="limitada")
        linha = _linha(t, 3)
        self.assertEqual(linha[4:7], ("HTTP 429", "—", "HTTP 429"))
        self.assertNotEqual(linha[7], "—")
        self.assertIn("HTTP 429", _detalhe(t))

    def test_filtros_com_referencia_exata(self):
        a = tentativa(leitura="rate_limited", resultado=None, cota="429", proximo=103, situacao="limitada")
        b = tentativa(numero=2, inicio=103, situacao="incerta", resultado=None)
        c = tentativa(numero=3, inicio=106, situacao="esgotada", resultado="failed", leitura=None, cota="incerta")
        d = tentativa(item="i06", leitura=None, resultado=None, cota="pendente", situacao="pendente")
        linhas = [a, b, c, d]
        for filtro, esperado in (("HTTP 429", [a]), ("Incertezas", [b]), ("Falha final", [c]),
                                 ("Cota pendente", [d]), ("Sem leitura registrada", [c, d]),
                                 ("Novas tentativas", [b, c]), ("Dado ausente", [])):
            self.assertEqual(_pagina(linhas, filtro, "", 1)[0], esperado)
        self.assertEqual(_pagina(linhas, "Sem leitura registrada", " I05  ", 1)[0], [c])
        self.assertEqual(_pagina(linhas, "Todas", "i0", 1), ([], 0, 1, 1))

    def test_paginacao_nao_omite_referencias_nem_altera_a_entrada(self):
        linhas = [tentativa(item=f"i{n:05}") for n in range(1, 10001)]
        folhas = [_pagina(linhas, "Todas", "", n) for n in range(1, 101)]
        self.assertEqual([t for folha in folhas for t in folha[0]], linhas)
        self.assertEqual(folhas[-1][1:], (10000, 100, 100))
        self.assertEqual(_pagina(linhas, "Todas", "", 101), folhas[-1])
        self.assertEqual(_pagina(linhas, "Todas", "i10000", 100), ([linhas[-1]], 1, 1, 1))

    def test_projecao_exclui_identificadores_externos_valores_e_pedido(self):
        t = tentativa(valor="dado-externo", origem="dado-externo", pedido="dado-externo")
        dados = dict(total=10, confirmados=4, reservas=5, leituras=4, pendentes=1, incertas=0,
                     limite=3, pedido="dado-externo", tentativas=[t])
        self.assertNotIn("dado-externo", str((_linha(t, 3), _detalhe(t), _resumo(dados))))
        self.assertIn("4 de 10", _resumo(dados))
        self.assertIn("5 reservas", _resumo(dados))
        self.assertIn("4 leituras observadas", _resumo(dados))
        with self.assertRaises(ValueError):
            _linha(dict(t, item="dado-externo"), 3)
