"""Pareceres locais sobre referências opacas. Somente regras e estatística descritiva."""

from fractions import Fraction
from math import isfinite
import re
from statistics import median


MODELOS = {"integridade": ("cobertura", "cadastro"), "variacao": ("limiar", "robusto")}
MOTIVOS = {
    "integridade": ("saiu", "falhou", "ausente", "entrou"),
    "variacao": ("ficou_zero", "deixou_zero", "mudou_sinal", "alta", "queda", "acima_padrao", "abaixo_padrao"),
}
ROTULOS = {
    "saiu": "Fora da versão atual",
    "falhou": "Falha na consulta atual",
    "ausente": "Sem valor na versão atual",
    "entrou": "Novo identificador com valor",
    "ficou_zero": "Passou a zero",
    "deixou_zero": "Deixou de ser zero",
    "mudou_sinal": "Mudança de sinal",
    "alta": "Alta de pelo menos 50%",
    "queda": "Queda de pelo menos 50%",
    "acima_padrao": "Variação acima do padrão do lote",
    "abaixo_padrao": "Variação abaixo do padrão do lote",
}


def validar(etapa, modelo, linhas, *, consulta=None):
    """Recusa o lote inteiro antes de admitir qualquer resultado."""
    if type(etapa) is not str or etapa not in MODELOS or type(modelo) is not str or modelo not in MODELOS[etapa]:
        raise ValueError("Perfil de análise inválido.")
    if type(linhas) is not list or len(linhas) > 10000:
        raise ValueError("Lote de análise inválido.")
    if consulta is not None:
        if (type(consulta) is not list or len(linhas) + len(consulta) > 10000
                or (etapa == "integridade" and consulta)):
            raise ValueError("Consulta entre especialistas inválida.")
        # Uma referência só pode ser comparada com uma origem por rodada.
        linhas = linhas + consulta
    vistos = set()
    for linha in linhas:
        if type(linha) is not list or len(linha) != 5:
            raise ValueError("Estrutura de evidência inválida.")
        ref, qa, a, qb, b = linha
        if (type(ref) is not str or not re.fullmatch(r"r[0-9]{5}", ref)
                or not "r00001" <= ref <= "r10000" or ref in vistos):
            raise ValueError("Referência inválida ou repetida.")
        vistos.add(ref)
        for qualidade, valor in ((qa, a), (qb, b)):
            if type(qualidade) is not str or qualidade not in ("known", "missing", "failed", "fora"):
                raise ValueError("Qualidade inválida.")
            if etapa == "integridade":
                if valor is not None or qa == qb == "fora":
                    raise ValueError("A integridade exige referências presentes e valores ocultos.")
            elif qualidade != "known" or not (
                type(valor) is int and -(2**63) <= valor < 2**63 or type(valor) is float and isfinite(valor)
            ):
                raise ValueError("A variação exige dois números conhecidos.")


def _integridade(modelo, linhas):
    finais = {"fora": "saiu", "failed": "falhou", "missing": "ausente"}
    alertas = {}
    for ref, antes, _, depois, _ in linhas:
        if depois in finais:
            alertas[ref] = finais[depois]
        elif modelo == "cadastro" and antes == "fora":
            alertas[ref] = "entrou"
    return alertas


def _variacao(modelo, linhas):
    alertas, mudancas = {}, {}
    for ref, _, a, _, b in linhas:
        if a == b == 0:
            continue
        if b == 0:
            alertas[ref] = "ficou_zero"
        elif a == 0:
            alertas[ref] = "deixou_zero"
        elif (a < 0) != (b < 0):
            alertas[ref] = "mudou_sinal"
        else:
            # Inclui pares estáveis. Frações preservam os limites decimais sem dividir por zero.
            anterior = Fraction(str(a))
            mudancas[ref] = (Fraction(str(b)) - anterior) / abs(anterior)

    if modelo == "limiar" or len(mudancas) < 5:
        for ref, d in mudancas.items():
            if abs(d) >= Fraction(1, 2):
                alertas[ref] = "alta" if d > 0 else "queda"
        return alertas

    centro = median(mudancas.values())
    mad = median(abs(d - centro) for d in mudancas.values())
    minimo = Fraction(1, 10)
    corte = max(minimo, Fraction(9, 2) * mad)
    for ref, d in mudancas.items():
        if abs(d) >= minimo and abs(d - centro) >= corte:
            alertas[ref] = "acima_padrao" if d > centro else "abaixo_padrao"
    return alertas


def analisar(etapa, modelo, linhas, *, consulta=None):
    """Sem consulta retorna só achados. Na troca também devolve pedidos ou respostas."""
    validar(etapa, modelo, linhas, consulta=consulta)
    calcular = _integridade if etapa == "integridade" else _variacao
    achados = [dict(ref=ref, motivo=motivo) for ref, motivo in sorted(calcular(modelo, linhas).items())]
    if consulta is None:
        return achados
    if etapa == "integridade":
        pedidos = sorted(ref for ref, antes, _, depois, _ in linhas
                         if antes in ("missing", "failed") and depois == "known")
        return dict(achados=achados, pedidos=pedidos)

    # Períodos diferentes não devem afetar a mediana nem o desvio do lote principal.
    alertas = _variacao(modelo, consulta)
    respostas = [dict(ref=ref, motivo=alertas.get(ref, "sem_alerta"))
                 for ref in sorted(linha[0] for linha in consulta)]
    return dict(achados=achados, respostas=respostas)


def conferir_dialogo(etapa, modelo, linhas, consulta, resposta):
    """A ausência de alerta exige uma resposta explícita. Omissão invalida o turno."""
    if (consulta is None or type(resposta) is not dict
            or resposta != analisar(etapa, modelo, linhas, consulta=consulta)):
        raise ValueError("Divergência no diálogo entre especialistas.")
