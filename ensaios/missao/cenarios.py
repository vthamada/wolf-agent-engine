"""Entrada fixa da prova e relógio lógico. O gabarito fica no verificador de testes."""

from hashlib import sha256
import json
from pathlib import Path

from wolf_engine import Job
from .fluxo import Missao, TERMINAIS

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "estudo-001.json"
DIGEST = "ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba"
ENTRADA = "b8a67de9b60d65192f94c925bc1d93676c7a920fdc08859c4034f5abba1b6897"


def carregar(projeto="alpha", falha="transitoria"):
    if hasattr(__loader__, "archive"):
        raw = __loader__.get_data("fixtures/estudo-001.json")
    else:
        raw = FIXTURE.read_bytes()
    normalizado = raw.replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != ENTRADA and (
            hasattr(__loader__, "archive") or not any(sha256(b).hexdigest() == DIGEST
            for b in (normalizado, normalizado.replace(b"\n", b"\r\n")))):
        raise ValueError("fixture diferente da revisão estudada")
    data = json.loads(raw)
    if projeto not in ("alpha", "beta") or falha not in ("nenhuma", "transitoria", "permanente"):
        raise ValueError("cenário desconhecido")
    origem = data["project_a" if projeto == "alpha" else "project_b"]
    erro = None
    if projeto == "alpha" and falha != "nenhuma":
        key = "transient_fault" if falha == "transitoria" else "permanent_fault_case"
        erro = {k: v for k, v in data[key].items() if k != "expected"}
    return Job.from_source(origem, erro, recovery_seconds=erro["retry_after_seconds"] if erro else 0)


def simular(raiz, job, plano, *, operador=None):
    """Reabre o estado em cada passo. No modo automático o supervisor também é sintético."""
    s = Missao(raiz, job, plano).ver()
    historico = []
    while s["estado"] not in TERMINAIS:
        if operador is not None:
            acao = operador(s)
            if acao == "sair":
                break
        elif s["estado"] in ("revisao", "incerta", "pausada"):
            break
        else:
            acao = s["acoes"][0]
        instante = s["agora"]
        if s["estado"] == "espera" and acao == "avancar":
            # Um despertar antes do prazo comprova a proteção da fonte.
            vencimento = s["proximo"]
            instante = max(instante + 1, vencimento - 1) if instante < vencimento else instante
        if operador is None and len(historico) > 20:
            raise RuntimeError("missão fora do roteiro")
        ator = s["dono"] if acao == "avancar" else "supervisor"
        s = Missao(raiz, job, plano).agir(acao, instante, ator, s["pedido"])
        historico.append(dict(estado=s["estado"], dono=s["dono"], agora=instante,
                              proximo=s["proximo"], confirmados=len(s["resultados"]),
                              leituras=s["leituras"], acao=acao))
    return dict(**s, passos=historico)
