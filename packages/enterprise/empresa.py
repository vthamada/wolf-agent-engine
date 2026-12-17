"""Controlador empresarial local. Uma instância por sessão, sem autoridade fornecida pelo pedido."""
import argparse
import getpass
import json
from pathlib import Path
import sys

from packages.security import acesso, governanca
from packages.memory import biblioteca
from packages.orchestration import entregas
from packages.evolution import evolution
from packages.agents.equipes import Equipes
from packages.orchestration.fila import Fila


_REGRAS = {
    "evolution": {
        "operador": ("aprender", "diagnosticar"),
        "auditor": ("avaliar", "monitorar"),
        "supervisor": ("configurar", "aprovar", "rejeitar", "reverter", "esquecer"),
    },
    "biblioteca": {
        "operador": ("propor", "editar", "executar"),
        "auditor": ("testar", "exportar"),
        "supervisor": ("aprovar", "rejeitar", "instalar", "desativar", "reverter"),
    },
    "equipe": {
        "gestor": ("criar",),
        "supervisor": ("decidir", "cancelar", "liberar", "conciliar", "conciliar_consulta"),
        "operador": ("mensagem", "atribuir", "iniciar", "responder", "corrigir", "consolidar",
                     "consultar", "iniciar_consulta", "responder_consulta"),
        "auditor": ("auditar",),
    },
}


def _exigir(ok):
    if not ok:
        raise PermissionError("Identidade, autorização ou atribuição indisponível.")


class Empresa:
    def __init__(self, raiz, organizacao, projeto, *, criar=False):
        self.fila = Fila(raiz, organizacao, projeto, existente=not criar)

    def executar(self, area, pedido):
        if area == "conversas":
            return entregas.executar(self.fila, pedido)
        if area == "piloto":
            return governanca.executar(self.fila, pedido)
        _exigir(type(area) is str and area in _REGRAS and type(pedido) is dict)
        acao = pedido.get("acao")
        permitidas = _REGRAS[area]
        _exigir(type(acao) is str and (acao == "estado" or any(acao in lista for lista in permitidas.values())))
        # A trava do projeto abrange a revalidação da sessão, a atribuição e o envio local.
        with self.fila._conexao("ler", "empresa_" + area + "_" + acao) as db:
            _exigir(acesso.protegido(db) and self.fila._sessao is not None)
            sessao = self.fila._sessao
            nome, papel = sessao.nome, sessao.papel
            _exigir(acao == "estado" or acao in permitidas.get(papel, ()))
            pasta = self.fila.pasta
            escopo = self.fila.escopo
            if area == "equipe":
                equipe = Equipes(pasta, *escopo)
                vinculos = entregas.Vinculos(self.fila, db)
                if acao == "criar":
                    aprovador = pedido.get("aprovador")
                    ativos = dict(db.execute("SELECT nome,papel FROM operadores WHERE ativo=1"))
                    _exigir(ativos.get(aprovador) == "supervisor" and ativos.get(pedido.get("auditor")) == "auditor"
                            and ativos.get(pedido.get("coordenador")) == "operador"
                            and type(pedido.get("especialistas")) is list
                            and all(ativos.get(x) == "operador" for x in pedido["especialistas"]))
                    dados = {k: v for k, v in pedido.items() if k != "aprovador"}
                    r = equipe.executar(dados, ator=aprovador, papel="operador", vinculos=vinculos)
                    # A criação é auditada no índice como gesto do solicitante.
                    return {k: r[k] for k in ("estado", "versao", "repetido")}
                _exigir(papel != "gestor")
                funcao = {"supervisor": "operador", "auditor": "auditor", "operador": "participante"}[papel]
                return equipe.executar(pedido, ator=nome, papel=funcao, vinculos=vinculos)
            if area == "evolution":
                # No projeto protegido, publicar sempre requer uma decisão independente.
                _exigir(not pedido.get("automatico"))
                r = evolution.executar(pasta, pedido, escopo=(*escopo, "equipe", "analista"),
                                      supervisor=papel == "supervisor")
                r["acoes"] = [a for a in r["acoes"] if a in permitidas.get(papel, ())]
                return r
            r = biblioteca.executar(pasta, pedido, escopo=escopo, supervisor=papel == "supervisor", ator=nome)
            for i in r.get("itens", []):
                i["acoes"] = [a for a in i["acoes"] if a in permitidas.get(papel, ())]
            return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("organizacao")
    parser.add_argument("projeto")
    parser.add_argument("usuario")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("iniciar")
    novo = sub.add_parser("cadastrar")
    novo.add_argument("nome")
    novo.add_argument("papel", choices=acesso.PAPEIS)
    sub.add_parser("suspender").add_argument("nome")
    sub.add_parser("auditoria")
    aplicar = sub.add_parser("executar")
    aplicar.add_argument("area", choices=[*_REGRAS, "piloto"])
    aplicar.add_argument("pedido", type=Path)
    a = parser.parse_args()
    if not sys.stdin.isatty():
        parser.error("Use terminal interativo com senha oculta.")
    empresa = Empresa(a.raiz, a.organizacao, a.projeto, criar=a.comando == "iniciar")
    f = empresa.fila
    try:
        if a.comando == "iniciar":
            f.proteger(a.usuario, getpass.getpass("Senha inicial do gestor: "))
            return
        f.entrar(a.usuario, getpass.getpass("Senha: "))
        if a.comando == "cadastrar":
            f.operador("criar", a.nome, a.papel, getpass.getpass("Senha inicial da conta: "))
        elif a.comando == "suspender":
            f.operador("suspender", a.nome)
        elif a.comando == "auditoria":
            print(json.dumps(f.auditoria(), ensure_ascii=False, indent=2))
        else:
            _exigir(a.pedido.is_file() and not a.pedido.is_symlink() and a.pedido.stat().st_size <= 65536)
            from packages.providers.assinaturas import _unicos
            r = empresa.executar(a.area, json.loads(a.pedido.read_bytes(), object_pairs_hook=_unicos))
            if a.area == "piloto":
                print(json.dumps(r, ensure_ascii=False))
                return
            print(json.dumps({k: r[k] for k in ("estado", "versao", "repetido", "nivel", "ativa", "acoes",
                                                  "resultado", "turnos", "ausentes") if k in r}, ensure_ascii=False))
    except (ValueError, PermissionError, KeyError, TypeError, OSError):
        parser.error("Operação recusada. Confira a sessão, o escopo, o pedido e a versão.")
    finally:
        f.sair()


if __name__ == "__main__":
    main()
