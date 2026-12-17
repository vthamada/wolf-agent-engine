"""Gera o pacote portátil a partir de exercícios recém-criados, sem importar projetos locais."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
from io import BytesIO
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import empacotar
from ensaios import avaliar_rodadas, preparar_coleta, preparar_demonstracao, preparar_lote, preparar_treino


# Pasta de dados, projeto inicial, quantidade de missões e nome do atalho na raiz.
ENTRADAS = (
    ("central", "alpha", 0, "Iniciar WOLF.cmd"),
    ("lote", "alpha", 3, "Abrir lote.cmd"),
    ("coleta", "coleta", 3, "Abrir coleta.cmd"),
    ("demonstracao", "demonstracao", 3, "Abrir demonstracao.cmd"),
    ("treino", "treino", 9, "Abrir treino.cmd"),
    ("rodadas", "teste", 2, "Abrir rodadas.cmd"),
    ("provedores", "rotas", 3, "Abrir provedores.cmd"),
    ("recuperacao", "leituras", 3, "Abrir recuperacao.cmd"),
    ("recibos", "recibos", 2, "Abrir recibos.cmd"),
)

GUIA = """WOLF · Central portátil para Windows

Extraia o ZIP inteiro em uma pasta local curta e gravável, fora de uma
pasta sincronizada. Use Python 3.12 com Tk disponível pelo comando python.
O pacote funciona sem rede e sem instalação de bibliotecas adicionais.

Para experimentar em poucos passos, abra Abrir lote.cmd. Clique em
Processar seleção e use Ctrl para escolher batch-01 e catalogo. Informe
15 segundos, inicie e confira os dois relatórios pendentes de aprovação.
A terceira missão permanece sem autorização.

Para começar com a fila vazia, abra Iniciar WOLF.cmd. Use Novo exemplo
ou importe um dos arquivos catalogo-*.csv da pasta central. O progresso
desta fila fica em central/dados. Os exemplos não aparecem nessa fila.

Outros exercícios disponíveis na mesma pasta
  Abrir recibos.cmd       Resolver uma cota pendente e recuperar um CSV
  Abrir recuperacao.cmd   Recuperar um zero, um valor ausente ou um HTTP 429
  Abrir provedores.cmd    Escolher onde executar o próximo especialista
  Consultar lote por MCP.cmd  Ver os resultados confirmados de batch-01
  Abrir coleta.cmd        Conferir uma reserva interrompida
  Abrir demonstracao.cmd  Retomar uma consulta entre dois especialistas
  Abrir treino.cmd        Comparar prioridades de revisão
  Abrir rodadas.cmd       Descobrir mudanças que nenhuma equipe sinalizou

Em Abrir provedores.cmd, abra Revisões → Abrir rodada. Para escolher a
execução local de Variação, clique em Usar alternativa antes de Processar.
A escolha vale até o fim da rodada. Siga provedores/LEIA-ME.txt.

Em Abrir rodadas.cmd, escolha Revisões → rodada 3 → Abrir rodada →
Processar. Feche a rodada, volte a Revisões e selecione a rodada 3.
Clique em Comparar rodadas e escolha Rodada 1 em Referência aprovada.
Para ver as mudanças omitidas por todas as equipes, volte às revisões
e clique em Cobertura com a rodada 3 selecionada.
Os dois pareceres já estão gravados. Confira as altas ausentes antes
de incluir qualquer mudança. O roteiro está em rodadas/LEIA-ME.txt.

Cada exercício tem seu próprio LEIA-ME.txt e subpasta dados. O guia
completo está em central/LEIA-ME.txt. Na edição portátil, use sempre os
atalhos da raiz. A pasta programa contém o aplicativo comum. Executar
o .pyzw diretamente sem indicar --pasta abre a pasta padrão do usuário.

Use somente dados sintéticos. Os projetos e relatórios locais ficam em
claro. Feche as janelas e guarde uma cópia antes de atualizar. Para
reiniciar os exemplos, extraia o ZIP original em outra pasta. O manifesto
SHA256SUMS.txt descreve o estado inicial, anterior ao uso do pacote.
"""

GUIA_PROVEDORES = """WOLF · Escolher o provedor de Variação

Abra Abrir provedores.cmd na raiz do pacote. O projeto local / rotas
tem três relatórios sintéticos aprovados e uma rodada em andamento.
A equipe dupla v1 compara exemplo → revisao usando a base histórica base.
Integridade já concluiu seu parecer. Variação ainda não reservou tentativa.

1. Abra Revisões, selecione a rodada 1 e clique em Abrir rodada.
   Em Tentativas, confira a confirmação de Integridade no WOLF local.
   A equipe gastou uma de duas tentativas. Em Consultas, o SKU-006
   ainda aguarda a resposta de Variação.
2. Antes de processar, clique em Usar alternativa. Confira a troca de
   ACP simulado para No aplicativo e a regra Robusto. A escolha é
   irreversível nesta rodada. Para experimentar, confirme a troca.
   O primeiro redirecionamento exige WOLF 0.18 ou posterior. Guarde
   o ZIP original para poder reiniciar este exercício.
3. Em Histórico, confira a decisão da supervisão. A rodada continua
   pronta com uma de duas tentativas usadas. A escolha não executou
   Variação. Se quiser testar a retomada, feche a janela e reabra
   o mesmo atalho. Volte à rodada pelo menu Revisões.
4. Clique em Processar. Em Tentativas, confira os dois recibos locais
   e o saldo esgotado. Em Consultas, confira a resposta sobre a queda
   do SKU-006 de 8 na base para 2 no relatório atual.
5. Confira os cinco achados e as outras mudanças antes de decidir.
   Em Triagem, Integridade usa Bayes e Variação usa os três vizinhos
   mais próximos. A rodada fica sob revisão. Se o prazo de cinco
   minutos vencer, use Renovar para continuar.

Para manter a escolha original de ACP simulado, use Processar sem
confirmar a troca. As duas opções rodam localmente, sem APIs externas.
O progresso fica em claro em provedores/dados. Use só dados sintéticos.
Para recomeçar, extraia o ZIP original em outra pasta.
"""

GUIA_RECIBOS = """WOLF · Respostas validadas após interrupção

Abra Abrir recibos.cmd. As duas missões aguardam conferência em Coleta.
Clique em Processar seleção para ver por que elas ainda estão bloqueadas.
Feche a seleção e escolha a missão desejada na fila.

1. Em reserva, abra Coleta. Confira o HTTP 429 de i05. A cota está pendente
   e já existe um recibo da resposta. Use Recuperar leitura e confirme.
   A primeira tentativa de i05 continua consumida. Feche o painel.
2. Em arquivo, abra Coleta. Confira i00002 e use Recuperar leitura.
   A missão usa o catálogo fictício já importado. Não precisa do CSV original.
3. Feche o aplicativo, abra o mesmo atalho e clique em Processar seleção.
   Selecione reserva e arquivo com Ctrl, informe 15 segundos e confirme.
   Confira 11 leituras em reserva e 10 em arquivo. O item SKU-002 tem
   valor zero. SKU-006 está ausente. O operador ainda deve conferir os
   relatórios antes de solicitar a aprovação.

Para recomeçar, extraia o ZIP em outra pasta. Dados sintéticos em claro.
"""

GUIA_RECUPERACAO = """WOLF · Recuperação de leituras

Abra Abrir recuperacao.cmd na raiz do pacote. No projeto leituras,
três missões fictícias foram interrompidas antes de gravar o resultado.
O controle de cota confirmou as respostas da fonte sintética.

1. Selecione a missão zero e clique em Coleta. Há duas consultas e um
   resultado. Selecione i02 e clique em Recuperar leitura. Confirme.
   Agora há dois resultados e continuam sendo duas consultas.
2. Feche o painel e clique em Processar. Confira i02 com valor 0 e dez
   leituras ao todo. A aprovação do relatório é uma decisão separada.
3. Na missão ausente, recupere i06 seguindo os mesmos passos. Ao final
   confira a ausência do valor. Ela continua distinta de zero e falha.
4. Na missão limite, recupere i05. O HTTP 429 continua contando como
   uma tentativa. O prazo de três segundos já passou. Processe e veja
   em Coleta duas tentativas para i05 e onze leituras no total.

Para medir o caminho sem recuperação, extraia o ZIP de novo em outra
pasta. Em zero, escolha Processar e confirme que aceita reler o item.
O caminho conservador reserva outra tentativa. São onze leituras ao fim.

Os dados locais ficam em claro. Use apenas os exemplos sintéticos.
As missões vencem após 365 dias. Nenhum exercício usa uma conta externa.
"""

GUIA_RODADAS = """WOLF · Conferência entre equipes

Abra Abrir rodadas.cmd na raiz do pacote. A fila local / teste traz
dois relatórios fictícios aprovados e três rodadas do mesmo par.
As aprovações e as marcas da referência são simuladas.

1. Em Revisões, selecione a rodada 3 e clique em Abrir rodada.
   Confira em Tentativas os dois recibos e o saldo de uma tentativa.
2. Clique em Processar. A consolidação usa os dois pareceres gravados.
   A rodada fica em revisão. O prazo de cinco minutos começa aqui.
3. Feche a rodada. Volte a Revisões e selecione a rodada 3.
   Clique em Comparar rodadas. Em Referência aprovada, escolha Rodada 1.
4. Confira as seis divergências e o filtro Altas ausentes. A equipe da
   rodada 1 destacou três entradas de cadastro que a rodada 3 omitiu.
   Duas receberam prioridade alta da supervisão. A entrada i04 estava
   programada. Se decidir investigar i03, selecione a linha e use
   Incluir na rodada. Confira o item e confirme a inclusão manual.
5. Em Equipes e consumo, verifique que o saldo foi preservado. A aba
   Achados mostra a inclusão sem copiar a prioridade da referência.
   Volte às revisões para conferir as demais mudanças antes de aprovar.
   Se o prazo vencer, abra a rodada, use Renovar e repita a comparação.

A rodada 2 tem as regras da primeira e os executores da terceira.
Compare a rodada 2 com a primeira para observar o efeito da troca
dos executores com as mesmas regras.

Para investigar o que ficou fora de todas as rodadas, abra Revisões,
selecione a rodada 3 já processada e clique em Cobertura. Há doze mudanças
e oito itens estáveis. Confira os três itens sem alerta. Neste exercício,
a queda de i08 e a recuperação de i09 exigem análise. O pequeno aumento
de i12 estava previsto. Selecione apenas i08 e i09 com Ctrl e clique em
Incluir seleção. Confira a confirmação e o filtro de inclusões manuais.
Os dois itens ficam sem marca humana. As duas inclusões são confirmadas
juntas. Reabra o painel e verifique que só i12 continua sem alerta.
Uma inclusão anterior de i03 não muda quais itens estão sem alerta.

O exercício guarda o progresso em claro em rodadas/dados. Use apenas
dados sintéticos. Extraia o ZIP original em outra pasta para recomeçar.
"""


def atalho(pasta, projeto):
    cmd = rf"""@echo off
setlocal DisableDelayedExpansion
python -I -B -S -c "import sys, sqlite3, tkinter; sys.exit(sys.version_info < (3,12))" >nul 2>&1
if errorlevel 1 (
  echo Para abrir o WOLF, confira se o comando python usa Python 3.12 com Tk.
  pause
  exit /b 1
)
python -I -B -S "%~dp0programa\WOLF.pyzw" --janela --pasta "%~dp0{pasta}\dados" --organizacao local --projeto {projeto}
if errorlevel 1 (
  echo Confira se o ZIP foi extraido por inteiro em uma pasta local gravavel.
  pause
  exit /b 1
)
"""
    return cmd.replace("\n", "\r\n").encode("ascii")


def _compor(raiz):
    """Os geradores só recebem destinos novos sob a pasta temporária do processo."""
    programa = empacotar.aplicativo()
    itens = {"programa/WOLF.pyzw": programa, "LEIA-ME.txt": GUIA.encode("utf8")}
    cliente = Path(__file__).with_name("consulta_portatil.py").read_bytes()
    itens["programa/consulta.py"] = cliente.replace(b"SHA_DO_APLICATIVO", sha256(programa).hexdigest().encode())
    itens["Consultar lote por MCP.cmd"] = (
        b'@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
        b'python -I -B -S "%~dp0programa\\consulta.py"\r\n'
        b'set "rc=%errorlevel%"\r\npause\r\nexit /b %rc%\r\n')
    for pasta, projeto, _, nome in ENTRADAS:
        itens[nome] = atalho(pasta, projeto)
    central = raiz / "central.zip"
    empacotar.criar(central)
    with ZipFile(central) as z:
        for nome in ("LEIA-ME.txt", "catalogo-base.csv", "catalogo-exemplo.csv", "catalogo-revisao.csv"):
            itens["central/" + nome] = z.read(nome)
    for pasta, gerar in (("lote", preparar_lote.gerar), ("coleta", preparar_coleta.gerar),
                         ("treino", preparar_treino.gerar)):
        arquivo = raiz / (pasta + ".zip")
        gerar(arquivo, **({"compactar": True} if pasta == "treino" else {}))
        with ZipFile(arquivo) as z:
            if z.testzip() or z.read("WOLF.pyzw") != programa:
                raise ValueError("Aplicativo divergente.")
            for nome in z.namelist():
                if nome.startswith("dados/") or nome == "LEIA-ME.txt" or nome.endswith(".csv"):
                    itens[f"{pasta}/{nome}"] = z.read(nome)

    demo = raiz / "demonstracao"
    preparar_demonstracao.gerar(demo)
    _incorporar(demo, programa, itens, {"Abrir demonstracao.cmd"})
    rodadas = raiz / "rodadas"
    avaliar_rodadas.executar(rodadas, programa, 0, portatil=True)
    with (rodadas / "LEIA-ME.txt").open("x", encoding="utf8") as guia:
        guia.write(GUIA_RODADAS)
    _incorporar(rodadas, programa, itens, {"anterior.csv", "atual.csv", "exercicio.py"})
    _exercicio(raiz / "provedores", programa, itens, _iniciar_provedores, GUIA_PROVEDORES,
               ("catalogo-base.csv", "catalogo-exemplo.csv", "catalogo-revisao.csv"))
    _exercicio(raiz / "recuperacao", programa, itens, _iniciar_recuperacao, GUIA_RECUPERACAO)
    _exercicio(raiz / "recibos", programa, itens, _iniciar_recibos, GUIA_RECIBOS, ("catalogo-exemplo.csv",))
    return itens


def _iniciar_provedores():
    """Executada somente na pasta temporária com o programa da distribuição."""
    from pathlib import Path
    import sys

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from packages.orchestration import fila

    assert Path(fila.__file__).is_relative_to(programa)
    f = fila.Fila("dados", "local", "rotas")
    par = "exemplo", "revisao"
    for nome in ("base", *par):
        s = f.nova(nome, arquivo=Path(f"catalogo-{nome}.csv"))
        s = f.agir(nome, "autorizar", s["pedido"])
        s = f.processar(nome, s["pedido"])
        s = f.agir(nome, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == 10
    perfis = {"integridade": dict(provedor="local", modelo="cobertura", alternativa=None,
                                  triagem="bayes:padrao", timeout=60),
              "variacao": dict(provedor="acp", modelo="robusto", alternativa="local",
                               triagem="vizinhos:k3", timeout=60)}
    f.configurar_time("dupla", perfis, 2)
    s = f.analise(*par, "criar", equipe="dupla", versao=1, base="base")
    s = f.analise(*par, "passo", pedido=s["pedido"])
    assert s["estado"] == "pronta" and s["pareceres"] == s["saldo"] == 1
    assert s["alternativa_disponivel"]["etapa"] == "variacao" and not s["redirecionamentos"]


def _iniciar_recibos():
    from pathlib import Path
    import sys
    from time import time

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from packages.orchestration import fila

    assert Path(fila.__file__).is_relative_to(programa)
    agora = int(time()) - 120
    f = fila.Fila("dados", "local", "recibos", relogio=lambda: agora)

    def interromper(ponto, item, *_):
        if ponto == "after_receipt" and item == alvo:
            raise InterruptedError

    for codigo, alvo, origem in (("arquivo", "i00002", "arquivo"), ("reserva", "i05", "antes_cota")):
        arquivo = Path("catalogo-exemplo.csv") if codigo == "arquivo" else None
        s = f.nova(codigo, arquivo=arquivo, duracao=365 * 86400)
        s = f.agir(codigo, "autorizar", s["pedido"])
        try:
            f.agir(codigo, "avancar", s["pedido"], corte=interromper)
        except InterruptedError:
            r = f.coleta(codigo)["recuperavel"]
            assert (r["item"], r["origem"], r["numero"]) == (alvo, origem, 1)
        else:
            raise AssertionError("Faltou o corte após validar a resposta.")
    assert all(not m["elegivel"] and m["leitura_recuperavel"] for m in f.planejar_lote())


def _iniciar_recuperacao():
    from pathlib import Path
    import sys
    from time import time

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from packages.orchestration import fila

    assert Path(fila.__file__).is_relative_to(programa)
    agora = int(time()) - 120
    f = fila.Fila("dados", "local", "leituras", relogio=lambda: agora)

    def interromper(ponto, item, *_):
        if ponto == "before_commit" and item == alvo:
            raise InterruptedError

    for codigo, alvo, qualidade in (("zero", "i02", "known"), ("ausente", "i06", "missing"),
                                    ("limite", "i05", "rate_limited")):
        fonte = "transitoria" if codigo == "limite" else "nenhuma"
        s = f.nova(codigo, fonte=fonte, duracao=365 * 86400)
        s = f.agir(codigo, "autorizar", s["pedido"])
        try:
            f.agir(codigo, "avancar", s["pedido"], corte=interromper)
        except InterruptedError:
            r = f.coleta(codigo)["recuperavel"]
            assert (r["item"], r["leitura"], r["numero"]) == (alvo, qualidade, 1)
        else:
            raise AssertionError("Faltou a interrupção.")
        agora += 20


def _exercicio(pasta, programa, itens, iniciar, guia, catalogos=()):
    pasta.mkdir()
    (pasta / "WOLF.pyzw").write_bytes(programa)
    for nome in catalogos:
        (pasta / nome).write_bytes(itens["central/" + nome])
    env = dict.fromkeys(("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    script = getsource(iniciar) + f"\n{iniciar.__name__}()"
    subprocess.run([sys.executable, "-I", "-B", "-S", "-c", script], cwd=pasta, env=env, capture_output=True,
                   stdin=subprocess.DEVNULL, timeout=180, check=True)
    (pasta / "LEIA-ME.txt").write_text(guia, encoding="utf8")
    _incorporar(pasta, programa, itens, set())


def _incorporar(demo, programa, itens, ignorados):
    """Inclui só a instrução e o estado do projeto recém-preparado."""
    if (demo / "WOLF.pyzw").read_bytes() != programa:
        raise ValueError("Aplicativo divergente.")
    h = "[0-9a-f]{64}"
    controle = rf"controle\.v1|indice\.sqlite|controle\.runner\.sqlite|turno-{h}\.runner\.sqlite"
    if demo.name in ("recuperacao", "recibos"):
        controle += rf"|cotas-{h}\.sqlite"
    missao = rf"{h}/{h}/(?:missao\.sqlite|(?:fila|missao\.sqlite)\.runner\.sqlite)"
    for arq in demo.rglob("*"):
        if arq.is_symlink() or arq.is_junction() or not arq.resolve().is_relative_to(demo):
            raise ValueError("Redirecionamento na demonstração.")
        if arq.is_dir():
            continue
        nome = arq.relative_to(demo).as_posix()
        if not arq.is_file() or arq.stat().st_nlink != 1:
            raise ValueError("Arquivo irregular na demonstração.")
        if nome == "LEIA-ME.txt" or re.fullmatch(rf"dados/projeto-{h}/(?:{controle}|{missao})", nome):
            itens[demo.name + "/" + nome] = arq.read_bytes()
        elif nome != "WOLF.pyzw" and nome not in ignorados and not (
                nome.endswith(".csv") and itens.get("central/" + nome) == arq.read_bytes()):
            raise ValueError("Arquivo inesperado na demonstração.")


def _verificar_provedores(consultar, linhas):
    def executar(*args):
        return consultar("provedores", "rotas", *args)

    def origens():
        fontes = {}
        for nome in ("base", "exemplo", "revisao"):
            m = executar("ver", nome)
            fontes[nome] = {k: m[k] for k in ("estado", "pedido", "resultados", "leituras", "trilha")}
        return fontes

    assert {m["codigo"] for m in linhas} == {"base", "exemplo", "revisao"}
    assert all(m["estado"] == "concluida" and m["confirmados"] == m["leituras"] == 10 for m in linhas)
    fontes = origens()
    par = ("exemplo", "revisao")
    inicial = executar("analise", *par)
    assert inicial["estado"] == "pronta" and inicial["rodada"] == 1 and inicial["validade"] is None
    assert inicial["teto"] == 2 and inicial["saldo"] == 1 and inicial["proximo_provedor"] == "acp"
    assert inicial["alternativa_disponivel"] == dict(etapa="variacao", de="acp", para="local",
                                                     modelo="robusto", timeout=60)
    primeira, = inicial["tentativas"]
    assert primeira["recibo"] and primeira["etapa"] == "integridade" and primeira["modelo"] == "cobertura"
    pergunta, = inicial["consultas"]
    assert pergunta["item"] == "SKU-006" and pergunta["estado"] == "pendente"
    # Somente a cópia de verificação recebe a escolha irreversível e o segundo parecer.
    troca = executar("analise", *par, "redirecionar", "--rodada", "1", "--etapa", "variacao",
                     "--pedido", inicial["pedido"])
    assert troca["estado"] == "pronta" and troca["proximo_provedor"] == "local" and troca["saldo"] == 1
    assert troca["pedido"] != inicial["pedido"] and troca["tentativas"] == [primeira]
    assert troca["consultas"] == [pergunta] and troca["alternativa_disponivel"] is None
    final = executar("analise", *par, "processar", "--pedido", troca["pedido"])
    assert final["estado"] == "revisao" and final["saldo"] == 0 and final["pareceres"] == 2
    assert final["perfis"] == inicial["perfis"] and final["redirecionamentos"] == troca["redirecionamentos"]
    anterior, segunda = final["tentativas"]
    assert anterior == primeira and segunda["etapa"] == "variacao" and segunda["modelo"] == "robusto"
    assert [t["triagem"] for t in final["tentativas"]] == ["bayes:padrao", "vizinhos:k3"]
    assert all(t["executor"] == "wolf-local" and t["estado"] == t["estado_triagem"] == "confirmada"
               and t["reserva"] and t["recibo"] for t in final["tentativas"])
    resposta, = final["consultas"]
    assert resposta["estado"] == "respondida" and resposta["item"] == "SKU-006"
    assert resposta["valor_base"] == 8 and resposta["depois"] == 2
    assert len(final["achados"]) == 5 and {a["item"] for a in final["achados"]} == {
        "SKU-003", "SKU-005", "SKU-006", "SKU-007", "SKU-009"}
    assert final["leituras"] == final["chamadas_externas"] == 0 and origens() == fontes


def _verificar_recibos(consultar):
    def executar(*args):
        return consultar("recibos", "recibos", *args)

    pedidos = []
    for codigo, origem in (("reserva", "antes_cota"), ("arquivo", "arquivo")):
        c = executar("coleta", codigo)
        r = c["recuperavel"]
        assert r["origem"] == origem and c["pendentes"] == int(codigo == "reserva")
        s = executar("recuperar-leitura", codigo, "--pedido", c["pedido"], "--comprovante", r["comprovante"])
        assert s["pedido"] != c["pedido"] and s["leituras"] == c["leituras"]
        pedidos.extend(("--missao", codigo, s["pedido"]))
    assert executar("cotas")["pendentes"] == 0
    lote = executar("executar-lote", *pedidos, "--espera", "15")
    assert lote["motivo"] == "concluida"
    assert {m["codigo"]: m["leituras"] for m in lote["missoes"]} == {"reserva": 11, "arquivo": 10}
    for m in lote["missoes"]:
        s = executar("ver", m["codigo"])
        assert s["estado"] == "aprovacao" and len(s["resultados"]) == 10
        assert s["resultados"][1]["value"] == 0 and s["resultados"][5]["quality"] == "missing"
        assert sum(e.get("acao") == "recuperar_leitura" for e in s["trilha"]) == 1


def _verificar_recuperacao(consultar):
    def executar(*args):
        return consultar("recuperacao", "leituras", *args)

    for codigo, item, numero, leitura in (("zero", "i02", 2, "known"), ("ausente", "i06", 6, "missing"),
                                          ("limite", "i05", 5, "rate_limited")):
        c = executar("coleta", codigo)
        r = c["recuperavel"]
        assert (r["item"], r["leitura"], c["leituras"], c["confirmados"]) == (item, leitura, numero, numero - 1)
        s = executar("recuperar-leitura", codigo, "--pedido", c["pedido"], "--comprovante", r["comprovante"])
        assert s["leituras"] == numero and s["pedido"] != c["pedido"]
        assert s["proximo"] == r["proximo"] and s["trilha"][-1]["acao"] == "recuperar_leitura"
        fim = executar("processar", codigo, "--pedido", s["pedido"])
        assert fim["estado"] == "aprovacao" and fim["leituras"] == (11 if codigo == "limite" else 10)
        assert fim["resultados"][1] == dict(item="i02", quality="known", value=0)
        assert fim["resultados"][5] == dict(item="i06", quality="missing", value=None)
        assert len({x["item"] for x in fim["resultados"]}) == len(fim["resultados"]) == 10


def _verificar(conteudo, pasta):
    env = dict.fromkeys(("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    with ZipFile(BytesIO(conteudo)) as z:
        if z.testzip() is not None or len(set(z.namelist())) != len(z.namelist()):
            raise ValueError("ZIP inválido.")
        for nome in z.namelist():
            alvo = pasta / nome
            if not re.fullmatch(r"[a-zA-Z0-9_./ -]+", nome) or not alvo.resolve().is_relative_to(pasta):
                raise ValueError("Nome inválido.")
            alvo.parent.mkdir(exist_ok=True, parents=True)
            with alvo.open("xb") as f:
                f.write(z.read(nome))

    def consultar(grupo, projeto, *args):
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "programa/WOLF.pyzw", "--pasta",
                            f"{grupo}/dados", "--organizacao", "local", "--projeto", projeto, *args],
                           cwd=pasta, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=120, check=True)
        return json.loads(r.stdout)

    exemplo = subprocess.run([sys.executable, "-I", "-B", "-S", "programa/consulta.py"], env=env, cwd=pasta,
                             capture_output=True, timeout=110, stdin=subprocess.DEVNULL, check=True)
    if b"4 de 10 confirmados" not in exemplo.stdout or b"i02    0" not in exemplo.stdout or b"i05" in exemplo.stdout:
        raise ValueError("Recibos da consulta MCP divergentes.")
    print("OK MCP 4/10")
    for grupo, projeto, total, _ in ENTRADAS:
        linhas = consultar(grupo, projeto, "listar")
        if len(linhas) != total:
            raise ValueError("Contagem inicial divergente.")
        if grupo == "provedores":
            _verificar_provedores(consultar, linhas)
        if grupo == "recuperacao":
            _verificar_recuperacao(consultar)
        if grupo == "recibos":
            _verificar_recibos(consultar)
        if grupo == "lote" and {m["codigo"]: m["confirmados"] for m in linhas} != {
                "batch-01": 4, "catalogo": 2, "pendente": 0}:
            raise ValueError("Estado inicial divergente.")
        if grupo == "rodadas":
            assert all(m["estado"] == "concluida" for m in linhas)
            par = ("anterior", "atual")
            pronta = consultar(grupo, projeto, "analise", *par)
            assert pronta["rodada"] == 3 and pronta["estado"] == "pronta" and pronta["validade"] is None
            assert pronta["pareceres"] == 2 and pronta["saldo"] == 1 and pronta["etapas"]["consolidacao"] == "pronta"
            # Só a cópia descartável é consolidada. A distribuição aguarda o comando do usuário.
            s = consultar(grupo, projeto, "analise", *par, "processar", "--pedido", pronta["pedido"])
            assert s["estado"] == "revisao" and s["tentativas"] == pronta["tentativas"] and s["saldo"] == 1
            r = consultar(grupo, projeto, "comparar-rodadas", *par, "1", "3")
            assert r["resumo"]["divergentes"] == 6 and r["resumo"]["altas_ausentes"] == 2
            assert {l["item"] for l in r["linhas"] if l["alta_ausente"] and l["incluivel"]} == {"i03", "i04"}
            c = consultar(grupo, projeto, "cobertura", *par, "3", "--pedido", s["pedido"])
            assert c["rodadas"] == [1, 2, 3] and c["resumo"]["mudancas"] == 12
            assert {l["item"] for l in c["linhas"] if l["situacao"] == "sem_alerta"} == {"i08", "i09", "i12"}
            t = consultar(grupo, projeto, "analise", *par, "incluir-lote", "--item", "i08", "--item", "i09",
                          "--pedido", c["pedido"])
            assert t["inclusoes"] == 2 and t["tentativas"] == pronta["tentativas"]
            conferir = consultar(grupo, projeto, "cobertura", *par, "3", "--pedido", t["pedido"])
            assert conferir["resumo"]["manuais"] == 2 and conferir["resumo"]["sem_alerta"] == 1
            assert linhas == consultar(grupo, projeto, "listar")
        print("OK", grupo, total)


def gerar(destino):
    if (not __debug__ or destino.suffix.lower() != ".zip" or destino.exists()
            or PureWindowsPath(destino).drive.startswith("\\\\") or destino.resolve().is_relative_to(empacotar.ROOT)
            or any(p.is_symlink() or p.is_junction() for p in (destino, *destino.absolute().parents))):
        raise ValueError("Use verificações ativas e um novo ZIP local fora do repositório.")
    with TemporaryDirectory(prefix="wolf-portatil-") as tmp:
        raiz = Path(tmp).resolve()
        itens = _compor(raiz)
        memoria = BytesIO()
        with ZipFile(memoria, "w") as z:
            for nome, dados in sorted(itens.items()):
                empacotar.incluir(z, nome, dados)
            empacotar.incluir(z, "SHA256SUMS.txt", "".join(
                f"{sha256(dados).hexdigest()}  {nome}\n" for nome, dados in sorted(itens.items())))
        dados = memoria.getvalue()
        _verificar(dados, raiz / "copia verificada")
    with destino.open("xb") as f:
        f.write(dados)
    print("Portatil", sha256(dados).hexdigest())


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    try:
        gerar(p.parse_args().destino)
    except (AssertionError, OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        p.error("Verificação incompleta. Confira o ambiente, os exemplos e o novo destino fora do repositório.")
