"""Classificação explícita do supervisor. Uma marca nunca substitui uma proposta do agente."""

ACOES = {"marcar-alta": "alta", "marcar-normal": "normal", "desmarcar": None}


def referencias(item, itens, universo):
    if (item is None) == (itens is None):
        raise ValueError("Selecione um achado ou um lote de achados.")
    ids = [item] if itens is None else itens
    if (type(ids) is not list or not 1 <= len(ids) <= len(universo)
            or not all(type(i) is str for i in ids) or len(set(ids)) != len(ids)):
        raise ValueError("A lista deve conter achados distintos.")
    procurados = set(ids)
    refs = sorted(ref for ref, r in universo.items() if r["item"] in procurados)
    if len(refs) != len(ids):
        raise ValueError("Um item não pertence a esta comparação.")
    return refs


class Conferencia:
    def __init__(self):
        self.ativa = False
        self.marcas = {}

    def aplicar(self, evento, automaticos, inclusoes):
        # O evento leva só referências internas, sem IDs de negócio, valores ou texto livre.
        refs = evento.get("refs")
        campos = {"acao", "instante", "etapa", "refs", "selo"}
        if "usuario" in evento:
            from packages.security.acesso import _nome
            if not _nome(evento["usuario"]):
                raise ValueError("Identificação inválida na conferência.")
            campos.add("usuario")
        if (evento.keys() != campos or type(refs) is not list or not refs
                or len(refs) > len(automaticos) + len(inclusoes)
                or not all(type(ref) is str and (ref in automaticos or ref in inclusoes) for ref in refs)
                or refs != sorted(set(refs))):
            raise ValueError("Confira os achados selecionados para a conferência.")
        classe = ACOES[evento["acao"]]
        for ref in refs:
            if self.marcas.get(ref, {}).get("prioridade_humana") == classe:
                raise ValueError("Selecione somente achados cuja marcação vai mudar.")
            if classe is None:
                del self.marcas[ref]
            else:
                marca = dict(prioridade_humana=classe, conferido_em=evento["instante"])
                if "usuario" in evento:
                    marca["conferido_por"] = evento["usuario"]
                self.marcas[ref] = marca
        self.ativa = True

    def verificar(self, automaticos, inclusoes):
        if self.ativa and len(self.marcas) != len(automaticos) + len(inclusoes):
            raise PermissionError("Confira todos os achados pendentes antes da aprovação.")

    def projetar(self, itens, achados):
        if not self.ativa:
            return {}
        por_item = {a["item"]: a for a in achados}
        altas = divergencias = 0
        for ref, marca in self.marcas.items():
            a = por_item[itens[ref]["item"]]
            a.update(marca)
            altas += a["prioridade_humana"] == "alta"
            divergencias += "prioridade" in a and a["prioridade"] != a["prioridade_humana"]
        n = len(self.marcas)
        return dict(conferencia=dict(total=len(achados), conferidos=n, pendentes=len(achados) - n,
                                     altas=altas, normais=n - altas, divergencias=divergencias))
