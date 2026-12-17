"""Piloto local de provedores. Somente sonda individual explícita pode abrir o cliente externo."""

import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wolf_engine import WorkerBusy
from apps.cli.cli import _Parser, _UsoInvalido, _caminho, _senha
from packages.orchestration.fila import Fila
from packages.providers.ia import ErroIA, Homologacao


def _janela(raiz, org, projeto):
    import tkinter as tk
    from apps.desktop import painel_ia
    from apps.desktop.janela import Janela, MENTA, TINTA

    root = tk.Tk()
    root.title("WOLF · Homologação de provedores")
    app = Janela(root, raiz, org, projeto)
    botao = tk.Button(app.equipes.master, text="Provedores e custos", bg=TINTA, fg=MENTA,
                      font=("Segoe UI", 10, "bold"), cursor="hand2", bd=0, padx=8,
                      command=lambda: painel_ia.abrir(app))
    botao.pack(side="right")
    if app.permite("ler"):
        root.after_idle(botao.invoke)
    root.mainloop()


def _executar(a):
    if a.acao == "janela":
        _janela(a.pasta, a.organizacao, a.projeto)
        return
    if a.acao == "franquia":
        from packages.providers.assinaturas import exigir_franquia
        return exigir_franquia()
    if a.acao == "clientes":
        from packages.providers.assinaturas import diagnosticar
        return diagnosticar()
    f = Fila(a.pasta, a.organizacao, a.projeto, existente=a.acao != "preparar")
    if a.usuario:
        f.entrar(a.usuario, _senha("Senha de acesso ao projeto"))
    h = Homologacao(f)
    if a.acao == "preparar":
        if f.times():
            raise ErroIA("Use o painel para editar uma equipe existente.")
        local = {k: dict(provedor="local", modelo=m, alternativa=None, timeout=15)
                 for k, m in (("integridade", "cobertura"), ("variacao", "robusto"))}
        f.configurar_time(a.equipe, local, 2)
        return h.salvar(a.equipe, 1, 0, 0, dict(integridade=dict(provedor="claude-code", teto=1),
                                               variacao=dict(provedor="antigravity", teto=1)), topo=0)
    if a.acao == "painel":
        return h.painel(a.equipe)
    if a.acao == "dialogo":
        return h.dialogo(a.equipe, a.revisao)
    if a.acao == "cooperar":
        return h.cooperar(a.equipe, a.versao, a.revisao, a.agente)
    if a.acao == "historico":
        return h.historico(a.equipe)
    if a.acao == "consumo":
        return h.consumo(a.equipe)
    if a.acao == "limitar":
        return h.limitar(a.equipe, a.versao, a.revisao, a.politica, a.total, a.integridade, a.variacao)
    if a.acao == "conciliar":
        return h.conciliar(a.equipe, a.pedido)
    if a.acao == "provar-codex":
        if not a.confirmar_turno:
            raise ErroIA("Exige confirmação expressa de um turno da assinatura.")
        return h.provar_codex(a.equipe, a.versao, a.revisao, a.agente, a.pedido, politica=a.politica)
    return h.simular(a.equipe, a.versao, a.revisao, a.agente, a.pedido)


def main(argv):
    p = _Parser(prog="homologar", description=__doc__)
    p.add_argument("--pasta", type=_caminho, required=True, help="Raiz exclusiva do piloto em disco local.")
    p.add_argument("--organizacao", default="local")
    p.add_argument("--projeto", default="piloto")
    p.add_argument("--equipe", default="piloto")
    p.add_argument("--usuario", help="Conta local do WOLF, para projeto protegido.")
    sub = p.add_subparsers(dest="acao", required=True)
    sub.add_parser("janela", help="Abrir o painel de configuração e simulação.")
    sub.add_parser("preparar", help="Publicar a primeira equipe de exemplo com um turno por agente e API bloqueada.")
    sub.add_parser("painel", help="Ver limites e saldos do piloto.")
    d = sub.add_parser("dialogo", help="Conferir o encaminhamento entre especialistas simulados.")
    d.add_argument("--revisao", type=int)
    dupla = sub.add_parser("cooperar", help="Executar uma etapa local da simulação em dupla.")
    dupla.add_argument("agente", choices=("integridade", "variacao"))
    dupla.add_argument("--versao", type=int, required=True)
    dupla.add_argument("--revisao", type=int, required=True)
    sub.add_parser("historico", help="Conferir até cem provas da equipe, com as incertas primeiro.")
    sub.add_parser("consumo", help="Conferir as provas reais de todo o projeto, sem acessar contas.")
    limites = sub.add_parser("limitar", help="Definir limites acumulados de turnos reais. Zero bloqueia.")
    for campo in ("versao", "revisao", "politica", "total", "integridade", "variacao"):
        limites.add_argument("--" + campo, required=True, type=int)
    sub.add_parser("franquia", help="Verificar a disponibilidade pelo Codex local, sem inferência.")
    sub.add_parser("clientes", help="Consultar os clientes oficiais sem iniciar turnos de IA.")
    c = sub.add_parser("conciliar", help="Encerrar a reserva incerta consumindo o teto reservado, sem reenvio.")
    c.add_argument("pedido")
    for nome in ("simular", "provar-codex"):
        s = sub.add_parser(nome)
        s.add_argument("agente", choices=("integridade", "variacao"))
        s.add_argument("pedido", help="32 dígitos hexadecimais minúsculos, sem hífens.")
        s.add_argument("--versao", type=int, required=True)
        s.add_argument("--revisao", type=int, required=True)
        if nome == "provar-codex":
            s.add_argument("--politica", type=int, required=True, help="Identificador atual em externo.politica.")
            s.add_argument("--confirmar-turno", action="store_true",
                           help="Usar um turno da franquia pessoal no Codex oficial para a sonda fixa.")
    try:
        saida = _executar(p.parse_args(argv))
        if saida is not None:
            print(json.dumps(saida, allow_nan=False))
        return 0
    except ErroIA as erro:
        print(str(erro), file=sys.stderr)
    except (_UsoInvalido, ValueError, OSError, WorkerBusy, RuntimeError, sqlite3.Error, KeyboardInterrupt):
        print("Operação indisponível. Confira acesso, versão, franquia e reservas no histórico.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
