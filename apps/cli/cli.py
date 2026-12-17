"""Terminal local. Uma invocação processa um comando e emite um valor JSON."""

import argparse
import getpass
import json
from pathlib import Path, PureWindowsPath
import sqlite3
import sys
import warnings

from wolf_engine import WorkerBusy
from packages.security.acesso import PAPEIS
from packages.orchestration.conferencia import ACOES
from packages.orchestration.fila import Fila
from extensions.local.triagem import METODOS


class _UsoInvalido(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, add_help=False, allow_abbrev=False, **kwargs)
        self.add_argument("-h", "--help", "--ajuda", action="help", help="Mostrar esta ajuda.")

    def error(self, message):
        # O argparse pode incluir o argumento recebido e caminhos na mensagem.
        raise _UsoInvalido

    def print_help(self, file=None):
        print(json.dumps({"ajuda": self.format_help()}), file=file)


def _caminho(valor):
    if not valor.strip() or PureWindowsPath(valor).drive.startswith("\\\\") or "\x00" in valor:
        raise _UsoInvalido
    return Path(valor)


def _parser():
    raiz = _Parser(prog="wolf.py", description="Controle de missões locais com dados sintéticos.")
    raiz.add_argument("--pasta", required=True, type=_caminho, help="Pasta de estado local do ensaio.")
    raiz.add_argument("--organizacao", default="local")
    raiz.add_argument("--projeto", default="alpha")
    raiz.add_argument("--usuario", help="Conta do projeto. A senha será solicitada em separado.")
    comandos = raiz.add_subparsers(dest="comando", required=True, title="Comandos")
    comandos.add_parser("proteger", help="Ativar proteção e criar o primeiro gestor.").add_argument("nome")
    comandos.add_parser("operadores", help="Consultar os acessos do projeto.")
    comandos.add_parser("auditoria", help="Conferir os cem registros mais recentes.")
    comandos.add_parser("equipes", help="Listar versões vigentes de equipes de análise.")
    comandos.add_parser("treinos", help="Ver origens e contagens dos treinos aprovados neste projeto.")
    treinar = comandos.add_parser("treinar", help="Congelar os exemplos de uma rodada aprovada. "
                                 "Guarde uma cópia antes. Exige WOLF 0.12 ou posterior.")
    treinar.add_argument("anterior")
    treinar.add_argument("atual")
    treinar.add_argument("--rodada", type=int, required=True, action="append")
    treinar.add_argument("--pedido", required=True, action="append", help="Resumo da rodada aprovada.")
    comandos.add_parser("consumo", help="Conferir reservas e resultados por equipe, agente, provedor e regra.")
    conferir = comandos.add_parser("conferir-tentativa", help="Validar uma reserva ou recibo nesta rodada.")
    conferir.add_argument("anterior")
    conferir.add_argument("atual")
    conferir.add_argument("--rodada", type=int, required=True)
    conferir.add_argument("--codigo", required=True, action="append", help="Identificador completo de 64 caracteres.")
    fila_triagem = comandos.add_parser("triagem", help="Consultar todos os achados em ordem de prioridade.")
    fila_triagem.add_argument("anterior")
    fila_triagem.add_argument("atual")
    fila_triagem.add_argument("--rodada", type=int)
    avaliar = comandos.add_parser("avaliar-triagem", help="Comparar métodos com uma conferência aprovada.")
    avaliar.add_argument("anterior")
    avaliar.add_argument("atual")
    avaliar.add_argument("--rodada", type=int, required=True)
    avaliar.add_argument("--limite", type=int, default=10, help="Quantos achados examinar no início da fila.")
    cobertura = comandos.add_parser("cobertura", help="Conferir mudanças, inclusive as que ficaram sem alerta.")
    cobertura.add_argument("anterior")
    cobertura.add_argument("atual")
    cobertura.add_argument("rodada", type=int)
    cobertura.add_argument("--pedido", action="append", help="Identificador da rodada observada.")
    comparar = comandos.add_parser("comparar-rodadas", help="Confrontar duas rodadas consolidadas do mesmo par.")
    comparar.add_argument("anterior")
    comparar.add_argument("atual")
    comparar.add_argument("referencia", type=int, help="Número da rodada aprovada de referência.")
    comparar.add_argument("candidata", type=int, help="Número da rodada posterior a conferir.")
    comparar.add_argument("--pedido-referencia")
    comparar.add_argument("--pedido-candidata")
    time = comandos.add_parser("publicar-equipe", help="A primeira equipe torna o catálogo obrigatório. "
                               "Publicar com triagem exige WOLF 0.8. Guarde uma cópia antes da atualização.")
    time.add_argument("nome")
    time.add_argument("--versao", type=int, required=True, help="Base observada. Use 0 para criar.")
    time.add_argument("--teto", type=int, choices=(2, 3, 4), required=True)
    for etapa in ("integridade", "variacao"):
        time.add_argument("--" + etapa, nargs=4, required=True, metavar=("PROVEDOR", "MODELO", "RESERVA", "PRAZO"),
                          help="local, processo ou acp. Use nenhuma para dispensar reserva. Prazo em segundos. "
                               "Hermes só está disponível no laboratório separado.")
        time.add_argument("--triagem-" + etapa, choices=METODOS, action="append",
                          help="Método local opcional. Sem esta escolha a etapa fica sem triagem.")
        time.add_argument("--treino-" + etapa, type=int, action="append",
                          help="Número do treino local para Bayes ou Vizinhos. Omita para usar o padrão.")
    conta = comandos.add_parser("operador", help="Gerir uma conta ou trocar a própria senha.")
    conta.add_argument("acao", choices=("criar", "senha", "suspender", "reativar"))
    conta.add_argument("nome")
    conta.add_argument("--papel", choices=PAPEIS)
    comandos.add_parser("copiar-cifrada", help="Salvar arquivo .wolf no Windows.").add_argument("destino", type=_caminho)
    comandos.add_parser("restaurar-cifrada", help="Abrir arquivo .wolf no Windows.").add_argument("origem", type=_caminho)
    comandos.add_parser("listar", help="Mostrar a fila deste projeto por prioridade.")
    comandos.add_parser("revisoes", help="Listar as rodadas de análise do projeto, com as pendentes primeiro.")
    comandos.add_parser("rodada", help="Avançar uma etapa de cada missão já autorizada e pronta.")
    comandos.add_parser("planejar-lote", help="Consultar pedidos e missões disponíveis para seleção.")
    lote = comandos.add_parser("executar-lote", help="Avançar as missões escolhidas até as decisões humanas.")
    lote.add_argument("--missao", nargs=2, action="append", required=True, metavar=("CODIGO", "PEDIDO"),
                      help="Repita para cada missão autorizada, até cem.")
    lote.add_argument("--espera", type=int, action="append",
                      help="Total de segundos de espera em primeiro plano, de 0 (padrão) a 300.")
    comandos.add_parser("cotas", help="Consultar os limites da fonte sintética compartilhada.")
    copia = comandos.add_parser("copiar", help="Salvar o projeto em uma nova pasta local.")
    copia.add_argument("destino", type=_caminho)
    recuperar = comandos.add_parser("restaurar", help="Recuperar uma cópia em uma nova raiz de dados.")
    recuperar.add_argument("origem", type=_caminho)

    def missao(nome, ajuda):
        sub = comandos.add_parser(nome, help=ajuda, description=ajuda)
        sub.add_argument("codigo")
        return sub

    nova = missao("nova", "Criar um exemplo com provedor opcional simulado.")
    nova.add_argument("--fonte", choices=("nenhuma", "transitoria", "permanente"), default="transitoria")
    nova.add_argument("--modo", choices=("deterministico", "central", "delegado"), default="deterministico")
    nova.add_argument("--adaptador", choices=("direto", "eventos"), default="direto")
    nova.add_argument("--provedor", choices=("direto", "eventos"), default="direto")
    nova.add_argument("--alternativa", choices=("direto", "eventos"))
    nova.add_argument("--falha", choices=("quota", "timeout", "invalida", "tardia"))
    nova.add_argument("--teto", type=int, choices=range(4), default=3, help="Unidades da revisão simulada.")
    nova.add_argument("--agente", action="append", nargs=3, metavar=("NOME", "PROVEDOR", "MODELO"),
                      help="Configurar um agente da equipe. Repita para cada nome.")
    importar = missao("importar", "Criar uma missão de coleta direta a partir de CSV sintético.")
    importar.add_argument("arquivo", type=_caminho)
    for sub in (nova, importar):
        sub.add_argument("--prioridade", type=int, choices=(1, 2, 3), default=2)
        sub.add_argument("--depende", help="Código de uma missão anterior do mesmo projeto.")
        sub.add_argument("--perfil", choices=("qualidade", "disponibilidade"), default="qualidade")
        sub.add_argument("--duracao", type=int, default=7 * 86400, help="Prazo em segundos após a criação.")

    missao("ver", "Consultar o estado, o pedido atual, as ações permitidas e os recibos.")
    consulta = missao("mcp", "Oferecer consulta MCP por stdio a um exemplo do projeto aberto.")
    consulta.add_argument("--pedido", required=True, action="append", help="Pedido atual da missão.")
    missao("coleta", "Conferir reservas, leituras observadas, prazos e resultados por tentativa.")
    leitura = missao("recuperar-leitura", "Confirmar a leitura observada e atestada pela cota sem reenviar.")
    leitura.add_argument("--pedido", required=True, action="append")
    leitura.add_argument("--comprovante", required=True, action="append")
    comparar = comandos.add_parser("comparar", help="Comparar dois relatórios aprovados neste projeto.")
    comparar.add_argument("anterior")
    comparar.add_argument("atual")
    bases = comandos.add_parser("bases", help="Listar possíveis bases de comparação para uma revisão em equipe.")
    bases.add_argument("anterior")
    bases.add_argument("atual")
    analise = comandos.add_parser("analise", help="Rever dois relatórios aprovados com especialistas locais.",
                                  description="Sem ação, consulta a rodada. Em estado executando, aguarde e consulte "
                                              "novamente. Use resolver somente para uma reserva incerta.")
    analise.add_argument("anterior")
    analise.add_argument("atual")
    analise.add_argument("acao", nargs="?", choices=("criar", "passo", "processar", "cancelar",
                                                     "aprovar", "renovar", "reiniciar", "exportar",
                                                     "incluir", "incluir-lote", "retirar", "resolver",
                                                     "redirecionar", *ACOES))
    analise.add_argument("--etapa", choices=("integridade", "variacao"), action="append",
                         help="Em redirecionar, use a alternativa já publicada para este especialista. "
                              "A primeira troca requer WOLF 0.18 ou posterior. Guarde uma cópia antes de trocar.")
    analise.add_argument("--equipe", help="Equipe publicada neste projeto. A primeira reserva no WOLF 0.13 "
                         "exige a versão 0.13 ou posterior. Guarde uma cópia antes de processar.")
    analise.add_argument("--versao", type=int, help="Versão observada da equipe.")
    analise.add_argument("--base", help="Relatório aprovado para conferir valores recuperados.")
    analise.add_argument("--item", action="append", help="ID da mudança. Repita para marcar ou incluir-lote (até cem). "
                         "A primeira marca exige WOLF 0.9 e conferência de todos os achados para aprovar.")
    analise.add_argument("--integridade", nargs=2, metavar=("EXECUCAO", "REGRA"),
                         help="local ou processo, cobertura ou cadastro.")
    analise.add_argument("--variacao", nargs=2, metavar=("EXECUCAO", "REGRA"),
                         help="local ou processo, limiar ou robusto.")
    analise.add_argument("--pedido", action="append")
    analise.add_argument("--rodada", type=int, action="append",
                         help="Consultar ou exportar uma rodada específica. Obrigatória para redirecionar.")
    analise.add_argument("--destino", type=_caminho, help="Arquivo de saída para exportar.")
    agir = missao("agir", "Aplicar uma ação disponível na revisão exibida.")
    agir.add_argument("acao", choices=("autorizar", "avancar", "pausar", "retomar", "transferir",
                                       "cancelar", "renovar", "aprovar", "expirar", "reconciliar",
                                       "reconciliar_cota"))
    processar = missao("processar", "Avançar até uma espera ou decisão humana.")
    for sub in (agir, processar):
        sub.add_argument("--pedido", required=True, action="append", help="Campo pedido da missão exibida.")
    equipe = missao("equipe", "Consultar ou movimentar uma revisão de exemplo já aprovado.")
    equipe.add_argument("acao", nargs="?", choices=("concluir", "transferir", "cancelar"))
    equipe.add_argument("etapa", nargs="?", choices=("falhas", "ausencias", "consolidacao"))
    equipe.add_argument("--pedido", action="append", help="Campo pedido da etapa da equipe.")
    equipe.add_argument("--destino", choices=("tecnico", "cadastro", "reserva"))
    missao("exportar", "Salvar uma missão aprovada em CSV novo.").add_argument("arquivo", type=_caminho)
    return raiz


def _senha(rotulo, confirmar=False):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            senha = getpass.getpass(rotulo + " > ")
            if confirmar and senha != getpass.getpass("Repita a senha > "):
                raise ValueError("Confirmação divergente.")
            return senha
        except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
            raise PermissionError("É necessário um terminal interativo.") from None


def _executar(args):
    comando = args.comando
    if args.usuario is not None and comando in ("proteger", "restaurar", "restaurar-cifrada", "mcp"):
        raise _UsoInvalido
    if comando == "operador" and ((args.acao == "criar") != bool(args.papel)):
        raise _UsoInvalido
    if comando == "equipe":
        if (bool(args.acao) != bool(args.etapa) or bool(args.acao) != bool(args.pedido)
                or (args.acao == "transferir") != bool(args.destino)):
            raise _UsoInvalido
    if getattr(args, "pedido", None) and len(args.pedido) != 1:
        raise _UsoInvalido

    if comando == "restaurar-cifrada":
        from packages.security.cofre import restaurar_cifrada
        return restaurar_cifrada(args.origem, args.pasta, args.organizacao, args.projeto, _senha("Senha da cópia"))
    if comando == "restaurar":
        from packages.memory.copia import restaurar
        return restaurar(args.origem, args.pasta, args.organizacao, args.projeto)
    if comando == "mcp":
        from integrations.mcp.consulta_mcp import executar
        fila = Fila(args.pasta, args.organizacao, args.projeto, existente=True)
        return executar(fila, args.codigo, args.pedido[0])
    fila = Fila(args.pasta, args.organizacao, args.projeto)
    if args.usuario is not None:
        fila.entrar(args.usuario, _senha("Senha de acesso"))
    elif fila.identidade()["protegido"]:
        raise PermissionError("Informe o usuário.")
    if comando == "proteger":
        fila.proteger(args.nome, _senha("Senha do gestor", True))
        return {"protegido": True}
    if comando == "operadores":
        return fila.operadores()
    if comando == "auditoria":
        return fila.auditoria()
    if comando == "equipes":
        return fila.times()
    if comando == "treinos":
        return fila.treinos()
    if comando == "treinar":
        if len(args.rodada) != 1 or len(args.pedido) != 1:
            raise _UsoInvalido
        return fila.treinar(args.anterior, args.atual, args.rodada[0], pedido=args.pedido[0])
    if comando == "consumo":
        from packages.agents.roteamento import consumo
        return consumo(fila.revisoes())
    if comando == "triagem":
        from packages.orchestration.prioridades import resumir
        return resumir(fila.analise(args.anterior, args.atual, rodada=args.rodada))
    if comando == "avaliar-triagem":
        return fila.avaliar_triagem(args.anterior, args.atual, args.rodada, limite=args.limite)
    if comando == "cobertura":
        return fila.cobertura(args.anterior, args.atual, args.rodada,
                              pedido=args.pedido[0] if args.pedido else None)
    if comando == "comparar-rodadas":
        return fila.comparar_rodadas(args.anterior, args.atual, args.referencia, args.candidata,
                                     pedido_referencia=args.pedido_referencia,
                                     pedido_candidata=args.pedido_candidata)
    if comando == "publicar-equipe":
        perfis = {}
        for etapa in ("integridade", "variacao"):
            provedor, modelo, alternativa, prazo = getattr(args, etapa)
            perfis[etapa] = dict(provedor=provedor, modelo=modelo, timeout=int(prazo),
                                 alternativa=None if alternativa == "nenhuma" else alternativa)
            escolha = getattr(args, "triagem_" + etapa)
            if escolha:
                if len(escolha) != 1:
                    raise _UsoInvalido
                perfis[etapa]["triagem"] = escolha[0]
            treino = getattr(args, "treino_" + etapa)
            if treino:
                if len(treino) != 1:
                    raise _UsoInvalido
                perfis[etapa]["treino"] = treino[0]
        return fila.configurar_time(args.nome, perfis, args.teto, args.versao)
    if comando == "operador":
        nova = _senha("Nova senha", True) if args.acao in ("criar", "senha") else None
        fila.operador(args.acao, args.nome, args.papel, nova)
        return {"alterado": True}
    if comando == "copiar-cifrada":
        from packages.security.cofre import salvar_cifrada
        return salvar_cifrada(fila, args.destino, _senha("Senha da cópia", True))
    if comando == "copiar":
        from packages.memory.copia import salvar
        return salvar(fila, args.destino)
    if comando == "listar":
        return fila.listar()
    if comando == "revisoes":
        return fila.revisoes()
    if comando == "conferir-tentativa":
        if len(args.codigo) != 1:
            raise _UsoInvalido
        return fila.conferir_tentativa(args.anterior, args.atual, args.rodada, args.codigo[0])
    if comando == "rodada":
        return {"executadas": fila.rodada()}
    if comando == "planejar-lote":
        return fila.planejar_lote()
    if comando == "executar-lote":
        pedidos = dict(args.missao)
        if len(pedidos) != len(args.missao) or (args.espera and len(args.espera) != 1):
            raise _UsoInvalido
        return fila.executar_lote(pedidos, espera=args.espera[0] if args.espera else 0)
    if comando == "cotas":
        return fila.cota()
    if comando == "comparar":
        return fila.comparar(args.anterior, args.atual)
    if comando == "bases":
        return fila.bases(args.anterior, args.atual)
    if comando == "analise":
        from packages.agents.analise import PADRAO
        if (args.rodada and len(args.rodada) != 1 or (args.acao == "redirecionar") != bool(args.etapa)
                or args.etapa and (len(args.etapa) != 1 or not args.rodada)):
            raise _UsoInvalido
        rodada = args.rodada[0] if args.rodada else None
        perfis = None
        if (args.equipe is not None or args.versao is not None or args.base is not None) and (
                args.acao not in ("criar", "reiniciar") or not args.equipe or args.versao is None
                or args.variacao or args.integridade):
            raise _UsoInvalido
        if args.variacao or args.integridade:
            if args.acao not in ("criar", "reiniciar"):
                raise _UsoInvalido
            perfis = dict(PADRAO)
            for etapa in PADRAO:
                escolha = getattr(args, etapa)
                if escolha:
                    perfis[etapa] = dict(provedor=escolha[0], modelo=escolha[1])
        lote = args.acao == "incluir-lote" or args.acao in ACOES
        if ((args.acao == "exportar") != bool(args.destino)
                or (args.acao in ("incluir", "retirar") or lote) != (args.item is not None)
                or (args.item and not lote and len(args.item) != 1)
                or (args.acao not in (None, "criar")) != bool(args.pedido)):
            raise _UsoInvalido
        pedido = args.pedido[0] if args.pedido else None
        if args.acao == "exportar":
            return fila.exportar_analise(args.anterior, args.atual, args.destino,
                                        rodada=rodada, pedido=pedido)
        if args.acao == "redirecionar":
            return fila.analise(args.anterior, args.atual, args.acao, pedido=pedido,
                                rodada=rodada, item=args.etapa[0])
        return fila.analise(args.anterior, args.atual, args.acao, pedido=pedido,
                            perfis=perfis, rodada=rodada,
                            item=args.item[0] if args.acao in ("incluir", "retirar") else None,
                            itens=args.item if lote else None,
                            equipe=args.equipe, versao=args.versao, base=args.base)
    codigo = args.codigo
    if comando in ("nova", "importar"):
        opcoes = dict(prioridade=args.prioridade, depende=args.depende, perfil=args.perfil, duracao=args.duracao)
        if comando == "importar":
            return fila.nova(codigo, arquivo=args.arquivo, **opcoes)
        perfis = {}
        for nome, provedor, modelo in args.agente or ():
            if nome in perfis:
                raise _UsoInvalido
            perfis[nome] = dict(provedor=provedor, modelo=modelo)
        return fila.nova(codigo, fonte=args.fonte, modo=args.modo, adaptador=args.adaptador,
                         provedor=args.provedor, alternativa=args.alternativa, falha=args.falha,
                         teto=args.teto, perfis=perfis or None, **opcoes)
    if comando == "ver":
        return fila.ver(codigo)
    if comando == "coleta":
        return fila.coleta(codigo)
    if comando == "recuperar-leitura":
        if len(args.comprovante) != 1:
            raise _UsoInvalido
        return fila.recuperar_leitura(codigo, args.pedido[0], args.comprovante[0])
    if comando == "agir":
        return fila.agir(codigo, args.acao, args.pedido[0])
    if comando == "processar":
        return fila.processar(codigo, args.pedido[0])
    if comando == "equipe":
        return fila.equipe(codigo, args.acao, args.etapa, args.pedido[0] if args.pedido else None, args.destino)
    if comando == "exportar":
        return {"codigo": codigo, **fila.exportar(codigo, args.arquivo)}
    raise _UsoInvalido


def main(argv):
    """Retorna o código do processo. A entrada nunca é reproduzida em mensagens de erro."""
    try:
        args = _parser().parse_args(argv)
        resultado = _executar(args)
        if args.comando != "mcp":
            print(json.dumps(resultado, allow_nan=False))
        return 0
    except SystemExit as ajuda:
        return ajuda.code
    except KeyboardInterrupt:
        print("Processo interrompido. Consulte a fila e as reservas antes de retomar.", file=sys.stderr)
        return 130
    except _UsoInvalido:
        print("Comando inválido. Consulte --ajuda ou a ajuda do subcomando.", file=sys.stderr)
        return 2
    except ValueError:
        print("Confira a entrada, o código da missão e o projeto selecionado.", file=sys.stderr)
        return 2
    except PermissionError:
        print("Ação recusada. Confira --usuario, o estado atual, o pedido e as permissões.", file=sys.stderr)
        return 3
    except FileExistsError:
        print("O destino já existe. Escolha um arquivo novo.", file=sys.stderr)
        return 4
    except WorkerBusy:
        print("Há outra operação em andamento. Consulte o estado antes de tentar novamente.", file=sys.stderr)
        return 4
    except (OSError, sqlite3.Error, RuntimeError, KeyError, IndexError, TypeError, OverflowError):
        print("Estado ocupado, inconsistente ou inacessível. Confira a pasta local.", file=sys.stderr)
        return 4
