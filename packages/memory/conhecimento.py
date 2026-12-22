"""Conhecimento do projeto. A identidade e o canal vêm do controlador, nunca do conteúdo."""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import time
import unicodedata

from packages.core.estado import exigir_copia_em_memoria
from packages.security import protecao_local


@dataclass(frozen=True)
class Identidade:
    empresa: str
    projeto: str
    grupo: str
    agente: str
    supervisor: bool = False
    conversa: str | None = None


_TIPOS = ("individual", "grupo", "projeto", "empresa")
_CLASSES = ("nota", "documento", "episodio", "procedimento", "conversa")
_CONCEITOS = ({"estoque", "saldo", "inventario", "saldos", "estoques"},
              {"receita", "faturamento"}, {"sku", "variante", "variacao", "variantes"},
              {"devolucao", "devolucoes", "retorno"}, {"custo", "despesa", "custos", "despesas"},
              {"quebra", "falha", "erro", "falhas", "erros"}, {"prazo", "vencimento", "validade"},
              {"compra", "aquisicao"}, {"aprovacao", "autorizacao"}, {"ausente", "ausencia", "faltante"})
_COMUNS = set("a o as os de do da dos das a em no na nos nas um uma para e que ao com por qual quais como".split())
_REGISTRO = {"texto", "fonte", "dias"}
_REVISAO = {"codigo", "revisao"}
_CAMPOS = {"estado": set(), "buscar": {"consulta"}, "contexto": {"consulta", "limite"},
           "registrar": _REGISTRO | {"tipo"}, "propor": _REGISTRO | {"tipo", "classe"},
           "corrigir": _REGISTRO | _REVISAO, "excluir": _REVISAO, "aprovar": _REVISAO,
           "reconstruir": set()}


def _exigir(ok):
    if not ok:
        raise ValueError("Conhecimento indisponível ou desatualizado.")


def _escopos(i):
    _exigir(isinstance(i, Identidade) and type(i.supervisor) is bool)
    chaves = [i.empresa, i.projeto, i.grupo, i.agente]
    if i.conversa is not None:
        chaves.append(i.conversa)
    _exigir(all(type(v) is str and re.fullmatch("[a-z0-9-]{1,48}", v) for v in chaves))
    escopos = {tipo: "/".join(chaves[:n]) for tipo, n in zip(_TIPOS, (4, 3, 2, 1))}
    if i.conversa:
        escopos["conversa"] = "/".join(chaves)
    return escopos


def _texto(v, limite):
    _exigir(type(v) is str and v.strip() and len(v) <= limite and "\0" not in v
            and not re.search(r"[\ud800-\udfff]", v))
    return v.strip()


def _validar(pedido, i, escopos):
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
    acao = pedido["acao"]
    _exigir(acao in _CAMPOS)
    obrigatorios = _CAMPOS[acao] | {"acao"}
    opcionais = set()
    if acao in ("registrar", "propor", "corrigir"):
        opcionais.update(("evidencia", "confianca"))
    if acao == "registrar":
        opcionais.add("classe")
    _exigir(obrigatorios <= pedido.keys() <= obrigatorios | opcionais)
    if acao in ("aprovar", "reconstruir"):
        _exigir(i.supervisor)
    if acao in ("registrar", "propor"):
        tipo = pedido["tipo"]
        _exigir(type(tipo) is str and tipo in escopos)
        if acao == "propor":
            _exigir(tipo in ("grupo", "projeto", "empresa") and pedido["classe"] in ("episodio", "procedimento"))
        else:
            _exigir(i.supervisor or tipo in ("individual", "conversa") and pedido.get("classe") != "procedimento")
    if acao in ("corrigir", "excluir", "aprovar"):
        _exigir(all(type(pedido[k]) is int and 0 < pedido[k] < 2**63 for k in _REVISAO))
    if acao == "contexto":
        _exigir(type(pedido["limite"]) is int and 128 <= pedido["limite"] <= 4000)
        _texto(pedido["consulta"], 120)
    if acao == "buscar":
        _exigir(type(pedido["consulta"]) is str and len(pedido["consulta"]) <= 120)
    return acao


def _termos(texto):
    limpo = unicodedata.normalize("NFD", texto.casefold())
    termos = set(re.findall("[a-z0-9]+", "".join(c for c in limpo if not unicodedata.combining(c))))
    return termos - _COMUNS or termos


def _expandir(termos):
    ampliados = termos.copy()
    for grupo in _CONCEITOS:
        if termos & grupo:
            ampliados.update(grupo)
    return ampliados


def _resumo(texto, consulta=None, maximo=480):
    """Extrai trechos da fonte em ordem original, inclusive no início de conversas longas."""
    blocos = [s.strip() for s in re.split(r"[\r\n]+|(?<=[.!?])\s+", texto) if s.strip()]
    trechos = [b[n:n+220] for b in blocos for n in range(0, len(b), 220)]
    if not trechos:
        return ""
    termos = [_termos(t) for t in trechos]
    frequencia = Counter(t for palavras in termos for t in palavras if len(t) > 2)
    relevantes = set(p for p, _ in frequencia.most_common(8))
    alvos = consulta or set()
    vizinhos = _expandir(alvos)
    def peso(k):
        return (len(termos[k] & alvos), len(termos[k] & vizinhos),
                len(termos[k] & relevantes) + int(k in (0, len(trechos)-1)))
    ordem = sorted(range(len(trechos)), key=peso, reverse=True)
    escolhidos = []
    restante = maximo
    for k in ordem:
        if len(trechos[k]) <= restante or not escolhidos:
            escolhidos.append(k)
            restante -= len(trechos[k]) + 3
        if restante <= 0 or len(escolhidos) >= 4:
            break
    return " … ".join(trechos[k] for k in sorted(escolhidos))[:maximo]


def _contexto(escopo, codigo, revisao, expira):
    # Mesmo vínculo das notas do Estúdio 13.
    return json.dumps(["conhecimento-v1", escopo, codigo, revisao, expira]).encode()


def _selar(dados, contexto):
    return protecao_local.selar(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode(), contexto)


def _ler(linha):
    codigo, escopo, revisao, expira, blob = linha
    dados = json.loads(protecao_local.abrir(blob, _contexto(escopo, codigo, revisao, expira)))
    return dict({"classe": "nota", "confianca": 50, "evidencia": "", "estado": "aprovado"}, **dados)


def _indice(db, linha, dados, reconstruir):
    codigo, escopo, revisao, expira, blob = linha
    vinculo = b"indice-v1" + _contexto(escopo, codigo, revisao, expira) + sha256(blob).digest()
    if not reconstruir:
        existente = db.execute("SELECT conteudo FROM indice WHERE codigo=?", (codigo,)).fetchone()
        if existente:
            return json.loads(protecao_local.abrir(existente[0], vinculo))
    termos = _termos(" ".join(dados[k] for k in ("texto", "fonte", "evidencia")))
    indice = dict(termos=sorted(termos), resumo=_resumo(dados["texto"]))
    db.execute("INSERT OR REPLACE INTO indice VALUES (?,?)", (codigo, _selar(indice, vinculo)))
    return indice


def _material(pedido, i, tipo, instante, anterior=None):
    anterior = anterior or {}
    classe = pedido.get("classe", anterior.get("classe", "nota"))
    _exigir(classe in _CLASSES and ((classe == "conversa") == (tipo == "conversa")))
    texto = _texto(pedido["texto"], 1200 if classe == "nota" else 16000)
    fonte = _texto(pedido["fonte"], 120)
    evidencia = pedido.get("evidencia", anterior.get("evidencia", ""))
    if classe in ("episodio", "procedimento") or evidencia != "":
        evidencia = _texto(evidencia, 120)
    confianca = pedido.get("confianca", anterior.get("confianca", 50))
    _exigir(type(confianca) is int and 0 <= confianca <= 100)
    _exigir(type(pedido["dias"]) is int and 1 <= pedido["dias"] <= 365)
    pendente = pedido["acao"] == "propor" or classe == "procedimento" or anterior.get("estado") == "pendente"
    return dict(texto=texto, fonte=fonte, evidencia=evidencia, classe=classe, confianca=confianca,
                autor=i.agente, instante=instante, estado="pendente" if pendente else "aprovado",
                proponente=i.agente if pedido["acao"] == "propor" else anterior.get("proponente"))


def _gravar(db, pedido, i, escopos, tipos, instante):
    acao = pedido["acao"]
    if acao in ("registrar", "propor"):
        tipo = pedido["tipo"]
        dados = _material(pedido, i, tipo, instante)
        escopo = escopos[tipo]
        revisao = 0
        codigo = db.execute("INSERT INTO fatos(escopo,revisao,expira,conteudo) VALUES(?,0,0,X'')",
                            (escopo,)).lastrowid
    else:
        codigo, revisao = pedido["codigo"], pedido["revisao"]
        linha = db.execute("SELECT codigo,escopo,revisao,expira,conteudo FROM fatos WHERE codigo=? AND revisao=?",
                           (codigo, revisao)).fetchone()
        _exigir(linha and linha[1] in tipos)
        escopo, expira = linha[1], linha[3]
        tipo = tipos[escopo]
        _exigir(i.supervisor or tipo in ("individual", "conversa"))
        if acao == "excluir":
            db.execute("DELETE FROM fatos WHERE codigo=?", (codigo,))
            return
        anterior = _ler(linha)
        if acao == "aprovar":
            # Elevar o papel do agente que propôs a mudança não o torna seu revisor.
            _exigir(anterior["estado"] == "pendente" and anterior.get("proponente") != i.agente)
            dados = dict(anterior, estado="aprovado", revisor=i.agente, aprovado_em=instante)
        else:
            dados = _material(pedido, i, tipo, instante, anterior)
        db.execute("DELETE FROM indice WHERE codigo=?", (codigo,))
    if acao != "aprovar":
        expira = instante + pedido["dias"] * 86400
    escopo = escopos[tipo] + (":pendente" if dados["estado"] == "pendente" else "")
    revisao += 1
    blob = _selar(dados, _contexto(escopo, codigo, revisao, expira))
    db.execute("UPDATE fatos SET escopo=?,revisao=?,expira=?,conteudo=? WHERE codigo=?",
               (escopo, revisao, expira, blob, codigo))


def _tamanho(dados):
    return len(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode())


def _contexto_limitado(itens, termos, limite):
    # O limite inclui a citação. Nunca trunque a origem de um trecho.
    resultado = {"itens": [], "total": 0}
    for item in itens[:5]:
        trecho = _resumo(item["texto"], termos)
        linha = dict(codigo=item["codigo"], revisao=item["revisao"], fonte=item["fonte"], texto="")
        if item["evidencia"]:
            linha["evidencia"] = item["evidencia"]
        resultado["itens"].append(linha)
        resultado["total"] += 1
        baixo, alto = 0, len(trecho)
        while baixo < alto:
            meio = (baixo + alto + 1) // 2
            linha["texto"] = trecho[:meio]
            if _tamanho(resultado) <= limite:
                baixo = meio
            else:
                alto = meio - 1
        if baixo < min(16, len(trecho)):
            resultado["itens"].pop()
            resultado["total"] -= 1
        else:
            linha["texto"] = trecho[:baixo]
    return resultado


def executar(pasta, pedido, *, identidade, agora=None):
    """Executa com uma identidade confiável e escopo filtrado antes de decifrar."""
    escopos = _escopos(identidade)
    acao = _validar(pedido, identidade, escopos)
    consulta = pedido.get("consulta", "")
    termos = _termos(consulta)
    _exigir(not consulta.strip() or termos)
    vizinhos = _expandir(termos)
    instante = int(time.time()) if agora is None else agora
    _exigir(type(instante) is int and 0 <= instante < 2**62)
    tipos = {v: k for k, v in escopos.items()}
    if identidade.supervisor and acao != "contexto":
        tipos.update({v+":pendente": k for k, v in escopos.items()})
    espacos = ",".join("?" for _ in tipos)
    raiz = Path(pasta)
    _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
    arquivo = raiz / "conhecimento.sqlite"
    for sufixo in ("", "-wal", "-shm", "-journal"):
        alvo = arquivo.with_name(arquivo.name + sufixo)
        _exigir(not alvo.is_symlink() and (not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1))
    with closing(sqlite3.connect(arquivo)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS fatos(
            codigo INTEGER PRIMARY KEY AUTOINCREMENT, escopo TEXT NOT NULL, revisao INTEGER NOT NULL,
            expira INTEGER NOT NULL, conteudo BLOB NOT NULL) STRICT""")
        db.execute("CREATE INDEX IF NOT EXISTS escopos ON fatos(escopo,expira)")
        db.execute("""CREATE TABLE IF NOT EXISTS indice(
            codigo INTEGER PRIMARY KEY REFERENCES fatos(codigo) ON DELETE CASCADE, conteudo BLOB NOT NULL) STRICT""")
        db.execute(f"DELETE FROM fatos WHERE expira<=? AND escopo IN ({espacos})", (instante, *tipos))
        # Bancos anteriores à existência do índice podem ter removido notas sem acionar as FKs.
        db.execute("DELETE FROM indice WHERE NOT EXISTS (SELECT 1 FROM fatos WHERE fatos.codigo=indice.codigo)")
        if acao in ("registrar", "propor", "corrigir", "aprovar", "excluir"):
            _gravar(db, pedido, identidade, escopos, tipos, instante)
        itens = []
        for linha in db.execute(f"""SELECT codigo,escopo,revisao,expira,conteudo FROM fatos
                                  WHERE escopo IN ({espacos})""", tuple(tipos)):
            codigo, escopo, revisao, expira, _ = linha
            dados = _ler(linha)
            indice = _indice(db, linha, dados, acao == "reconstruir")
            palavras = set(indice["termos"])
            pontos = 3 * len(termos & palavras) + len(vizinhos & palavras)
            if not termos or pontos:
                itens.append(dict(dados, codigo=codigo, tipo=tipos[escopo], revisao=revisao,
                                  expira=expira, pontos=pontos, resumo=indice["resumo"]))
        itens.sort(key=lambda r: (r["pontos"], r["instante"], r["codigo"]), reverse=True)
        if acao == "contexto":
            return _contexto_limitado(itens, termos, pedido["limite"])
        return dict(itens=itens[:25], total=len(itens))


def transferir_copia(db, escopo, *, restaurando):
    """Converte somente uma cópia em memória, com o formato nativo do módulo."""
    exigir_copia_em_memoria(db)
    converter = protecao_local.selar if restaurando else protecao_local.abrir
    db.execute("DELETE FROM indice")
    db.execute("DELETE FROM fatos WHERE expira<=?", (int(time.time()),))
    for codigo, chave, rev, expira, blob in db.execute("SELECT * FROM fatos").fetchall():
        base = chave.removesuffix(":pendente")
        _exigir(base == escopo[0] or base == "/".join(escopo) or base.startswith("/".join(escopo)+"/"))
        dados = converter(blob, _contexto(chave, codigo, rev, expira))
        db.execute("UPDATE fatos SET conteudo=? WHERE codigo=?", (dados, codigo))
