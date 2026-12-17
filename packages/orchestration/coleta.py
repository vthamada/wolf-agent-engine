"""Evidência de coleta sem valores da fonte, nomes de arquivo ou IDs de catálogo."""

from contextlib import nullcontext
from hashlib import sha256
import json

from wolf_engine import SCOPE, _check_response, chave_cota, exclusive_worker


def _exigir(condicao):
    if not condicao:
        raise ValueError("Evidências de coleta incompatíveis. Confira a cópia do projeto.")


def reservas(m, *, anexo=None):
    # A autoridade compartilhada só participa dos lotes sintéticos de até dez itens.
    if m.cota is None:
        return {}
    chaves = {chave_cota(m.job.scope, item, n): (item, n)
              for item in m.ids for n in range(1, m.job.limit + 1)}
    return {chaves[k]: r for k, r in m.cota.consultar_lote(chaves, anexo=anexo).items()}


def decisao_gravada(db, s, inicio, ate, espera, agora):
    """A decisão e o retry_at da reserva foram gravados no mesmo commit da missão."""
    decisao = s["agora"]
    _exigir(type(ate) is int and type(decisao) is int and inicio <= decisao <= agora
            and s["estado"] == "espera" and s["restricao"] == "incerta"
            and ate == s["proximo"] == decisao + espera)
    ultima = db.execute("SELECT evento FROM trilha ORDER BY seq DESC LIMIT 1").fetchone()
    _exigir(ultima)
    evento = json.loads(ultima[0])
    _exigir(type(evento) is dict and evento.get("acao") == "reconciliar_cota"
            and evento.get("estado") == "espera" and evento.get("autor") == "supervisor"
            and evento.get("revisao") == s["revisao"] and evento.get("time") == decisao)
    return decisao


def _observacoes(trilha, escopo):
    observadas = {}
    for e in trilha:
        if "tool" not in e or e["outcome"] == "denied":
            continue
        chave = (e["item"], e["attempt"])
        _exigir((e["project"], e["task"], e["snapshot"]) == escopo
                and e["tool"] == "read_item" and e["version"] == 1
                and type(e["attempt"]) is int and type(e["time"]) is int
                and e["outcome"] in ("known", "missing", "rate_limited")
                and chave not in observadas)
        observadas[chave] = (e["time"], e["outcome"])
    return observadas


def _linha(item, n, tentativa, cota, observada, resultado, agora):
    # A admissão da cota pode ser o único registro durável ao cair antes do envio.
    _exigir(tentativa or cota)
    inicio, desfecho, ate = tentativa or (cota["inicio"], None, None)
    _exigir(type(inicio) is int and 0 <= inicio <= agora
            and (ate is None or type(ate) is int and ate >= inicio))
    leitura = observada[1] if observada else None
    if observada:
        _exigir(tentativa and observada[0] == inicio)
    estado_cota = None
    if cota:
        estado_cota = cota["desfecho"] or "pendente"
        _exigir(cota["inicio"] == inicio and cota["unidades"] == 1
                and estado_cota in ("ok", "429", "incerta", "pendente"))
        if estado_cota == "ok":
            _exigir(leitura in ("known", "missing"))
        if estado_cota == "429":
            _exigir(leitura == "rate_limited")
        if estado_cota == "incerta":
            _exigir(desfecho == "reserved" and ate == cota["retry_at"] and ate is not None)
    if estado_cota == "pendente":
        _exigir(desfecho in (None, "reserved") and resultado is None)
        situacao = "pendente"
    elif resultado == "failed":
        _exigir(desfecho in ("reserved", "rate_limited"))
        situacao = "esgotada"
    elif desfecho == "reserved":
        _exigir(resultado is None)
        situacao = "incerta"
    elif desfecho == "rate_limited":
        _exigir(resultado is None)
        situacao = "limitada"
    else:
        _exigir(desfecho in ("known", "missing") and desfecho == leitura == resultado)
        situacao = "confirmada"
    if desfecho == "rate_limited":
        _exigir(leitura == desfecho and ate is not None and (not cota or ate == cota["retry_at"]))
    return dict(item=item, numero=n, inicio=inicio, reserva=tentativa is not None, leitura=leitura,
                resultado=resultado, proximo=ate, cota=estado_cota, situacao=situacao)


def inspecionar(m, agora):
    """Cruza registros sob a trava da fila sem reenviar consultas ou decidir pela supervisão."""
    return conferir_estado(m, agora)[1]


def conferir_estado(m, agora, *, banco=None, cota_anexa=False):
    """O estado e os recibos pertencem à mesma leitura do banco da missão."""
    escopo = m.job.scope
    with (m._abrir() if banco is None else nullcontext((banco, None))) as (db, _):
        s = m._ver(db, m._ler(db))
        consultas = _observacoes(s["trilha"], escopo)
        cotas = reservas(m, anexo=banco if cota_anexa else None)
        tentativas = {(item, n): (inicio, fim, ate) for item, n, inicio, fim, ate in db.execute(
            f"SELECT item,number,started_at,outcome,retry_at FROM attempt WHERE {SCOPE}", escopo)}
        resultados = {r["item"]: r["quality"] for r in s["resultados"]}
        _exigir(consultas.keys() <= tentativas.keys() and (not m.cota or tentativas.keys() <= cotas.keys()))
        chaves = tentativas.keys() | cotas.keys()
        linhas = []
        for item in m.ids:
            numeros = [n for n in range(1, m.job.limit + 1) if (item, n) in chaves]
            if not numeros:
                _exigir(item not in resultados)
                continue
            _exigir(numeros[-1] == len(numeros))
            for n in numeros:
                chave = (item, n)
                qualidade = resultados.get(item) if n == numeros[-1] else None
                if qualidade == "failed":
                    _exigir(n == m.job.limit)
                linha = _linha(item, n, tentativas.get(chave), cotas.get(chave),
                               consultas.get(chave), qualidade, agora)
                if n > 1:
                    anterior = linhas[-1]
                    _exigir(anterior["proximo"] is not None and anterior["proximo"] <= linha["inicio"])
                if linha["cota"] == "pendente" and linha["proximo"] is not None:
                    decisao_gravada(db, s, linha["inicio"], linha["proximo"],
                                    max(3, m.job.recovery_seconds), agora)
                linhas.append(linha)
        _exigir(len(linhas) == len(chaves) and len(resultados) == sum(r["resultado"] is not None for r in linhas))
        pendentes = sum(r["situacao"] == "pendente" for r in linhas)
        _exigir(pendentes <= 1)
        resumo = dict(codigo=escopo[1], pedido=s["pedido"], total=len(m.ids), reservas=len(linhas),
                    leituras=len(consultas), confirmados=len(resultados), pendentes=pendentes,
                    incertas=sum(r["situacao"] == "incerta" for r in linhas),
                    limite=m.job.limit, relogio=agora, proximo=s["proximo"], tentativas=linhas)
        if linhas and not m._leitura:
            leitura = _comprovante(m, db, s, agora, linhas, cotas)
            if leitura:
                resumo["recuperavel"] = leitura
        return s, resumo


def _comprovante(m, db, s, agora, linhas, cotas):
    """Exige cota já confirmada ou um recibo emitido após validar a resposta imutável."""
    ultima = linhas[-1]
    if (s["estado"] not in ("pronta", "espera") or agora >= s["prazo"]
            or ultima["situacao"] not in ("incerta", "pendente") or ultima["proximo"] is not None
            or not ultima["reserva"] or ultima["leitura"] is None):
        return None
    item, numero = ultima["item"], ultima["numero"]
    cota = cotas.get((item, numero))
    inicio, leitura = ultima["inicio"], ultima["leitura"]
    if not s["trilha"] or s["trilha"][-1].get("tool") != "read_item":
        return None
    evento = s["trilha"][-1]
    origem = None
    if ultima["cota"] in ("ok", "429"):
        _exigir(cota["fim"] == inicio and type(cota["fim"]) is int and type(cota["inicio"]) is int)
        prazo = cota["retry_at"]
    else:
        if not m._com_recibo:
            return None
        recibo = m._ler(db).get("_recibo_leitura")
        if recibo is None:
            return None
        if m.cota:
            _exigir(ultima["cota"] == "pendente" and cota["fim"] is None and cota["retry_at"] is None)
            origem = "antes_cota"
        else:
            _exigir(m.job.fault is None and m.job.recovery_seconds == 0)
            origem = "arquivo"
        # O prazo vem do contrato sintético. Só o aceitamos se também constar no resumo da resposta.
        prazo = inicio + m.job.fault.retry_seconds if leitura == "rate_limited" and m.job.fault else None
        _exigir(recibo == m.recibo_leitura(evento, prazo))
    _exigir(s["prazo"] == m.plano.prazo and s["agora"] == inicio
            and evento["item"] == item and evento["attempt"] == numero and evento["outcome"] == leitura
            and evento["dono"] == s["dono"] and evento["revisao"] == s["revisao"]
            and type(evento["revisao"]) is int and type(evento["version"]) is int
            and db.execute(f"SELECT digest FROM job WHERE {SCOPE}", m.job.scope).fetchall() == [(m.job.digest(),)])
    # A lacuna precisa estar exatamente após o prefixo concluído. Não inferir resultados sem reserva.
    _exigir([r["item"] for r in s["resultados"]] == list(m.ids[:m.ids.index(item)]))
    valores = dict(m.job.items)
    for r in s["resultados"]:
        if r["quality"] != "failed":
            valor = valores[r["item"]]
            _exigir(type(r["value"]) is type(valor) and r["value"] == valor
                    and r["quality"] == ("missing" if valor is None else "known"))
    valor = valores[item]
    _check_response(m.job, item, valor, numero, inicio, (leitura, valor if leitura == "known" else None, prazo))
    dados = ["recuperar-leitura-v1", m.digest, s["pedido"], evento, ultima, cota]
    if origem:
        dados.extend((origem, recibo))
    resumo = sha256(json.dumps(dados, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return dict(item=item, numero=numero, leitura=leitura, proximo=prazo, comprovante=resumo,
                **({"origem": origem} if origem else {}))


def recuperar(m, agora, pedido, comprovante, indice, auditar, usuario, corte):
    if m._leitura or type(pedido) is not str or type(comprovante) is not str:
        raise PermissionError("Recuperação de leitura indisponível.")
    with m._abrir() as (db, politica), exclusive_worker(m.banco), db:
        db.execute("PRAGMA trusted_schema=OFF")
        if auditar is not None:
            # O SQLite coordena a conclusão do índice e o commit da missão por rollback journal.
            db.execute("ATTACH DATABASE ? AS controle_wolf", (str(indice),))
            db.execute("PRAGMA controle_wolf.synchronous=FULL")
            _exigir(db.execute("PRAGMA controle_wolf.journal_mode").fetchone() == ("delete",))
        _exigir(db.execute("PRAGMA main.journal_mode").fetchone() == ("delete",))
        cota_anexa = any(r["desfecho"] is None for r in reservas(m).values())
        if cota_anexa:
            m.cota.anexar(db)
        db.execute("BEGIN IMMEDIATE")
        _, resumo = conferir_estado(m, agora, banco=db, cota_anexa=cota_anexa)
        leitura = resumo.get("recuperavel")
        if (not leitura or resumo["pedido"] != pedido or leitura["comprovante"] != comprovante
                or politica.ativa("consulta") != 1):
            raise PermissionError("Confira o pedido e a leitura recuperável desta missão.")
        s = m._ler(db)
        item, numero = leitura["item"], leitura["numero"]
        desfecho, ate = leitura["leitura"], leitura["proximo"]
        if leitura.get("origem") == "antes_cota":
            _exigir(cota_anexa)
            m.cota.confirmar_recibo(db, chave_cota(m.job.scope, item, numero), agora, s["agora"], ate)
        chave = (*m.job.scope, item)
        atualizada = db.execute(f"""UPDATE attempt SET outcome=?, retry_at=? WHERE {SCOPE}
            AND item=? AND number=? AND outcome='reserved' AND retry_at IS NULL""",
            (desfecho, ate, *chave, numero))
        _exigir(atualizada.rowcount == 1)
        if ate is None or numero == m.job.limit:
            qualidade = "failed" if ate is not None else desfecho
            valor = dict(m.job.items)[item] if qualidade == "known" else None
            db.execute("INSERT INTO result VALUES (?, ?, ?, ?, ?, ?)", (*chave, qualidade, valor))
        s.update(agora=agora, estado="espera" if ate is not None else "pronta", proximo=ate,
                 coleta="waiting" if ate is not None else None, restricao="429" if ate is not None else None)
        s["intervencoes"] += 1
        m._salvar(db, s, "recuperar_leitura", "supervisor", usuario=usuario, leitura=leitura)
        if auditar is not None:
            auditar(db, agora)
        if corte:
            corte("antes_commit", item, numero, desfecho, ate)
    if corte:
        corte("apos_commit", item, numero, desfecho, ate)
