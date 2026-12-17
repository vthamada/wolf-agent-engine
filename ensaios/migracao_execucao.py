"""Migração sintética da primeira reserva 0.13 em um projeto de 0.6 a 0.12."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migracao_consultas import _indice
from migracao_times import PAR, PERFIS, _antes_das_rotas, _negar, _resumo


ANTERIOR = "70970ca262a623d0067e54d761ac97d2b2bdd70e42cadc3980f6f49686536c78"
ORIGENS = {ANTERIOR: "0.6.0", "14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a": "0.7.0"}
ORIGENS["319365dde61df74b68a5a7c431176ac8040890bc90b1de9423dbaa5896c151e3"] = "0.8.0"
ORIGENS["f53f88e44468a0c5e923bd2f686d5644b60af112784acf2f45487947d9286628"] = "0.9.0"
ORIGENS["f52ab95d0491473e7fc90f7a35c9e10ff397f880bbe9f78019325c7a90286a9b"] = "0.10.0"
ORIGENS["6bab45d4aa4fedb771c546e3a489e2180a4e6f47a125fe562675c03f7edd1553"] = "0.11.0"
INDICES_COM_RECIBO = {"0.7.0": 7, "0.8.0": 9, "0.9.0": 11, "0.10.0": 15, "0.11.0": 17}
ORIGENS["6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945"] = "0.12.0"
INDICES_COM_RECIBO["0.12.0"] = 19
DESTINO = "0.22.0"
EXECUTOR = "0.13.0"
INDICE_RESERVA = 25
CORTES = {"antes_commit": 73, "apos_commit": 74}


def _abrir(senhas=None, papel="operador", raiz="estado"):
    if "wolf_local" in sys.modules:
        from wolf_local.fila import Fila
    else:
        from packages.orchestration.fila import Fila

    fila = Fila(raiz, "local", "alpha", relogio=lambda: 100)
    if senhas:
        fila.entrar(papel, senhas[papel])
        assert fila.identidade()["papel"] == papel
    return fila


def _legado(fase, dados):
    if fase == "recusar":
        try:
            _abrir()
        except ValueError as erro:
            assert str(erro) == "Projeto ou versão incompatível."
            return True
        raise AssertionError("A versão anterior abriu o projeto migrado.")
    senhas = dados["senhas"]
    if fase == "conferir":
        return _resumo(_abrir(senhas).analise(*PAR))
    assert fase == "preparar"
    gestor = _abrir()
    if senhas:
        gestor.proteger("gestor", senhas["gestor"])
        for papel in ("operador", "supervisor"):
            gestor.operador("criar", papel, papel=papel, senha=senhas[papel])
    _indice(gestor, 1 + bool(senhas))
    equipe = gestor.configurar_time("dupla", PERFIS, 3)
    _indice(gestor, 3 + bool(senhas))
    operador, supervisor = _abrir(senhas), _abrir(senhas, "supervisor")
    origens = {}
    for nome in dados["lotes"]:
        arquivo = Path(nome + ".csv")
        s = operador.nova(nome, arquivo=arquivo)
        arquivo.unlink()  # Somente a cópia sintética do diretório descartável.
        s = supervisor.agir(nome, "autorizar", s["pedido"])
        s = operador.processar(nome, s["pedido"])
        s = supervisor.agir(nome, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == len(s["resultados"]) == 10
        origens[nome] = _resumo(s)
    s = operador.analise(*PAR, "criar", equipe="dupla", versao=1, base=dados["base"])
    s = operador.analise(*PAR, "passo", pedido=s["pedido"])
    assert s["pareceres"] == 1 and s["saldo"] == 2 and s["tentativas"][0]["estado"] == "confirmada"
    t, = s["tentativas"]
    if dados["origem"] == "0.6.0":
        assert not {"executor", "revisao_executor", "modelo_ia", "reserva", "recibo"}.intersection(t)
    else:
        assert t["revisao_executor"] == dados["origem"] and t["modelo_ia"] is None
        assert operador.conferir_tentativa(*PAR, 1, t["recibo"])["desfecho"] == "confirmada"
    if dados["base"]:
        assert s["consultas"] == [dict(item="SKU-006", estado="pendente", origem="missing",
                                       qualidade_base="known", valor_base=8, depois=2, motivo=None)]
    return dict(rodada=_resumo(s), origens=origens, equipe=_resumo(equipe))


def _chamar(fase, dados, pasta=None, ambiente=None):
    programa = "import runpy; runpy.run_path('ensaio.py')['_executar']()"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa], capture_output=True,
                       input=json.dumps([fase, dados]).encode(), cwd=pasta, env=ambiente, timeout=150)
    if r.returncode != CORTES.get(fase, 0):
        raise RuntimeError(f"Falha na migração durante {fase}.")
    if fase not in CORTES:
        return json.loads(r.stdout)


def _interromper(fase, dados):
    def parar(ponto, etapa):
        if ponto == fase:
            assert etapa == "variacao"
            os._exit(CORTES[fase])

    operador = _abrir(dados["senhas"])
    s = operador.analise(*PAR)
    assert _resumo(_antes_das_rotas(s)) == dados["rodada"]
    with patch("packages.agents.analise.despachar", side_effect=AssertionError("Envio antes do corte")), \
            patch("packages.providers.acp.despachar", side_effect=AssertionError("Reenvio antes do corte")):
        operador.analise(*PAR, "passo", pedido=s["pedido"], corte=parar)
    raise AssertionError("O processo não foi interrompido.")


def _copiar(senhas):
    from packages.memory.copia import restaurar, salvar
    from packages.security.cofre import restaurar_cifrada, salvar_cifrada

    gestor = _abrir(senhas, "gestor")
    destino = Path("recuperada")
    if senhas:
        _negar(salvar, gestor, Path("aberta"))
        arquivo = Path("copia.wolf")
        info = salvar_cifrada(gestor, arquivo, senhas["copia"])
        assert restaurar_cifrada(arquivo, destino, *gestor.escopo, senhas["copia"]) == info
        _negar(_abrir(raiz=destino).analise, *PAR)
    else:
        arquivo = Path("copia")
        info = salvar(gestor, arquivo)
        assert restaurar(arquivo, destino, *gestor.escopo) == info


def _confirmar(dados, parcial, raiz, incerta):
    senhas = dados["senhas"]
    op = _abrir(senhas, raiz=raiz)
    sup = _abrir(senhas, "supervisor", raiz)
    s = op.analise(*PAR)
    versao = INDICE_RESERVA + bool(senhas)
    _indice(op, versao if incerta else dados["indice"])
    if incerta:
        assert s["estado"] == "incerta" and s["saldo"] == 1
        assert s["tentativas"][-1]["estado"] == "reservada"
        assert s["tentativas"][-1]["executor"] == "wolf-processo" and s["tentativas"][-1]["recibo"] is None
        reserva = s["tentativas"][-1]["reserva"]
        assert s.get("consultas") == parcial.get("consultas")
        for acao in ("processar", "passo"):
            _negar(op.analise, *PAR, acao, pedido=s["pedido"])
        if senhas:
            _negar(op.analise, *PAR, "resolver", pedido=s["pedido"])
        s = sup.analise(*PAR, "resolver", pedido=s["pedido"])
        assert s["saldo"] == 1 and s["proximo_provedor"] == "acp"
    else:
        assert s == parcial
    s = op.analise(*PAR, "processar", pedido=s["pedido"])
    assert s["estado"] == "revisao" and s["saldo"] == 1 - incerta and s["pareceres"] == 2
    if senhas:
        _negar(op.analise, *PAR, "aprovar", pedido=s["pedido"])
    final = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
    _indice(sup, versao)
    assert final["estado"] == "concluida" and final == op.analise(*PAR)
    assert final["tentativas"][:1] == parcial["tentativas"]
    novas = final["tentativas"][1:]
    assert [t["executor"] for t in novas] == ["wolf-processo"] + ["wolf-acp"] * incerta
    assert [t["estado"] for t in novas] == ["incerta"] * incerta + ["confirmada"]
    assert all(t["revisao_executor"] == EXECUTOR and t["modelo_ia"] is None for t in novas)
    if dados["origem"] in INDICES_COM_RECIBO:
        antiga = op.conferir_tentativa(*PAR, 1, final["tentativas"][0]["recibo"])
        assert antiga["revisao_executor"] == dados["origem"] and "estado_triagem" not in antiga
    if incerta:
        assert novas[0]["reserva"] == reserva and novas[0]["recibo"] is None
    selos = [t["reserva"] for t in novas] + [novas[-1]["recibo"]]
    assert len(set(selos)) == len(selos) and all(len(bytes.fromhex(selo)) == 32 for selo in selos)
    assert len(final["achados"]) == 4 + bool(dados["base"])
    if dados["base"]:
        assert final["consultas"] == [dict(parcial["consultas"][0], estado="respondida", motivo="queda")]
    for nome, resumo in dados["origens"].items():
        assert _resumo(op.ver(nome)) == resumo
    return final["achados"]


def _migrar(dados):
    from packages.providers import acp
    from packages.agents import analise

    senhas = dados["senhas"]
    indice = dados["indice"]
    bruto, = Path("estado").glob("*/indice.sqlite")
    antes = bruto.read_bytes()
    fila = _abrir()
    _indice(fila, indice)
    assert bruto.read_bytes() == antes
    operador = _abrir(senhas)
    parcial = operador.analise(*PAR)
    assert _resumo(_antes_das_rotas(parcial)) == dados["rodada"] and _resumo(operador.times()[0]) == dados["equipe"]
    _copiar(senhas)
    _chamar("antes_commit", dados)
    _indice(_abrir(), indice)
    assert _chamar("conferir", dados) == dados["rodada"]
    _chamar("apos_commit", dados)
    _indice(_abrir(), INDICE_RESERVA + bool(senhas))
    antes = bruto.read_bytes()
    assert _chamar("recusar", {"origem": dados["origem"]}) and bruto.read_bytes() == antes

    with patch.object(analise, "despachar", wraps=analise.despachar) as local, \
            patch.object(acp, "despachar", wraps=acp.despachar) as remoto:
        resultado = _confirmar(dados, parcial, "estado", True)
        local.assert_not_called()
        assert [c.args[0] for c in remoto.call_args_list] == ["variacao"]
        assert _confirmar(dados, parcial, "recuperada", False) == resultado
        assert [c.args[:2] for c in local.call_args_list] == [("processo", "variacao")]
        assert remoto.call_count == 1
    for arquivo in Path.cwd().rglob("*.sqlite"):
        conteudo = arquivo.read_bytes()
        assert all(senha.encode() not in conteudo for senha in senhas.values())
    return True


def _executar():
    fase, dados = json.load(sys.stdin)
    antigo = fase in ("preparar", "recusar", "conferir")
    sys.path.insert(0, str(Path("antigo.pyzw" if antigo else "novo.pyzw").resolve()))
    if antigo:
        from wolf_local import VERSAO
    else:
        from packages.core import VERSAO

    assert VERSAO == (dados["origem"] if antigo else DESTINO)
    if fase == "preparar":
        print(json.dumps(_legado(fase, dados)))
        return
    with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("Releitura")), \
            patch("wolf_local.fila.importar" if antigo else "packages.orchestration.fila.importar", side_effect=AssertionError("Reimportação")):
        if fase in CORTES:
            _interromper(fase, dados)
        print(json.dumps(_legado(fase, dados) if antigo else _migrar(dados)))


def verificar(antigo):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    anterior = antigo.read_bytes()
    origem = ORIGENS.get(sha256(anterior).hexdigest())
    if not origem:
        raise ValueError("Use o WOLF.pyzw da distribuição Windows verificada entre 0.6.0 e 0.12.0.")
    novo = aplicativo()
    for caso in (3, 4, 5, 6):
        protegido = caso % 2 == 0
        base = "base" if caso >= 5 else None
        indice = caso if origem == "0.6.0" else INDICES_COM_RECIBO[origem] + protegido
        lotes = ("base", *PAR) if base else PAR
        senhas = {p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor", "copia")} if protegido else {}
        dados = dict(origem=origem, indice=indice, base=base, lotes=lotes, senhas=senhas)
        with TemporaryDirectory(prefix="wolf-migracao-") as tmp:
            pasta = Path(tmp)
            (pasta / "antigo.pyzw").write_bytes(anterior)
            (pasta / "novo.pyzw").write_bytes(novo)
            (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
            for nome in ("migracao_times.py", "migracao_consultas.py"):
                (pasta / nome).write_bytes(Path(__file__).with_name(nome).read_bytes())
            for nome in lotes:
                (pasta / (nome + ".csv")).write_bytes((ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes())
            ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
            dados.update(_chamar("preparar", dados, pasta, ambiente))
            assert _chamar("migrar", dados, pasta, ambiente)
        print(f"{origem} indice {indice} -> {INDICE_RESERVA + protegido} | 2 cortes | {len(lotes) * 10} confirmados | "
              f"0 releituras | copia restaurada | {4 + bool(base)} achados | SQLite OK", flush=True)
    print("WOLF.pyzw", sha256(novo).hexdigest())


if __name__ == "__main__":
    if os.name != "nt" or not __debug__:
        raise SystemExit("Este ensaio exige Windows CNG e verificações habilitadas.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    try:
        verificar(parser.parse_args().antigo)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ou prazo na migração sintética.") from None
    except (RuntimeError, ValueError) as erro:
        raise SystemExit(str(erro)) from None
