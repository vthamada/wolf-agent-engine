"""Entrada limitada a IDs e números. A exportação nunca altera o arquivo de origem."""

import csv
from decimal import Decimal
import io
import math
import os
from pathlib import Path, PureWindowsPath
import re
from tempfile import NamedTemporaryFile


def _caminho_csv(arquivo):
    caminho = Path(arquivo)
    if PureWindowsPath(arquivo).drive.startswith("\\\\") or caminho.suffix.lower() != ".csv":
        raise ValueError("Use um arquivo CSV em uma pasta local.")
    if any(p.is_symlink() or p.is_junction() for p in (caminho, *caminho.absolute().parents)):
        raise ValueError("Escolha uma pasta e um arquivo locais sem atalhos.")
    return caminho


def validar(linhas):
    if not isinstance(linhas, list) or not 1 <= len(linhas) <= 5000:
        raise ValueError("Use de 1 a 5.000 itens.")
    vistos = set()
    for linha in linhas:
        if not isinstance(linha, (list, tuple)) or len(linha) != 2:
            raise ValueError("Cada linha deve conter item e valor.")
        item, valor = linha
        if type(item) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", item):
            raise ValueError("Use IDs de até 64 caracteres, sem espaços ou fórmulas.")
        if item in vistos:
            raise ValueError("Há identificadores repetidos.")
        vistos.add(item)
        if valor is not None and not (
            type(valor) is int and -(2**63) <= valor < 2**63 or type(valor) is float and math.isfinite(valor)
        ):
            raise ValueError("Valor fora do intervalo suportado.")


def importar(arquivo):
    origem = _caminho_csv(arquivo)
    if not origem.is_file():
        raise ValueError("Escolha um arquivo CSV local.")
    with origem.open("rb") as src:
        bruto = src.read(1_000_001)
    if len(bruto) > 1_000_000:
        raise ValueError("O limite de entrada é 1 MB.")
    linhas = []
    try:
        texto = bruto.decode("utf-8-sig")
        separador = ";" if texto.partition("\n")[0].strip() == "item;valor" else ","
        leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=separador, strict=True)
        if next(leitor, None) != ["item", "valor"]:
            raise ValueError("Cabeçalho esperado: item,valor ou item;valor.")
        for partes in leitor:
            if len(partes) != 2 or len(linhas) >= 5000:
                raise ValueError("Confira as colunas e o limite de 5.000 itens.")
            item, campo = partes
            campo = campo.strip()
            valor = None
            if campo:
                if separador == ";":
                    campo = campo.replace(",", ".")
                if not re.fullmatch(r"-?[0-9]{1,19}(?:\.[0-9]{1,12})?", campo):
                    raise ValueError(f"Número inválido na linha {leitor.line_num}.")
                numero = Decimal(campo)
                valor = int(numero) if numero == numero.to_integral_value() else float(numero)
                if Decimal(str(valor)) != numero:
                    raise ValueError(f"Precisão não suportada na linha {leitor.line_num}.")
            linhas.append([item, valor])
    except (UnicodeError, csv.Error):
        raise ValueError("Confira a codificação UTF-8 e as aspas do arquivo.") from None
    validar(linhas)
    return linhas


def exportar(arquivo, missao):
    if missao["estado"] != "concluida" or missao["consolidacoes"] != 1:
        raise PermissionError("Aprove o relatório antes de exportar.")
    propostas = {p["item"]: p for p in missao["propostas"]}
    itens = missao["resultados"]
    validar([[r["item"], r["value"]] for r in itens])
    def gerar():
        yield ["item", "valor", "qualidade", "prioridade", "motivo"]
        for r in itens:
            p = propostas.get(r["item"], {})
            yield [r["item"], _decimal(r["value"]), r["quality"], p.get("prioridade", ""), p.get("motivo", "")]
    _publicar(arquivo, gerar())


def _decimal(valor):
    return "" if valor is None else format(Decimal(str(valor)), "f").replace(".", ",")


def exportar_analise(arquivo, revisao):
    if revisao["estado"] != "concluida":
        raise PermissionError("Aprove a revisão antes de exportar.")

    def gerar():
        extras = ["base", "valor_base"] if "base" in revisao else []
        perfis = revisao.get("perfis", {})
        triagem = any("triagem" in p for p in perfis.values())
        estados = {t["etapa"]: t["estado_triagem"] for t in revisao.get("tentativas", [])
                   if t.get("estado_triagem") is not None}
        colunas = ["prioridade_triagem", "modelo_triagem", "estado_triagem"] if triagem else []
        treinos = {t["etapa"]: t for t in revisao.get("tentativas", []) if "treino" in t}
        if treinos:
            colunas.extend(["treino", "resumo_treino"])
        humana = "conferencia" in revisao
        if humana:
            colunas.append("prioridade_humana")
        yield ["item", "etapa", "motivo", "qualidade_anterior", "valor_anterior", "qualidade_atual", "valor_atual",
               *extras, *colunas]
        for r in revisao["achados"]:
            origem = [r.get("base", ""), _decimal(r.get("valor_base"))] if extras else []
            sugestao = [r.get("prioridade", ""), perfis.get(r["etapa"], {}).get("triagem", ""),
                        estados.get(r["etapa"], "")] if triagem else []
            if treinos:
                tentativa = treinos.get(r["etapa"], {})
                sugestao.extend([tentativa.get("treino", ""), tentativa.get("resumo_treino", "")])
            if humana:
                sugestao.append(r["prioridade_humana"])
            yield [r["item"], r["etapa"], r["motivo"], r["qualidade_antes"], _decimal(r["antes"]),
                   r["qualidade_depois"], _decimal(r["depois"]), *origem, *sugestao]

    _publicar(arquivo, gerar())


def _publicar(arquivo, linhas):
    destino = _caminho_csv(arquivo)
    if destino.exists():
        raise FileExistsError()
    # Só publicar o nome definitivo depois do fechamento. A operação de
    # publicação também recusa um destino criado durante a escrita.
    saida = NamedTemporaryFile("w", dir=destino.parent, prefix=".wolf-", suffix=".tmp",
                              newline="", encoding="utf-8-sig", delete=False)
    try:
        with saida:
            w = csv.writer(saida, delimiter=";")
            w.writerows(linhas)
            saida.flush()
            os.fsync(saida.fileno())
        if os.name == "nt":
            os.rename(saida.name, destino)
        else:
            os.link(saida.name, destino)
    finally:
        Path(saida.name).unlink(missing_ok=True)
