"""Retornos locais. A mensagem referencia a origem cifrada, sem copiar seu texto."""
from hashlib import sha256
from pathlib import Path

from packages.security import acesso
from packages.core.identidade import chave_registro


def _exigir(ok):
    if not ok:
        raise PermissionError("Conversa ou vínculo indisponível.")


class Vinculos:
    """Criado sob a trava do projeto. A sessão e a base pertencem ao mesmo índice."""

    def __init__(self, fila, db):
        self.fila, self.db = fila, db
        self.sessao = fila._sessao
        self.validar(fila.pasta, fila.escopo)

    def validar(self, pasta, escopo):
        _exigir(self.sessao and self.fila._sessao is self.sessao and self.fila.escopo == escopo
                and Path(self.db.execute("PRAGMA database_list").fetchone()[2]) == pasta / "indice.sqlite"
                and self.db.execute("SELECT org,nome FROM projeto").fetchall() == [escopo])
        acesso.exigir(self.db, self.sessao, int(self.fila.relogio()), "ler")

    def conta(self, nome):
        linha = self.db.execute("""SELECT revisao,sal FROM operadores
                                  WHERE nome=? AND papel='operador' AND ativo=1""", (nome,)).fetchone()
        if linha:
            return chave_registro((self.fila.escopo, nome, linha[0], sha256(linha[1]).hexdigest()))

    def _abrir(self, m, nome):
        conta = self.conta(nome)
        _exigir(conta)
        canais = m["retornos"]["canais"]
        anterior = canais.get(nome)
        if not anterior or anterior["conta"] != conta:
            canais[nome] = dict(conta=conta, geracao=1 if not anterior else anterior["geracao"] + 1)
        return dict(canais[nome], titular=nome)

    def registrar(self, mid, m, pedido, ator, agora):
        self.validar(self.fila.pasta, self.fila.escopo)
        acao = pedido["acao"]
        if acao == "criar":
            _exigir(self.sessao.papel == "gestor")
            m["retornos"] = dict(canais={}, destinos={}, recibos=[])
            chefe = next(k for k, v in m["papeis"].items() if v == "coordenador")
            m["retornos"]["final"] = self._abrir(m, chefe)
            return
        r = m.get("retornos")
        if not r:
            return  # Missão anterior à integração. Não inferir autorização retroativa.
        if acao == "atribuir":
            r["final"] = None
            r["destinos"].clear()
        elif acao == "consultar":
            r["destinos"][pedido["evento"]] = self._abrir(m, ator)
        elif acao in ("responder_consulta", "conciliar_consulta") and pedido["desfecho"] == "entregue":
            chave = pedido["consulta"]
            if m["estado"] == "ativa":
                self._entregar(mid, m, r["destinos"].get(chave), chave, agora)
        elif acao == "decidir" and m["estado"] == "aprovada":
            self._entregar(mid, m, r["final"], None, agora)

    def _entregar(self, mid, m, destino, consulta, agora):
        if not destino:
            return
        r = m["retornos"]
        nome = destino["titular"]
        canal = r["canais"][nome]
        if (destino["conta"] != self.conta(nome) or destino["geracao"] != canal["geracao"]
                or canal["conta"] != destino["conta"]):
            return
        versao = m["versao"] + 1
        recibo = chave_registro(("retorno-v1", self.fila.escopo, mid, versao, destino, consulta))
        _exigir(not any(x["versao"] == versao for x in r["recibos"]))
        r["recibos"].append(dict(id=recibo, versao=versao, instante=agora, consulta=consulta,
                                 titular=nome, geracao=destino["geracao"]))

    def projetar(self, mid, m, reiniciar=None):
        nome = self.sessao.nome
        r = m.get("retornos")
        canal = r and r["canais"].get(nome)
        if not canal or canal["conta"] != self.conta(nome):
            return None
        _exigir(m["papeis"].get(nome) in ("especialista", "coordenador"))
        if reiniciar is not None:
            _exigir(type(reiniciar) is int and reiniciar == canal["geracao"])
            canal["geracao"] += 1
        mensagens = []
        for x in r["recibos"]:
            if x["titular"] != nome or x["geracao"] != canal["geracao"]:
                continue
            if x["consulta"] is None:
                _exigir(m["estado"] == "aprovada" and m["papeis"][nome] == "coordenador")
                tipo, autor, texto = "resultado", nome, m["consolidacao"]
            else:
                item = m["consultas"][x["consulta"]]
                _exigir(item["autor"] == nome and item["estado"] == "entregue")
                tipo, autor, texto = "parecer", item["destino"], item["resposta"]
            mensagens.append(dict(id=x["id"], tipo=tipo, autor=autor, texto=texto,
                                  versao=x["versao"], instante=x["instante"]))
        return dict(missao=mid, geracao=canal["geracao"], estado=m["estado"], mensagens=mensagens)


def executar(fila, pedido):
    from packages.agents.equipes import Equipes
    _exigir(type(pedido) is dict and pedido.get("acao") in ("listar", "reiniciar"))
    reiniciar = pedido["acao"] == "reiniciar"
    _exigir(pedido.keys() == ({"acao", "missao", "geracao"} if reiniciar else {"acao"}))
    _exigir(fila.escopo[1] != "administracao")
    with fila._conexao("operar", "conversas_" + pedido["acao"]) as db:
        vinculos = Vinculos(fila, db)
        return Equipes(fila.pasta, *fila.escopo).conversas(vinculos, pedido)
