"""Um processo de curta duração por recibo. Só o Estúdio coordena a próxima etapa."""
from base64 import b64decode, b64encode
from contextlib import contextmanager
import json
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep

from wolf_engine import WorkerBusy, exclusive_worker
from packages.providers import assinaturas
from packages.memory import memoria_livre
from packages.security import protecao_local
from packages.orchestration.piloto import ErroMesa

_INICIO = ("import sys; sys.path.insert(0, sys.argv[1]); "
           "from packages.orchestration.turno import principal; principal()")
_LIMITE = 4 * 1024 * 1024
_OCUPADO = "Há uma resposta em andamento. Aguarde e atualize o histórico."


@contextmanager
def posse(catalogo, seq):
    # Até oito agentes, recibos consecutivos e um único lote pendente por catálogo.
    # As travas são liberadas pelo SO mesmo na queda do auxiliar.
    base = catalogo.arquivo.with_suffix(f".turno-{seq % 8}")
    arquivo = base.with_name(base.name + ".runner.sqlite")
    if arquivo.is_symlink() or (arquivo.exists() and (not arquivo.is_file() or arquivo.stat().st_nlink != 1)):
        raise ErroMesa("Trava do turno inválida.")
    with exclusive_worker(base):
        yield


def ativo(catalogo, seq):
    try:
        with posse(catalogo, seq):
            return False
    except WorkerBusy:
        return True


def _local(operacao):
    # Somente operações locais curtas podem disputar a trava do índice do projeto.
    prazo = monotonic() + 8
    while True:
        try:
            return operacao()
        except WorkerBusy:
            if monotonic() >= prazo:
                raise
            sleep(.05)


def _enviar(controle, seq, pacote):
    raiz = str(Path(__file__).resolve().parents[2])
    dados = json.dumps([str(controle.catalogo.arquivo.parent), seq, b64encode(pacote).decode()]).encode()
    if len(dados) > _LIMITE:
        raise ErroMesa("Pedido muito grande.")
    with subprocess.Popen([sys.executable, "-I", "-B", *([] if sys.platform == "linux" else ["-S"]), "-c", _INICIO, raiz],
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=assinaturas._ambiente(),
                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            proc.stdin.write(len(dados).to_bytes(4, "big") + dados)
            proc.stdin.flush()
            while proc.poll() is None:
                if controle.parar.wait(.1):
                    proc.stdin.write(b"!")
                    proc.stdin.flush()
                    break
        finally:
            proc.stdin.close()
    # A única fonte de resultado é o SQLite, inclusive se o processo cair após o commit.


def executar(controle, seq, prompt, versao, lote):
    controle._checar()
    with controle.escrita, controle.catalogo._abrir(False) as db:
        material = memoria_livre._material(db, seq)
        pacote = protecao_local.selar(memoria_livre._bytes([prompt, versao, lote]), b"turno:" + material)
    _enviar(controle, seq, pacote)
    with controle.escrita, controle.catalogo._abrir(False) as db:
        linha = db.execute("""SELECT m.resultado,t.entrada,t.saida FROM passos_memoria m
                              JOIN turnos_livres t USING(seq) WHERE seq=? AND t.estado='confirmada'""",
                           (seq,)).fetchone()
        if not linha or memoria_livre._material(db, seq) != material:
            raise ErroMesa("Resposta sem confirmação.")
        texto, proximo = memoria_livre._ler(linha[0], material)
        return texto, proximo, linha[1], linha[2]


def processar(controle, seq, pacote):
    from packages.agents.livre import _cliente, _exigir, _MUDOU
    from packages.providers.config_modelos import APIS, HTTP, configuracao

    def iniciar():
        with controle.escrita, controle.catalogo.fila._conexao("operar"), controle.catalogo._abrir(True) as db:
            material = memoria_livre._material(db, seq)
            prompt, versao, lote = memoria_livre._ler(pacote, b"turno:" + material)
            # Outro especialista do mesmo lote pode ter confirmado antes da nossa partida.
            atual = db.execute("SELECT versao FROM origem").fetchone()[0]
            confirmadas = db.execute("""SELECT count(*) FROM turnos_livres
                WHERE estado='confirmada' AND seq IN (SELECT value FROM json_each(?))""",
                                      (json.dumps(lote),)).fetchone()[0]
            _exigir(seq in lote and atual == versao + confirmadas, _MUDOU)
            provedor, modelo = db.execute("""SELECT provedor,modelo FROM turnos_livres
                                             JOIN provedores_livres USING(seq) WHERE seq=?""", (seq,)).fetchone()
            controle._checar()
            extras = {}
            if provedor in HTTP or provedor in ("codex", "claude-code", "antigravity"):
                # A autorização original está no pedido cifrado, inclusive após uma retomada.
                rodada, canal, alvo, blob, agente = db.execute("""
                    SELECT c.rodada,c.canal,c.alvo,c.pedido,m.agente FROM conversas_livres c
                    JOIN passos_memoria m USING(rodada) WHERE m.seq=?""", (seq,)).fetchone()
                contexto = memoria_livre._contexto(db, "pedido", canal, alvo, rodada)
                perfil = memoria_livre._ler(blob, contexto)["pedido"]["perfis"][agente]
                _exigir(perfil["provedor"] == provedor and perfil["modelo"] == modelo
                        and (provedor not in APIS or perfil.get("pago") is True), _MUDOU)
                if provedor in HTTP:
                    extras["conexao"] = configuracao(provedor, revisao=perfil["revisao"], reservar=True,
                                                    recibo=sha256(material).hexdigest())
                elif "conta" in perfil:
                    from functools import partial
                    from packages.providers.config_modelos import conferir_conta
                    extras["conferir"] = partial(conferir_conta, provedor, perfil["conta"])
            memoria_livre.iniciar(db, seq)
            return material, provedor, modelo, prompt, extras

    with posse(controle.catalogo, seq):
        material, provedor, modelo, prompt, extras = _local(iniciar)
        _, responder = _cliente(provedor)
        texto, proximo, entrada, saida = responder(prompt, modelo, controle.parar, **extras)
        _local(lambda: controle._fechar(seq, entrada, saida, confirmado=True, texto=texto,
                                       proximo=proximo, material=material))


def principal():
    from packages.orchestration.piloto import _FilaPiloto, _ESCOPO
    from packages.agents.catalogo_grupos import Catalogo
    from packages.providers.ia import Homologacao
    from packages.agents.livre import ConversaLivre

    def receber(n):
        dados = bytearray()
        while len(dados) < n:
            bloco = os.read(0, n - len(dados))
            if not bloco:
                raise EOFError
            dados.extend(bloco)
        return dados

    tamanho = int.from_bytes(receber(4), "big")
    if not 0 < tamanho <= _LIMITE:
        raise ValueError
    pasta, seq, cifrado = json.loads(receber(tamanho))
    fila = _local(lambda: _FilaPiloto(pasta, *_ESCOPO, existente=True))
    controle = ConversaLivre(Catalogo(fila), Homologacao(fila))

    def vigiar():
        # EOF significa perda do processo principal. Só o botão Parar envia '!'.
        try:
            if os.read(0, 1) == b"!":
                controle.parar.set()
        except OSError:
            pass

    Thread(target=vigiar, daemon=True).start()
    processar(controle, seq, b64decode(cifrado, validate=True))
