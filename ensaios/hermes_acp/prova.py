"""Compara o ACP interno com o servidor direto do Hermes sem compartilhar estado."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ))
from ensaios.empacotar import aplicativo
from ensaios.hermes_001.ambiente import BASE, IMAGE, control, mount, prepare, volume


CSV = {
    "exemplo": "239d6cef917cf2e3180a817160372498d5d237dc650665ae763a267243ad4350",
    "revisao": "3170c196e25a80b43b4f5cd7673439150ca74361a2d90d732887803cfeb39894",
    "base": "d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2",
}
OPCOES = [*BASE, "--log-driver=none", "--network=none", "--init", "-i", "--user=65534:65534",
          "--cpus=1", "--memory=768m", "-e", "HOME=/tmp"]
PYTHON = [IMAGE, "timeout", "-k", "2", "65", "python", "-I", "-B", "-S"]
ETAPAS = ("integridade", "variacao")
FALHAS = ("omitir", "cancelar", "cair")
CORTES = [(etapa, ponto) for etapa in ETAPAS for ponto in ("antes_commit", "apos_commit")]


def iniciar(stack, args):
    processo = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # Complementar o prazo do processo Linux se o cliente Docker bloquear.
    prazo = Timer(90, processo.kill)
    prazo.start()
    stack.callback(prazo.join)
    stack.callback(prazo.cancel)
    return stack.enter_context(processo)


def ler(processo):
    linha = processo.stdout.readline(2097153)
    if not linha:
        falhou(processo)
    if not linha.endswith(b"\n") or len(linha) > 2097152:
        raise ValueError("Limite de mensagem")
    return linha


def enviar(processo, linha):
    processo.stdin.write(linha)
    processo.stdin.flush()


def falhou(processo):
    # Informar apenas o código de saída e posições do código da prova.
    codigo = processo.wait(10)
    erro = processo.stderr.read(8192)
    linhas = [int(n) for n in re.findall(rb'operador\.py", line ([0-9]+)', erro)]
    raise RuntimeError("Falha no contêiner", codigo, linhas)


def conferir_servidor(hermes, caso):
    hermes.stdin.close()
    assert not hermes.stdout.read(1), "Saída excedente"
    if hermes.wait(10) != (137 if caso == "cair" else 0):
        falhou(hermes)
    dados = json.loads(hermes.stderr.read(1025))
    pico = dados.pop("kib")
    assert type(pico) is int and pico > 0
    assert dados == dict(agentes=1, turnos=1, modelos=1, ferramentas=0, cancelamentos=int(caso == "cancelar"),
                         rede=0, processos=0, bancos=0, vinculos=1), "Auditoria divergente"
    return pico


def sondar_opcao(hermes, sessao):
    # Diagnóstico do servidor direto, fora da negociação normal do WOLF.
    # O agente precisa manter o modelo sintético. Nunca invocar session/set_model.
    parametros = dict(sessionId=sessao, configId="model", value="custom:outro-sintetico")
    pedido = dict(jsonrpc="2.0", method="session/set_config_option", id=4, params=parametros)
    enviar(hermes, json.dumps(pedido).encode("ascii") + b"\n")
    linha = ler(hermes)
    resposta = json.loads(linha)
    uso = None
    if "id" not in resposta:
        # Uma atualização do uso da sessão pode vir antes da resposta à opção.
        evento = resposta["params"]["update"]
        assert evento.keys() == {"sessionUpdate", "size", "used"} and evento["sessionUpdate"] == "usage_update"
        assert all(type(evento[k]) is int and evento[k] >= 0 for k in ("size", "used"))
        assert resposta == dict(jsonrpc="2.0", method="session/update", params=dict(sessionId=sessao, update=evento))
        uso = linha
        resposta = json.loads(ler(hermes))
    assert resposta == dict(jsonrpc="2.0", id=4, result=dict(configOptions=[]))
    return uso


def intermediar(stack, wolf, runtime, caso, sondar):
    # Só iniciar o Hermes depois da reserva. Assim seu arranque entra no prazo do WOLF.
    pedido = ler(wolf)
    hermes = iniciar(stack, [*OPCOES, "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777,size=128m",
                             "--mount", f"type=volume,source={runtime},target=/runtime,readonly",
                             *mount(AQUI / "servidor.py", "/prova/servidor.py"),
                             *mount(RAIZ / "ensaios/extensoes/analistas.py", "/prova/analistas.py"),
                             *PYTHON, "/prova/servidor.py", caso])
    total = mensagens = 0
    cancelar = caso == "cancelar"
    for numero, metodo in enumerate(("initialize", "session/new", "session/prompt"), start=1):
        if numero > 1:
            pedido = ler(wolf)
        d = json.loads(pedido)
        assert d["method"] == metodo and d["id"] == numero
        enviar(hermes, pedido)
        if cancelar and numero == 3:
            cancelar_pedido = ler(wolf)
            assert json.loads(cancelar_pedido) == dict(jsonrpc="2.0", method="session/cancel",
                                                     params=dict(sessionId=d["params"]["sessionId"]))
            assert hermes.stderr.readline(32) == b"em_turno\n"
            enviar(hermes, cancelar_pedido)
        while True:
            resposta = ler(hermes)
            mensagens += 1
            total += len(resposta)
            assert mensagens <= 128 and total <= 8388608
            r = json.loads(resposta)
            if "id" not in r:
                assert numero == 3 and r["method"] == "session/update"
                enviar(wolf, resposta)
                continue
            assert r["id"] == numero and "result" in r
            uso = None
            if numero == 2 and sondar:
                assert r["result"]["models"]["currentModelId"] == "custom:synthetic"
                uso = sondar_opcao(hermes, r["result"]["sessionId"])
            if numero == 3:
                assert r["result"]["stopReason"] == ("cancelled" if cancelar else "end_turn")
                pico = conferir_servidor(hermes, caso)
                if caso == "cair":
                    # O servidor escreveu o fim do turno, mas não fechou com sucesso.
                    wolf.stdin.close()
                    return pico
            enviar(wolf, resposta)
            if uso:
                enviar(wolf, uso)
            break
    return pico


def etapa(comando, runtime, fase, ponto="-", *, sondar=False):
    with ExitStack() as stack:
        wolf = iniciar(stack, [*comando, fase, ponto])
        if fase in (*ETAPAS, *FALHAS):
            caso = "valido" if fase in ETAPAS else fase
            pico = intermediar(stack, wolf, runtime, caso, sondar)
        else:
            pico = None
        resultado = json.loads(ler(wolf))
        assert not wolf.stdout.read(1)
        if wolf.wait(10) != (0 if ponto == "-" else 137):
            falhou(wolf)
        if ponto != "-":
            assert resultado == dict(corte=ponto, etapa=fase)
        elif wolf.stderr.read(1):
            raise RuntimeError("Diagnóstico inesperado no WOLF")
        if pico:
            resultado["pico_kib"] = pico
        if sondar:
            assert pico and resultado["confirmados"] == 2
            resultado["opcao_aceita_sem_troca"] = True
        print(fase, json.dumps(resultado, sort_keys=True), flush=True)
        return resultado


def conferir_rodada(final, caso, alvo, ponto):
    """Oráculo do controlador. Até após um corte, a identidade segue o provedor publicado."""
    provedores = ["acp", "acp"] if caso == "controle" else ["hermes", "hermes"]
    triagens = ["bayes:padrao", "vizinhos:k3"]
    desfechos = ["confirmada", "confirmada"]
    alternativas = {"integridade": "local", "variacao": "processo"}
    if caso == "misto":
        provedores[ETAPAS.index(alvo)] = alternativas[alvo]
    elif ponto == "antes_commit":
        indice = ETAPAS.index(alvo)
        provedores.insert(indice + 1, alternativas[alvo])
        triagens.insert(indice + 1, triagens[indice])
        desfechos.insert(indice, "incerta")
    elif caso in FALHAS:
        desfechos[1] = {"omitir": "omitida", "cancelar": "turno_cancelado", "cair": "interrompida"}[caso]
    executores = {"hermes": "hermes-acp", "acp": "wolf-acp", "local": "wolf-local", "processo": "wolf-processo"}
    assert final["provedores"] == provedores and final["desfechos"] == desfechos
    assert final["executores"] == [executores[p] for p in provedores]
    assert final["triagens"] == triagens
    assert final["modelos"] == ["custom:synthetic" if p == "hermes" else t
                               for p, t in zip(provedores, triagens, strict=True)]
    assert final["saldo"] == 3 - len(provedores)
    assert final["locais"] == 0
    assert final["despachos"] == (2 if caso == "controle" else int(caso in FALHAS))
    assert final["classificacoes"] == (2 if caso == "controle" else 0)
    if caso in FALHAS:
        assert (final["estado"], final["confirmados"]) == ("bloqueada", 1)
        assert final["conferidos"] == final["divergencias"] == final["comparacoes"] == 0
    else:
        assert (final["estado"], final["confirmados"]) == ("concluida", 2)
        assert (final["conferidos"], final["divergencias"], final["comparacoes"]) == (5, 1, 36)
    return final


def rodada(runtime, caso, alvo=None, ponto="-", *, sondar=False):
    assert not sondar or (caso, alvo) == ("misto", "integridade")
    assert ((caso == "misto" and alvo in ETAPAS and ponto == "-")
            or (caso == "corte" and (alvo, ponto) in CORTES)
            or (caso in ("controle", "normal", *FALHAS) and alvo is None and ponto == "-"))
    with ExitStack() as stack:
        pasta = Path(stack.enter_context(TemporaryDirectory(prefix="wolf-acp-")))
        (pasta / "WOLF.pyzw").write_bytes(aplicativo())
        for nome, resumo in CSV.items():
            arquivo = f"catalogo-{nome}.csv"
            dados = (RAIZ / "fixtures" / arquivo).read_bytes()
            assert sha256(dados).hexdigest() == resumo
            (pasta / arquivo).write_bytes(dados)
        for nome in ("operador.py", "cliente.py"):
            (pasta / nome).write_bytes((AQUI / nome).read_bytes())
        estado = volume(stack)
        comando = [*OPCOES, *mount(pasta, "/app"), "--mount", f"type=volume,source={estado},target=/tmp",
                   *PYTHON, "/app/operador.py"]
        misto = caso == "misto"
        inicial = "iniciar_controle" if caso == "controle" else "iniciar"
        etapa(comando, runtime, "iniciar_" + alvo if misto else inicial)
        if caso == "controle":
            return conferir_rodada(etapa(comando, runtime, "controle"), caso, alvo, ponto)
        for nome in ETAPAS:
            if misto and nome == alvo:
                etapa(comando, runtime, "interno")
                continue
            if nome == "variacao" and caso in FALHAS:
                return conferir_rodada(etapa(comando, runtime, caso), caso, alvo, ponto)
            etapa(comando, runtime, nome, ponto if nome == alvo else "-", sondar=sondar)
            if nome == alvo and ponto == "antes_commit":
                etapa(comando, runtime, "resolver")
        return conferir_rodada(etapa(comando, runtime, "finalizar"), caso, alvo, ponto)


def prova(runtime):
    if not __debug__ or not re.fullmatch("wolf-estudo-001-[0-9a-f]{32}", runtime):
        raise ValueError("Ambiente inválido")
    assert control("volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime) == "001"
    for i in range(3):
        for caso in (("controle", "normal") if i % 2 == 0 else ("normal", "controle")):
            rodada(runtime, caso)
    for alvo in ETAPAS:
        rodada(runtime, "misto", alvo)
    for caso in FALHAS:
        rodada(runtime, caso)
    for alvo, ponto in CORTES:
        rodada(runtime, "corte", alvo, ponto)
    rodada(runtime, "misto", "integridade", sondar=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="tar.gz oficial do Hermes v1.0.2")
    args = parser.parse_args()
    try:
        with ExitStack() as stack:
            prova(prepare(stack, args.archive, acp=True))
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso, prazo ou execução do Docker. Confira o ambiente do ensaio.") from None
