"""Pedidos fechados de Integridade para Variação, vinculados à rodada e a três relatórios."""

from extensions.local.analistas import MOTIVOS
from packages.orchestration.comparacao import indices
from packages.core.identidade import chave_registro, validar_identificador


def _exigir(condicao):
    if not condicao:
        raise ValueError("Consulta histórica incompatível com os relatórios da rodada.")


def referencia(codigo, ler, atual, par):
    """Confere autorização, tipo, escopo e conteúdo da base sob a trava da fila."""
    if validar_identificador(codigo) in par:
        raise ValueError("Escolha um terceiro relatório como base.")
    base = ler(codigo)
    indice, _ = indices(base, atual)
    _exigir(base["codigo"] == codigo)
    return dict(codigo=codigo, resumo=chave_registro([base["pedido"], indice])), indice


class Consultas:
    """Reconstitui o encaminhamento sem executar um analista nem abrir a fonte."""

    def __init__(self, registro, itens, indice):
        self.codigo = registro["base"]["codigo"]
        self.vinculo = chave_registro(["consultas-v1", registro["contexto"], registro["rodada"],
                               registro["equipe"], registro["base"]])
        self.itens = itens
        self.indice = indice
        self.pedidos = {}
        self.enviadas = []

    def preparar(self, etapa):
        # Os remetentes veem apenas referências opacas. Os valores históricos
        # só chegam a Variação se houver pedido e dois números conhecidos.
        if etapa == "integridade":
            return []
        return [[ref, "known", self.pedidos[ref]["valor_base"], "known", self.pedidos[ref]["depois"]]
                for ref in self.enviadas]

    def recibo(self, etapa, resultado):
        return dict(**resultado, vinculo=chave_registro([self.vinculo, etapa, resultado]))

    def confirmar(self, evento):
        etapa = evento["etapa"]
        campo = "pedidos" if etapa == "integridade" else "respostas"
        _exigir(type(evento.get(campo)) is list and ("respostas" if campo == "pedidos" else "pedidos") not in evento)
        resultado = {"achados": evento["achados"], campo: evento[campo]}
        _exigir(evento.get("vinculo") == self.recibo(etapa, resultado)["vinculo"])
        if etapa == "integridade":
            self._solicitar(evento["pedidos"])
            # A resposta pertence a este recibo e à lista exata encaminhada.
            self.vinculo = evento["vinculo"]
            return {}
        return self._responder(evento["respostas"])

    def _solicitar(self, pedidos):
        elegiveis = [ref for ref, r in self.itens.items() if r["qualidade_antes"] in ("missing", "failed")
                     and r["qualidade_depois"] == "known"]
        _exigir(pedidos == elegiveis)
        for ref in pedidos:
            r = self.itens[ref]
            qualidade, valor = self.indice.get(r["item"], ("fora", None))
            if qualidade == "known":
                self.enviadas.append(ref)
            self.pedidos[ref] = dict(item=r["item"], origem=r["qualidade_antes"], qualidade_base=qualidade,
                                      valor_base=valor, depois=r["depois"], motivo=None,
                                      estado="pendente" if qualidade == "known" else "sem_base")

    def _responder(self, respostas):
        _exigir(len(respostas) == len(self.enviadas))
        alertas = {}
        for ref, r in zip(self.enviadas, respostas, strict=True):
            _exigir(type(r) is dict and r.keys() == {"ref", "motivo"} and r["ref"] == ref
                    and r["motivo"] in (*MOTIVOS["variacao"], "sem_alerta"))
            self.pedidos[ref].update(estado="respondida", motivo=r["motivo"])
            if r["motivo"] != "sem_alerta":
                alertas[ref] = dict(**self.itens[ref], etapa="variacao", motivo=r["motivo"],
                                     base=self.codigo, valor_base=self.pedidos[ref]["valor_base"])
        return alertas

    def resumo(self, estado):
        if estado == "cancelada":
            for pedido in self.pedidos.values():
                if pedido["estado"] == "pendente":
                    pedido["estado"] = "cancelada"
        return dict(base=self.codigo, consultas=list(self.pedidos.values()))
