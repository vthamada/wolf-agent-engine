"""WOLF • Prova integrada de missões, sem rede, contas, efeitos comerciais ou daemon."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from extensions.local.catalogo import propostas
from packages.missions.adaptadores import ADAPTADORES
from packages.missions.cenarios import carregar, simular
from packages.missions.fluxo import MODOS, Plano
from packages.missions.painel import painel


def comparar():
    """Alterna modos na mesma fixture. A validação fica fora do tempo medido."""
    job = carregar()
    casos = [(modo, a) for modo in MODOS for a in ADAPTADORES]
    resultados = []
    for rodada in range(3):
        for modo, a in casos:
            plano = Plano(adaptador=a, modo=modo, omitir="i06")
            with TemporaryDirectory(prefix="wolf-medida-") as tmp:
                inicio = time.perf_counter()
                s = simular(Path(tmp), job, plano)
                tempo = (time.perf_counter() - inicio) * 1000
            corretos = [{"item": k, "quality": "known" if v is not None else "missing", "value": v}
                        for k, v in job.items]
            if (s["estado"] != "concluida" or s["resultados"] != corretos or s["leituras"] != 11
                    or s["omitidos"] != ["i06"] or s["consolidacoes"] != 1
                    or s["chamadas"] != int(modo != "deterministico")
                    or s["repetidos"] != (11 if a == "eventos" else 0)
                    or s["mensagens"] != (2 if modo == "delegado" else 0)):
                raise RuntimeError("divergência na comparação")
            resultados.append(dict(modo=modo, adaptador=a, rodada=rodada + 1, ms=round(tempo, 2),
                                   **{k: s[k] for k in ("leituras", "chamadas", "mensagens",
                                                       "repetidos", "intervencoes")}))
        casos = casos[2:] + casos[:2]
    return dict(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, rodadas=resultados)


def escolher(s):
    print(f"\nt={s['agora']}  {s['estado']}  |  responsável {s['dono']}  |  "
          f"{len(s['resultados'])} confirmações  |  {s['leituras']} leituras")
    if s["proximo"] is not None:
        print(f"HTTP 429. Próxima consulta permitida em t={s['proximo']}.")
    if s["estado"] == "autorizacao":
        print("Permitir somente read_item na versão 1 da consulta sintética.")
    if s["estado"] == "aprovacao":
        print(f"Validade até t={s['validade']} (exclusivo). Aprovar apenas o relatório local.")
        print(json.dumps(s["resultados"], ensure_ascii=False))
    opcoes = [*s["acoes"], "sair"]
    while True:
        try:
            resposta = input(" / ".join(opcoes) + " > ").strip().lower()
        except EOFError:
            return "sair"
        if resposta in opcoes:
            return resposta


def executar(job, plano, perfil, operador=None):
    with TemporaryDirectory(prefix="wolf-missao-") as tmp:
        s = simular(Path(tmp), job, plano, operador=operador)
    s.pop("pedido")
    s["perfil"] = perfil
    s["propostas"] = propostas(s["resultados"], perfil) if s["estado"] == "concluida" else []
    return s


def demonstrar():
    casos = (
        ("Retomada", "alpha", "transitoria", Plano(adaptador="eventos", omitir="i06"), "qualidade"),
        ("Delegação", "alpha", "permanente", Plano(modo="delegado", alternativa="direto",
                                                    falha="tardia", omitir="i05"), "disponibilidade"),
        ("Isolamento", "beta", "nenhuma", Plano(organizacao="org-b"), "qualidade"),
        ("Revisão pendente", "alpha", "transitoria", Plano(modo="central", falha="quota"), "qualidade"),
    )
    return [(titulo, executar(carregar(projeto, erro), plano, perfil))
            for titulo, projeto, erro, plano, perfil in casos]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    acao = p.add_mutually_exclusive_group()
    acao.add_argument("--interativo", action="store_true", help="supervisionar uma missão a cada passo")
    acao.add_argument("--painel", type=Path, help="gerar HTML offline com quatro cenários fixos em arquivo novo")
    acao.add_argument("--comparar", action="store_true", help="comparar seis combinações em três rodadas")
    p.add_argument("--projeto", choices=("alpha", "beta"), default="alpha")
    p.add_argument("--fonte", choices=("transitoria", "permanente", "nenhuma"), default="transitoria")
    p.add_argument("--adaptador", choices=ADAPTADORES, default="direto")
    p.add_argument("--modo", choices=MODOS, default="deterministico")
    p.add_argument("--provedor", choices=ADAPTADORES, default="eventos")
    p.add_argument("--alternativa", choices=ADAPTADORES)
    p.add_argument("--limite", type=int, choices=(0, 1, 2), default=2)
    p.add_argument("--falha", choices=("tardia", "quota", "timeout", "invalida"))
    p.add_argument("--perfil", choices=("qualidade", "disponibilidade"), default="qualidade")
    p.add_argument("--omitir", help="retirar um ID do rascunho para testar a revisão")
    args = p.parse_args()
    if args.comparar or args.painel:
        if any(arg.startswith("--") and arg.split("=")[0] not in ("--comparar", "--painel") for arg in sys.argv[1:]):
            p.error("a comparação e o painel usam cenários fixos")
        if args.comparar:
            print(json.dumps(comparar(), ensure_ascii=False))
        else:
            if args.painel.suffix.lower() != ".html":
                p.error("escolha um novo arquivo .html")
            html = painel(demonstrar())
            with args.painel.open("x", encoding="utf-8") as arquivo:
                arquivo.write(html)
            print("Painel local gerado com quatro missões sintéticas.")
        return

    if args.modo == "deterministico" and (args.alternativa or args.falha or args.limite != 2):
        p.error("configuração de revisão simulada exige --modo central ou delegado")
    plano = Plano(adaptador=args.adaptador, modo=args.modo, provedor=args.provedor,
                  alternativa=args.alternativa, limite=args.limite, omitir=args.omitir, falha=args.falha)
    try:
        saida = executar(carregar(args.projeto, args.fonte), plano, args.perfil,
                         escolher if args.interativo else None)
    except (PermissionError, ValueError) as erro:
        p.error(str(erro))
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0 if saida["estado"] == "concluida" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError:
        sys.exit("Falha de arquivo. Use um diretório temporário e um nome ainda livre.")
