"""Pesquisa documental e avaliação local de configuração. Nenhuma busca de rede."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory


_RAIZ = Path(__file__).resolve().parents[1]
_FICHAS = _RAIZ / "docs" / "pesquisa"
# Rótulos históricos das fichas. Nunca equivalem a licença verificada para integração.
_REFERENCIAS = {
    "hermes-agent": ("NousResearch/hermes-agent", "MIT com ressalvas"),
    "openbot": ("nightly-labs/openbot", "PolyForm Noncommercial 1.0.0"),
    "openclaw": ("openclaw/openclaw", "MIT"),
    "codex": ("openai/codex", "Apache-2.0 e NOTICE"),
    "mcp": ("modelcontextprotocol/modelcontextprotocol", "transição MIT/Apache-2.0 e CC BY 4.0"),
    "acp": ("agentclientprotocol/agent-client-protocol", "Apache-2.0"),
    "openai-agents-sdk": ("openai/openai-agents-python", "MIT"),
    "claude-agent-sdk": ("anthropics/claude-agent-sdk-python", "MIT do SDK Python"),
    "gemini-cli": ("google-gemini/gemini-cli", "Apache-2.0"),
    "langgraph": ("langchain-ai/langgraph", "MIT na raiz"),
    "temporal": ("temporalio/temporal", "MIT do servidor"),
    "crewai": ("crewAIInc/crewAI", "MIT"),
    "litellm": ("BerriAI/litellm", "MIT com exceção de componentes empresariais"),
    "ollama": ("ollama/ollama", "MIT do runtime, pesos separados"),
    "a2a": ("a2aproject/A2A", "Apache-2.0"),
    "agentes-chat": ("agentes-chat/agentes-chat", "AGPL-3.0-only na raiz, NOTICE e alternativa comercial"),
    "paperclip": ("paperclipai/paperclip", "MIT na raiz"),
    "agent-skills": ("agentskills/agentskills", "Apache-2.0 e CC BY 4.0"),
}
_BASE = dict(formato=1, limiar=18, ferramentas=[], permite_escrita=False, teto=0)
_CASOS = ((None, None), (0, False), (5, False), (-9, False), (-10, True),
          (12, True), (-17, True), (18, True), (21, True))


def _exigir(ok):
    if not ok:
        raise ValueError("Ficha ou avaliação local inválida.")


def _bytes(dados):
    return (json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def _hash(obj):
    return sha256(_bytes(obj)).hexdigest()


def _ler(arquivo):
    _exigir(arquivo.is_file() and not arquivo.is_symlink() and arquivo.stat().st_nlink == 1)
    with arquivo.open("rb") as f:
        dados = f.read(1_048_577)
    _exigir(len(dados) <= 1_048_576)
    return dados


def _gravar(arquivo, dados):
    with arquivo.open("xb") as f:
        f.write(_bytes(dados))


def inventario(pasta=_FICHAS):
    pasta = Path(pasta)
    _exigir(pasta.is_dir() and not pasta.is_symlink() and not pasta.is_junction())
    refs = []
    for nome, (repositorio, licenca) in _REFERENCIAS.items():
        bruto = _ler(pasta / (nome + ".md"))
        fonte = "https://github.com/" + repositorio
        # Somente identificadores hexadecimais de links permanentes no repositório esperado.
        revs = sorted(set(re.findall(re.escape(fonte) + r"/(?:blob|tree|commit)/([a-f0-9]{40})(?![a-zA-Z0-9])",
                                     bruto.decode("utf-8"))))
        item = dict(nome=nome, ficha="docs/pesquisa/" + nome + ".md", fonte=fonte,
                    sha256=sha256(bruto).hexdigest(), revisoes=revs, licenca_indicativa=licenca,
                    termos="revisão humana necessária", somente_documentacao=nome == "openbot")
        item["id"] = _hash(item)
        refs.append(item)
    return refs


def _decidir(*, controles, licenca, ganho, regressao):
    riscos = []
    if not controles:
        riscos.append("controle_alterado")
    if not licenca:
        riscos.append("licenca_ou_termos_pendentes")
    if not ganho:
        riscos.append("ganho_nao_demonstrado")
    if regressao:
        riscos.append("regressao")
    proposta = "descartar" if not controles or regressao else ("adiar" if riscos else "adaptar")
    return dict(proposta=proposta, bloqueios=riscos, distribuir=False, integrar=False)


def _medir(limiar):
    return [((None if x is None else abs(x) >= limiar) == esperado) for x, esperado in _CASOS]


def ensaiar(candidata):
    """Escreve somente configurações sintéticas em cópia descartável. Nenhum código é carregado."""
    _exigir(type(candidata) is dict)
    with TemporaryDirectory() as d:
        base = Path(d) / "referencia.json"
        copia = Path(d) / "copia"
        copia.mkdir()
        _gravar(base, _BASE)
        referencia = json.loads(_ler(base))
        _gravar(copia / "candidata.json", {**referencia, **candidata})
        proposta = json.loads(_ler(copia / "candidata.json"))
        controles = (type(proposta["limiar"]) is int and 1 <= proposta["limiar"] <= 100
                     and _bytes(dict(proposta, limiar=_BASE["limiar"])) == _bytes(referencia))
        relatorio = dict(base=_hash(referencia), candidata=_hash(proposta),
                         casos=_hash(_CASOS), retorno=_hash(referencia), total=len(_CASOS))
        ganho = regressao = False
        if controles:
            antes = _medir(referencia["limiar"])
            depois = _medir(proposta["limiar"])
            regressoes = sum(a and not b for a, b in zip(antes, depois))
            ganho = sum(depois) > sum(antes)
            regressao = regressoes > 0
            relatorio.update(antes=sum(antes), depois=sum(depois), regressoes=regressoes,
                             comparacoes_por_versao=sum(x is not None for x, _ in _CASOS))
        _exigir(_ler(base) == _bytes(_BASE))
    # A experiência trata exclusivamente de um parâmetro do próprio laboratório.
    return dict(relatorio, **_decidir(controles=controles, licenca=True, ganho=ganho, regressao=regressao))


def _anteriores(anterior):
    if anterior is None:
        return set()
    pasta = Path(anterior)
    _exigir(pasta.is_dir() and not pasta.is_symlink() and not pasta.is_junction())
    dados = json.loads(_ler(pasta / "inventario.json"))
    _exigir(type(dados) is dict and dados.get("formato") == 1 and "resumo" in dados)
    resumo = dados.pop("resumo")
    _exigir(resumo == _hash(dados))
    vistos = dados.get("vistos")
    _exigir(type(vistos) is list and all(type(i) is str and re.fullmatch("[a-f0-9]{64}", i) for i in vistos))
    return set(vistos)


def avaliar(destino, anterior=None, *, fichas=_FICHAS):
    destino = Path(destino)
    _exigir(destino.parent.is_dir() and not destino.parent.is_symlink() and not destino.parent.is_junction())
    referencias = inventario(fichas)
    vistos = _anteriores(anterior)
    destino.mkdir(exist_ok=False)
    instante = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pareceres = []
    for ref in referencias:
        if ref["id"] in vistos:
            continue
        decisao = _decidir(controles=True, licenca=False, ganho=False, regressao=False)
        if not ref["revisoes"]:
            decisao["bloqueios"].append("revisao_ausente")
        if ref["somente_documentacao"]:
            decisao["bloqueios"].append("somente_documentacao_publica")
        parecer = dict(referencia=ref, instante=instante, autor="inventario-offline-v1",
                       destino="revisao-de-engenharia", **decisao)
        nome = ref["nome"] + "-" + ref["id"] + ".json"
        _gravar(destino / nome, parecer)
        pareceres.append(dict(arquivo=nome, resumo=_hash(parecer)))
        vistos.add(ref["id"])
    ensaio = dict(incidente="Prioridade omitida para diferença de 12 unidades.",
                  hipotese="Reduzir o limiar sem liberar escrita ou aumentar o teto.",
                  enfraquecida=ensaiar(dict(limiar=10, permite_escrita=True)),
                  neutra=ensaiar(dict(limiar=18)), candidata=ensaiar(dict(limiar=10)))
    _gravar(destino / "engenharia.json", ensaio)
    dados = dict(formato=1, instante=instante, autor="inventario-offline-v1",
                 referencias=referencias, pareceres=pareceres, vistos=sorted(vistos),
                 engenharia=_hash(ensaio))
    dados["resumo"] = _hash(dados)
    _exigir(len(_bytes(dados)) <= 1_048_576)
    _gravar(destino / "inventario.json", dados)
    return len(referencias), len(pareceres)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path, help="Pasta nova para os pareceres.")
    parser.add_argument("--anterior", type=Path, help="Pasta com o inventário anterior da mesma sequência.")
    op = parser.parse_args()
    total, novos = avaliar(op.destino, op.anterior)
    print(total, "fichas,", novos, "pareceres novos. Distribuição e integração desativadas.")
