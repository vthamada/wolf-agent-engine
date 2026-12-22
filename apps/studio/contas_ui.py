"""Contas empresariais. A sessão decide escopo e papel, a interface nunca fornece a sonda."""
import json
import os
import re
from tempfile import NamedTemporaryFile

from packages.security import acesso, protecao_local
from packages.providers import assinaturas, claude
from packages.core.caminhos import caminho_local
from packages.providers.consumo import Rota, _exigir, _hash, _nome, _numero
from packages.providers.contas import Contas, _Livro, _digest, _identidade
from packages.orchestration.despacho import Despacho

_AGENTE = {"grupo", "agente"}
_TURNO = _AGENTE | {"missao", "chave"}
_VINCULO = _AGENTE | {"versao"}
_ACOES = {
    "estado": _AGENTE,
    "verificar": _VINCULO | {"confirmar"},
    "franquias": set(),
    "modelos": {"provedor", "confirmar"},
    "propor": _VINCULO | {"provedor", "modelo", "conta", "capacidade", "qualidade", "dias", "confirmar"},
    "atestar": _VINCULO | {"evidencia", "confirmar"},
    "revogar": _VINCULO | {"confirmar"},
    "consumo": {"filtro"},
    "limitar": {"filtro", "periodo", "turnos", "tokens", "micros", "confirmar"},
    "enviar": _TURNO | {"versao", "dispositivo", "complexidade", "qualidade", "teto", "texto",
                        "confirmar", "sem_excedente", "mostrar"},
    "consultar": _TURNO | {"versao", "mostrar"},
    "recibo": _TURNO,
    "conciliar": _TURNO | {"versao", "provedor", "conta", "referencia", "micros", "tokens", "confirmar"},
}
_PROVEDORES = ("codex", "claude-code")
_MAX_MEDICOES = 32


def _arquivo(fila):
    # Cache descartável por instalação. A custódia nunca o transporta.
    return caminho_local(fila.pasta.parent / ("franquias-" + _hash(*fila.escopo) + ".bin"))


def _contexto(fila):
    return _hash("franquias-v1", *fila.escopo, os.path.normcase(str(fila.pasta))).encode()


def _leituras(fila):
    arquivo = _arquivo(fila)
    if not arquivo.exists():
        return []
    _exigir(arquivo.is_file() and arquivo.stat().st_size <= 65536)
    itens = json.loads(protecao_local.abrir(arquivo.read_bytes(), _contexto(fila)))
    _exigir(type(itens) is list and len(itens) <= _MAX_MEDICOES)
    return itens


def _gravar(fila, item):
    # Todas as operações usam a trava exclusiva do projeto. Se a medição
    # falhar, o marcador anterior à sonda impede reapresentar o saldo antigo.
    alvo = _arquivo(fila)
    itens = [item] + [v for v in _leituras(fila) if v["chave"] != item["chave"]]
    dados = protecao_local.selar(json.dumps(itens[:_MAX_MEDICOES]).encode(), _contexto(fila))
    with NamedTemporaryFile(dir=alvo.parent, delete_on_close=False) as temporario:
        temporario.write(dados)
        temporario.flush()
        os.fsync(temporario.fileno())
        temporario.close()
        os.replace(temporario.name, alvo)


def _franquias(fila):
    with fila._conexao("auditar", "conta_franquias") as indice:
        _exigir(acesso.protegido(indice) and fila._sessao is not None)
        livro = _Livro(fila, indice, None)
        projeto = fila.escopo[1]
        linhas = []
        with livro._db() as (db, agora):
            global_definido = bool(db.execute("SELECT 1 FROM limites WHERE filtro='{}'").fetchone())
            if db.execute("PRAGMA user_version").fetchone()[0] == 2:
                for item in _leituras(fila):
                    chave = livro._escopo((projeto, item["grupo"], item["agente"]))
                    _exigir(item["chave"] == chave)
                    p = db.execute("SELECT * FROM politicas WHERE escopo=?", (chave,)).fetchone()
                    v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
                    if not (p and v and p["validade"] > agora and v["estado"] == "ativa"
                            and p["revisao"] == v["versao"] == item["versao"]
                            and item["prova"] == _hash(v["identidade"], v["evidencia"], p["rotas"])):
                        continue
                    try:
                        titular = livro.ativo(v["titular"], "operador")
                        supervisor = livro.ativo(v["revisor"], "supervisor")
                    except ValueError:
                        continue
                    if titular != v["solicitante"] or supervisor != json.loads(v["evidencia"])["revisor"]:
                        continue
                    rota, = json.loads(p["rotas"])
                    if rota["modalidade"] != "assinatura" or rota["provedor"] not in _PROVEDORES:
                        continue
                    instante = item["instante"]
                    estado = "recente"
                    if not item["verificada"]:
                        estado = "falha"
                    elif item["livres"] is None:
                        estado = "sem_medicao"
                    elif not 0 <= agora - instante < 300:
                        estado = "antiga"
                    elif db.execute("""SELECT 1 FROM recibos WHERE projeto=? AND provedor=?
                            AND estado NOT IN ('cancelada','reutilizada')
                            AND (instante>=? OR estado IN ('reservada','enviada','incerta')) LIMIT 1""",
                            (projeto, rota["provedor"], instante)).fetchone():
                        estado = "atividade"
                    linhas.append(dict(grupo=item["grupo"], agente=item["agente"], versao=v["versao"],
                                       provedor=rota["provedor"], modelo=rota["modelo"], conta=rota["conta"],
                                       instante=instante, estado=estado,
                                       percentuais_livres=item["livres"] if estado == "recente" else None))
            filtros = [dict(projeto=projeto, **{k: l[k] for k in ("grupo", "agente", "provedor", "conta")})
                       for l in linhas]
            for linha, saldos in zip(linhas, livro._saldos(db, agora, filtros), strict=True):
                disponiveis = livro._efetivos(saldos)
                linha["turnos"] = disponiveis["turnos"] if global_definido else None
                linha["tokens"] = disponiveis["tokens"]
        return dict(instante=agora, vinculos=linhas, limite_geral=global_definido, maximo=_MAX_MEDICOES)


def _modelos(fila, provedor):
    with fila._conexao("operar", "conta_catalogo") as db:
        _exigir(acesso.protegido(db) and fila._sessao is not None)
        modelos = assinaturas.modelos_chatgpt() if provedor == "codex" else claude.modelos()
        validos = [m for m in modelos if type(m) is str and re.fullmatch("[a-z0-9][a-z0-9._-]{0,79}", m)]
        _exigir(validos)
        return dict(provedor=provedor, modelos=validos[:100])


def _estado(fila, contas, pedido):
    # A CLI trata vínculo inexistente como falha. Só ofereça a primeira proposta
    # quando a ausência for comprovada, sem converter falhas em uma revisão zero.
    with fila._conexao("ler", "conta_localizar") as db:
        _exigir(acesso.protegido(db) and fila._sessao is not None)
        livro = _Livro(fila, db, None)
        escopo = livro._escopo((fila.escopo[1], pedido["grupo"], pedido["agente"]))
        with livro._db() as (base, _):
            if not base.execute("SELECT 1 FROM politicas WHERE escopo=?", (escopo,)).fetchone():
                return dict(estado="livre", versao=0)
    return contas.executar(pedido)


def _recibo(fila, pedido):
    # O auditor não abre a resposta e pode conferir um turno mesmo após revogação.
    with fila._conexao("auditar", "conta_recibo") as db:
        _exigir(acesso.protegido(db) and fila._sessao and fila._sessao.papel == "auditor")
        livro = _Livro(fila, db, None)
        escopo = (fila.escopo[1], pedido["grupo"], pedido["agente"])
        return livro.consultar(escopo, pedido["missao"], pedido["chave"])


def _verificar(fila, pedido, contas):
    with fila._conexao("operar", "conta_verificar") as indice:
        _exigir(acesso.protegido(indice) and fila._sessao is not None)
        livro = _Livro(fila, indice, contas.verificar)
        chave = livro._escopo((fila.escopo[1], pedido["grupo"], pedido["agente"]))

        def vinculo():
            with livro._db() as (db, agora):
                _exigir(db.execute("PRAGMA user_version").fetchone()[0] == 2)
                p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?", (chave, agora)).fetchone()
                v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
                _exigir(v and p and p["revisao"] == pedido["versao"])
                rota = livro._titular(v, p)
                _exigir(rota["modalidade"] == "assinatura" and rota["provedor"] in _PROVEDORES)
                return rota, v["identidade"], _hash(v["identidade"], v["evidencia"], p["rotas"]), agora

        rota, identidade, prova_vinculo, inicio = vinculo()
        item = dict(grupo=pedido["grupo"], agente=pedido["agente"], versao=pedido["versao"],
                    chave=chave, prova=prova_vinculo, instante=inicio, verificada=False, livres=None)
        _gravar(fila, item)
        if rota["provedor"] == "codex":
            email, modelos, saldos = assinaturas.modelos_chatgpt(medir=True)
            _exigir(_identidade(fila.escopo, rota, email) == identidade and rota["modelo"] in modelos)
            _exigir(type(saldos) is list and 1 <= len(saldos) <= 2)
            for valor in saldos:
                _numero(valor, 11, 100)
        else:
            prova = contas.verificar(rota)
            _exigir(prova["identidade"] == identidade and prova["disponivel"] and prova["modalidade_validada"])
            saldos = None
        _exigir((rota, identidade, prova_vinculo) == vinculo()[:3])
        _gravar(fila, dict(item, verificada=True, livres=saldos))
        return dict(verificada=True, percentuais_livres=saldos, instante=inicio)


def executar(fila, pedido):
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
    op = pedido["acao"]
    _exigir(op in _ACOES and pedido.keys() == _ACOES[op] | {"acao"})
    p = dict(pedido)
    if "confirmar" in p:
        _exigir(p["confirmar"] is True)
        if op != "conciliar":
            del p["confirmar"]
    if "versao" in p:
        _numero(p["versao"], 0 if op == "propor" else 1)
    for k in _TURNO.intersection(p):
        _nome(p[k])
    if "provedor" in p:
        _exigir(p["provedor"] in _PROVEDORES)
    if "conta" in p:
        _exigir(type(p["conta"]) is str and re.fullmatch("ref-[0-9a-f]{16}", p["conta"]))
    if op == "modelos":
        return _modelos(fila, p["provedor"])
    if op == "franquias":
        return _franquias(fila)
    if op == "recibo":
        return _recibo(fila, p)
    if op in ("enviar", "consultar"):
        mostrar = p.pop("mostrar")
        _exigir(type(mostrar) is bool)
        if op == "enviar":
            p.update(dados="publicos", autorizar=True)
        resultado = Despacho(fila).executar(p)
        if not mostrar:
            resultado.pop("texto", None)
        return resultado
    contas = Contas.assinaturas(fila)
    if op == "verificar":
        return _verificar(fila, p, contas)
    if op == "estado":
        return _estado(fila, contas, p)
    if op == "propor":
        rota = Rota(p.pop("provedor"), p.pop("modelo"), p.pop("conta"), "assinatura",
                    p.pop("capacidade"), p.pop("qualidade"), "publicos")
        validade = int(fila.relogio()) + _numero(p.pop("dias"), 1, 31) * 86400
        p.update(rota=vars(rota), validade=validade, consultar_cliente=True)
    elif op == "atestar":
        _digest(p["evidencia"])
        p["consultar_cliente"] = True
    elif op in ("consumo", "limitar"):
        # A CLI administrativa pode filtrar outros projetos. Aqui o gestor entra
        # no próprio projeto para operar e usa o administrativo só para o total.
        filtro = p["filtro"]
        _exigir(type(filtro) is dict and filtro.keys() <= {"grupo", "agente", "missao", "dispositivo"})
        _exigir(fila.escopo[1] != "administracao" or not filtro)
    return contas.executar(p)
