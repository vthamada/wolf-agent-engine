"""Sugestões locais de prioridade sobre achados já verificados pelo coordenador."""

from collections import Counter
from fractions import Fraction
import re

from .analistas import MODELOS, MOTIVOS, validar


OPCOES = ("bayes:padrao", "bayes:cauteloso", "vizinhos:k3", "vizinhos:k5")
METODOS = ("regra:impacto", *OPCOES)

# Treino sintético comprimido. Cada linha representa exemplos de um motivo
# e atributo com suas contagens de prioridade alta e normal, nessa ordem.
_INTEGRIDADE = (
    ("saiu", "known", 5, 0), ("saiu", "missing", 0, 4), ("saiu", "failed", 1, 3),
    ("ausente", "known", 4, 1), ("ausente", "missing", 0, 5),
    ("ausente", "failed", 1, 4), ("ausente", "fora", 1, 3),
    ("falhou", "known", 5, 0), ("falhou", "missing", 4, 1),
    ("falhou", "failed", 4, 1), ("falhou", "fora", 3, 1),
    ("entrou", "fora", 0, 5),
)
_VARIACAO = (
    ("ficou_zero", None, 6, 0), ("deixou_zero", None, 0, 5), ("mudou_sinal", None, 5, 0),
    ("queda", -95, 3, 0), ("queda", -82, 3, 0), ("queda", -72, 2, 1),
    ("queda", -65, 0, 2), ("queda", -56, 0, 3), ("queda", -50, 0, 2),
    ("alta", 55, 0, 3), ("alta", 78, 0, 2), ("alta", 100, 1, 3),
    ("abaixo_padrao", -88, 2, 0), ("abaixo_padrao", -74, 2, 1),
    ("abaixo_padrao", -61, 1, 2), ("abaixo_padrao", -40, 0, 2),
    ("abaixo_padrao", -16, 0, 2), ("abaixo_padrao", 13, 0, 2),
    ("acima_padrao", -22, 0, 2), ("acima_padrao", 15, 0, 3),
    ("acima_padrao", 60, 0, 2), ("acima_padrao", 100, 0, 2),
)


def _exigir(condicao):
    if not condicao:
        raise ValueError("Perfil ou evidência de triagem incompatível com a etapa.")


def _atributos(etapa, linha, motivo, *, projeto=False):
    _, qa, a, qb, b = linha
    if etapa == "integridade":
        final = {"saiu": "fora", "ausente": "missing", "falhou": "failed", "entrou": "known"}
        _exigir(final[motivo] == qb and (motivo != "entrou" or qa == "fora"))
        return motivo, qa

    _exigir(a != b)
    # Nessas transições, a razão pode ser indefinida ou ter outra interpretação.
    if a == 0 or b == 0 or (a < 0) != (b < 0):
        esperado = "deixou_zero" if a == 0 else "ficou_zero" if b == 0 else "mudou_sinal"
        _exigir(motivo == esperado)
        if projeto:
            valor = a if b == 0 else b
            return motivo, "negativo" if valor < 0 else "positivo"
        return motivo, None
    _exigir(motivo in ("alta", "queda", "acima_padrao", "abaixo_padrao"))
    _exigir((motivo != "alta" or b > a) and (motivo != "queda" or b < a))
    # O estimador não precisa do valor original ou da escala do item.
    anterior = Fraction(str(a))
    percentual = int(100 * (Fraction(str(b)) - anterior) / abs(anterior))
    return motivo, max(-100, min(percentual, 100))


def _impacto(atributos):
    """Política explícita do estudo, independente dos estimadores."""
    motivo, atributo = atributos
    if motivo in MOTIVOS["integridade"]:
        return motivo == "falhou" or atributo == "known"
    # A truncagem em direção a zero preserva exatamente o limite inclusivo de -70%.
    return motivo in ("ficou_zero", "mudou_sinal") or (atributo is not None and atributo <= -70)


def _categorias(motivo, atributo):
    return motivo, atributo // 20 if type(atributo) is int else atributo


def _bayes(treino, etapa, cauteloso, *, projeto=False):
    """Bayes ingênuo categórico. A suavização é de uma observação por categoria."""
    # Quatro qualidades ou onze faixas e uma categoria sem razão (duas no projeto).
    tamanhos = (len(MOTIVOS[etapa]), 4 if etapa == "integridade" else (13 if projeto else 12))
    totais = [0, 0]
    contagens = [Counter(), Counter()]
    for motivo, atributo, altas, normais in treino:
        for classe, quantidade in enumerate((altas, normais)):
            totais[classe] += quantidade
            for coluna, valor in enumerate(_categorias(motivo, atributo)):
                contagens[classe][coluna, valor] += quantidade

    def classificar(atributos):
        # O denominador da frequência de classe é o mesmo nas duas estimativas.
        pesos = totais.copy()
        for coluna, valor in enumerate(_categorias(*atributos)):
            for classe in (0, 1):
                pesos[classe] *= Fraction(contagens[classe][coluna, valor] + 1,
                                         totais[classe] + tamanhos[coluna])
        return pesos[0] >= (2 if cauteloso else 1) * pesos[1]

    return classificar


def _distancia(x, y):
    if type(x) is int and type(y) is int:
        return abs(x - y)
    return 0 if x == y else 20


def _vizinhos(treino, k):
    def classificar(atributos):
        motivo, atributo = atributos
        faixas = {}
        for outro, valor, altas, normais in treino:
            d = _distancia(motivo, outro) + _distancia(atributo, valor)
            grupo = faixas.setdefault(d, [0, 0])
            grupo[0] += altas
            grupo[1] += altas + normais
        votos, faltam = 0, k
        for d in sorted(faixas):
            altas, total = faixas[d]
            if total >= faltam:
                # Compartilhar os lugares restantes entre os empatados evita
                # depender da ordem do treino. Em empate final, manter normal.
                return 2 * (votos + Fraction(faltam * altas, total)) > k
            votos += altas
            faltam -= total
        raise ValueError("Treino insuficiente para a triagem.")

    return classificar


def _entradas(etapa, linhas, achados, *, historico=False, projeto=False):
    _exigir(type(achados) is list and len(achados) <= len(linhas))
    if historico:
        _exigir(len(achados) == len(linhas))
    indice = {linha[0]: linha for linha in linhas}
    anterior = ""
    for r in achados:
        _exigir(type(r) is dict and r.keys() == {"ref", "motivo"})
        ref, motivo = r["ref"], r["motivo"]
        _exigir(type(ref) is str and ref in indice and ref > anterior and type(motivo) is str)
        anterior = ref
        if historico and motivo == "sem_alerta":
            continue
        _exigir(motivo in MOTIVOS[etapa])
        yield ref, _atributos(etapa, indice[ref], motivo, projeto=projeto)


def _observacoes(etapa, linhas, achados, consulta, respostas, *, projeto):
    """Treino e previsão usam as mesmas evidências, inclusive as respostas da base."""
    _exigir(type(etapa) is str and etapa in MODELOS)
    validar(etapa, MODELOS[etapa][0], linhas, consulta=consulta)
    entradas = list(_entradas(etapa, linhas, achados, projeto=projeto))
    if etapa == "variacao" and consulta is not None:
        entradas.extend(_entradas(etapa, consulta, respostas, historico=True, projeto=projeto))
    else:
        _exigir(respostas is None)
    return entradas


def _validar_atributo(etapa, motivo, atributo):
    _exigir(type(motivo) is str and motivo in MOTIVOS[etapa])
    if etapa == "integridade":
        _exigir(type(atributo) is str and atributo in ("known", "missing", "failed", "fora"))
        _exigir(motivo != "saiu" or atributo != "fora")
        _exigir(motivo != "entrou" or atributo == "fora")
    elif motivo in ("ficou_zero", "deixou_zero", "mudou_sinal"):
        _exigir(type(atributo) is str and atributo in ("positivo", "negativo"))
    else:
        # Limites possíveis das regras limiar e robusto após a discretização.
        _exigir(type(atributo) is int and 10 <= abs(atributo) <= 100)
        _exigir(motivo != "alta" or atributo >= 50)
        _exigir(motivo != "queda" or atributo <= -50)


def validar_treino(etapa, treino):
    """Aceita somente grupos de atributos distintos em ordem canônica, sem IDs."""
    _exigir(type(etapa) is str and etapa in MODELOS and type(treino) is list and len(treino) <= 10000)
    altas = normais = 0
    anterior = None
    for grupo in treino:
        _exigir(type(grupo) is list and len(grupo) == 4)
        motivo, atributo, a, n = grupo
        _validar_atributo(etapa, motivo, atributo)
        chave = (motivo, atributo)
        _exigir(anterior is None or chave > anterior)
        anterior = chave
        _exigir(type(a) is int and type(n) is int and 0 <= a <= 10000 and 0 <= n <= 10000 and a + n > 0)
        altas += a
        normais += n
        _exigir(altas + normais <= 10000)
    return dict(altas=altas, normais=normais)


def validar_escolha(etapa, treino, escolha):
    """Uma etapa pode ser guardada mesmo sem exemplos suficientes para o modelo."""
    _exigir(type(escolha) is str and escolha in OPCOES)
    totais = validar_treino(etapa, treino)
    if not all(totais.values()):
        raise ValueError("O especialista precisa de exemplos de prioridade alta e normal.")
    if escolha.startswith("vizinhos:") and sum(totais.values()) < _k(escolha):
        raise ValueError("O especialista tem menos exemplos que o número de vizinhos.")
    return totais


def _k(escolha):
    return 3 if escolha == "vizinhos:k3" else 5


def exemplos(etapa, linhas, achados, altas, *, consulta=None, respostas=None):
    """Agrega somente achados desta etapa de uma conferência humana completa."""
    # As altas da rodada podem incluir outras etapas ou inclusões manuais.
    _exigir(type(altas) is set and len(altas) <= 10000 and all(
        type(ref) is str and re.fullmatch(r"r[0-9]{5}", ref) and "r00001" <= ref <= "r10000"
        for ref in altas))
    grupos = {}
    for ref, atributos in _observacoes(etapa, linhas, achados, consulta, respostas, projeto=True):
        votos = grupos.setdefault(atributos, [0, 0])
        votos[0 if ref in altas else 1] += 1
    treino = [[*chave, *grupos[chave]] for chave in sorted(grupos)]
    validar_treino(etapa, treino)
    return treino


def classificar(escolha, etapa, linhas, achados, *, consulta=None, respostas=None, treino=None):
    """Devolve uma sugestão por achado. Não cria, remove nem aprova achados."""
    _exigir(type(escolha) is str and escolha in METODOS)
    projeto = treino is not None
    entradas = _observacoes(etapa, linhas, achados, consulta, respostas, projeto=projeto)
    if treino is None:
        treino = _INTEGRIDADE if etapa == "integridade" else _VARIACAO
    else:
        validar_escolha(etapa, treino, escolha)
    if escolha == "regra:impacto":
        prever = _impacto
    elif escolha.startswith("bayes:"):
        prever = _bayes(treino, etapa, escolha == "bayes:cauteloso", projeto=projeto)
    else:
        prever = _vizinhos(treino, _k(escolha))

    # Os atributos são discretos. Reutilizar apenas dentro deste despacho.
    classes = {}
    resultado = []
    for ref, atributos in sorted(entradas):
        if atributos not in classes:
            classes[atributos] = "alta" if prever(atributos) else "normal"
        resultado.append(dict(ref=ref, prioridade=classes[atributos]))
    return resultado
