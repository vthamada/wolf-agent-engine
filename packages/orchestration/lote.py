"""Processamento local de uma seleção explícita. Nenhuma fila em segundo plano."""

import re
import time


def _linha(s):
    # Não devolver dados de catálogo, caminhos, valores, trilhas ou pareceres.
    campos = ("codigo", "pedido", "estado", "prioridade", "total", "leituras",
              "proximo", "prazo", "relogio", "restricao")
    espera = (s["estado"] == "espera" and s["proximo"] is not None
              and s["relogio"] < s["proximo"] < s["prazo"]
              and s["restricao"] != "concorrencia" and "pausar" in s["acoes"])
    if s.get("leitura_recuperavel"):
        return dict({k: s[k] for k in campos}, confirmados=len(s["resultados"]),
                    elegivel=False, leitura_recuperavel=True)
    return dict({k: s[k] for k in campos}, confirmados=len(s["resultados"]),
                elegivel="avancar" in s["acoes"] or espera)


def planejar(fila, selecao=None):
    with fila._conexao("operar") as db:
        agora = fila.atualizar_instante(db)
        consulta = "SELECT codigo FROM fila"
        if selecao:
            consulta += " WHERE codigo IN (" + ",".join("?" for _ in selecao) + ")"
        consulta += " ORDER BY prioridade, criada, codigo"
        codigos = db.execute(consulta, tuple(selecao or ())).fetchall()
        return [_linha(fila._ver(db, codigo, agora)) for codigo, in codigos]


def _validar(pedidos, espera):
    if (type(pedidos) is not dict or not 1 <= len(pedidos) <= 100 or type(espera) is not int
            or not 0 <= espera <= 300 or any(
                type(c) is not str or not re.fullmatch("[a-z0-9][a-z0-9-]{0,31}", c)
                or type(p) is not str or not re.fullmatch("[0-9a-f]{64}", p) for c, p in pedidos.items())):
        raise ValueError("Confira os pedidos da seleção e o limite de espera.")
    return pedidos.copy()


def executar(fila, pedidos, *, espera, parar, informar):
    vigentes = _validar(pedidos, espera)
    linhas = planejar(fila, vigentes)
    if len(linhas) != len(vigentes) or any(not m["elegivel"] or m["pedido"] != vigentes[m["codigo"]]
                                          for m in linhas):
        raise PermissionError("Seleção indisponível. Atualize os pedidos das missões autorizadas.")
    passos = dict.fromkeys(vigentes, 0)
    dormido = 0.0
    parou = False

    def interromper():
        nonlocal parou
        if not parou and parar is not None:
            parou = bool(parar())
        return parou

    def avisar(fase, m):
        if informar is not None:
            informar(dict(fase=fase, codigo=m["codigo"], total=m["total"],
                          confirmados=m["confirmados"],
                          proximo=m["proximo"], relogio=m["relogio"]))

    def fechar(motivo):
        # A permissão pode ter mudado durante a espera ou a execução da última missão.
        atuais = planejar(fila, vigentes)
        if len(atuais) != len(vigentes) or any(m["pedido"] != vigentes[m["codigo"]] for m in atuais):
            motivo = "alterada"
        return dict(motivo=motivo, passos=sum(passos.values()), espera_ms=round(dormido * 1000),
                    missoes=[dict(m, passos=passos[m["codigo"]]) for m in atuais])

    while True:
        pendentes = {}
        esperas = []
        for m in linhas:
            codigo = m["codigo"]
            if vigentes[codigo] != m["pedido"]:
                return fechar("alterada")
            if interromper():
                return fechar("interrompida")
            if not m["elegivel"]:
                return fechar("bloqueada")
            if m["proximo"] is not None and m["relogio"] < m["proximo"]:
                esperas.append(m)
                pendentes[codigo] = m["pedido"]
                continue
            avisar("passo", m)
            if interromper():
                return fechar("interrompida")

            def observar(fase, item, numero, resultado, prazo):
                if fase == "after_commit":
                    if resultado in ("known", "missing"):
                        m["confirmados"] += 1
                        avisar("progresso", m)
                    if interromper():
                        return "pause"

            try:
                s = fila.agir(codigo, "avancar", m["pedido"], corte=observar, em_lote=True)
            except PermissionError:
                # Um pedido concorrente nunca é substituído pelo novo para continuar.
                atual, = planejar(fila, [codigo])
                if atual["pedido"] != m["pedido"]:
                    return fechar("alterada")
                if not atual["elegivel"]:
                    return fechar("bloqueada")
                raise
            passos[codigo] += 1
            vigentes[codigo] = s["pedido"]
            if interromper():
                return fechar("interrompida")
            if s["estado"] != "aprovacao":
                if not _linha(s)["elegivel"]:
                    return fechar("bloqueada")
                pendentes[codigo] = s["pedido"]

        if not pendentes:
            return fechar("concluida")
        # Havendo uma etapa pronta em outra missão, aproveitar primeiro esse trabalho.
        # Não dormir sob a trava da fila nem transferir tempo entre projetos.
        if len(esperas) == len(linhas):
            if dormido >= espera:
                return fechar("limite")
            alvo = min(esperas, key=lambda m: m["proximo"])
            avisar("espera", alvo)
            if interromper():
                return fechar("interrompida")
            intervalo = min(1, espera - dormido)
            inicio = time.monotonic()
            time.sleep(intervalo)
            dormido += max(intervalo, time.monotonic() - inicio)
        linhas = planejar(fila, pendentes)
        if len(linhas) != len(pendentes) or any(m["pedido"] != pendentes[m["codigo"]] for m in linhas):
            return fechar("alterada")
