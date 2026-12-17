"""Servidor stdio descartável. Só conhece a projeção de um projeto sintético."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from wolf_engine import Job, SyntheticConnector


# SHA-256 dos objetos project_a e project_b da fixture, em JSON canônico deste ensaio.
FONTES = {
    "alpha": "087203d5c9d21680dd6f2d47e600a10e31ec561964118e9d25a7d307e02b1357",
    "beta": "e64c0655ba19ee6273ec1a565b3a61a888eefc7b2503f42f9be83304d2533474",
}


def _objeto(**campos):
    return dict(type="object", properties=campos, required=list(campos), additionalProperties=False)


FERRAMENTAS = [dict(
    name="read_item", description="Consulta um item do projeto sintetico autorizado.",
    inputSchema=_objeto(project=dict(type="string", enum=["alpha", "beta"]),
                        item=dict(type="string", pattern="^i(0[1-9]|10)$"),
                        attempt=dict(type="integer", minimum=1, maximum=3),
                        now=dict(type="integer", minimum=0, maximum=2**62 - 1)),
    outputSchema=dict(oneOf=[
        _objeto(quality=dict(const="known"), value=dict(type="integer")),
        _objeto(quality=dict(const="missing"), value=dict(type="null")),
        _objeto(erro=dict(const="limite"), http_status=dict(const=429), retry_after_seconds=dict(const=3)),
        _objeto(erro=dict(const="indisponivel")),
    ]),
)]


def carregar(dados):
    if type(dados) is not dict or dados.keys() != {"fonte", "falha"}:
        raise ValueError("Projeção inválida.")
    fonte, falha = dados["fonte"], dados["falha"]
    bruto = json.dumps(fonte, sort_keys=True, separators=(",", ":")).encode()
    projeto = fonte["project_id"]
    if sha256(bruto).hexdigest() != FONTES.get(projeto):
        raise ValueError("Fonte sintética divergente.")
    if falha is None:
        return Job.from_source(fonte)
    if projeto != "alpha" or falha not in ("transitoria", "permanente"):
        raise ValueError("Falha sintética inválida.")
    return Job.from_source(fonte, dict(project_id=projeto, item_id="i05", http_status=429,
                                       max_attempts_per_item=3, retry_after_seconds=3,
                                       attempt=1 if falha == "transitoria" else None))


def projetar(job):
    if type(job) is not Job or type(job.limit) is not int or job.limit != 3:
        raise ValueError("Use uma tarefa da Issue 1.")
    projeto, tarefa, versao = job.scope
    fonte = dict(project_id=projeto, task_id=tarefa, snapshot_id=versao,
                 items=[dict(id=k, value=v) for k, v in job.items])
    falha = None if job.fault is None else "permanente" if job.fault.only_attempt is None else "transitoria"
    dados = dict(fonte=fonte, falha=falha)
    original = carregar(dados)
    if job.fault != original.fault:
        raise ValueError("Falha diferente do estudo.")
    return json.dumps(dados, separators=(",", ":"))


def operacao(job):
    from integrations.mcp.mcp import ErroFerramenta

    fonte = SyntheticConnector(job)
    ultimas = {}

    def chamar(nome, argumentos):
        if nome != "read_item":
            raise PermissionError
        if type(argumentos) is not dict or argumentos.keys() != {"project", "item", "attempt", "now"}:
            raise ValueError
        projeto, item = argumentos["project"], argumentos["item"]
        tentativa, agora = argumentos["attempt"], argumentos["now"]
        if (type(projeto) is not str or type(item) is not str or type(tentativa) is not int
                or not 1 <= tentativa <= job.limit or type(agora) is not int or not 0 <= agora < 2**62):
            raise ValueError
        if projeto != fonte.project or item not in fonte.values:
            raise PermissionError
        ultima, prazo = ultimas.get(item, (0, 0))
        if tentativa <= ultima or agora < prazo:
            raise PermissionError
        qualidade, valor, ate = fonte.call(projeto, nome, item, tentativa, agora)
        ultimas[item] = tentativa, ate if ate is not None else 2**62
        if qualidade == "rate_limited":
            raise ErroFerramenta(dict(erro="limite", http_status=429, retry_after_seconds=ate - agora))
        return dict(quality=qualidade, value=valor)

    return chamar


def main():
    from integrations.mcp.mcp import servir

    dados = json.loads(os.environ.pop("WOLF_PROJECAO"))
    job = carregar(dados)
    servir(FERRAMENTAS, operacao(job), nome="wolf-sintetico", versao="1.0.0")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
