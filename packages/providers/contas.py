"""Vínculos por agente e prova opcional do Qwen3 local, sem nuvem."""
import argparse
from dataclasses import asdict
import getpass
from hashlib import file_digest, sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from packages.security import acesso
from packages.providers.consumo import Consumo, Rota, _exigir, _hash, _json, _numero
from packages.orchestration.fila import Fila


_ORIGINAL = '0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0'
_MODELO = "qwen3:4b-instruct"
_LOCAL = Path("manifests/registry.ollama.ai/library/qwen3/4b-instruct")


def _arquivo(arquivo, teto):
    _exigir(arquivo.is_absolute() and not arquivo.drive.startswith("\\\\") and ".." not in arquivo.parts)
    _exigir(not any(p.is_symlink() or p.is_junction() for p in (arquivo, *arquivo.parents)))
    _exigir(arquivo.is_file() and 0 < arquivo.stat().st_size <= teto)


def _modelo(pasta, destino=None):
    """Só o manifesto aprovado, com camadas exatas. Não executa nem baixa um modelo."""
    origem = pasta / "blobs" / ("sha256-" + _ORIGINAL)
    _arquivo(origem, 8192)
    conteudo = origem.read_bytes()
    _exigir(sha256(conteudo).hexdigest() == _ORIGINAL)
    manifesto = json.loads(conteudo)
    if destino:
        (destino / "blobs").mkdir(parents=True)
    for parte in manifesto["layers"] + [manifesto["config"]]:
        digest = parte["digest"]
        _exigir(re.fullmatch("sha256:[0-9a-f]{64}", digest))
        nome = digest.replace(":", "-")
        blob = pasta / "blobs" / nome
        _arquivo(blob, parte["size"])
        _exigir(blob.stat().st_size == parte["size"])
        if destino:
            with blob.open("rb") as f, (destino / "blobs" / nome).open("xb") as g:
                shutil.copyfileobj(f, g)
            blob = destino / "blobs" / nome
        with blob.open("rb") as f:
            _exigir("sha256:" + file_digest(f, "sha256").hexdigest() == digest)
    if destino:
        (destino / _LOCAL).parent.mkdir(parents=True)
        (destino / _LOCAL).write_bytes(conteudo)
    return dict(modelo=_MODELO, manifesto=_ORIGINAL, camadas=len(manifesto["layers"]))


def _local(porta, caminho, pedido=None):
    canal = HTTPConnection("127.0.0.1", porta, timeout=120)
    try:
        canal.request("POST" if pedido else "GET", "/api/" + caminho, _json(pedido) if pedido else None,
                      headers={"Content-Type": "application/json"})
        resposta = canal.getresponse()
        _exigir(resposta.status == 200)
        return json.loads(resposta.read(65536))
    finally:
        canal.close()


def _isolar(proc):
    import ctypes as c
    from ctypes import wintypes as w
    biblioteca = c.WinDLL("kernel32")
    biblioteca.CreateJobObjectW.restype = w.HANDLE
    job = w.HANDLE(biblioteca.CreateJobObjectW(None, None))
    _exigir(job.value)
    try:
        dados = c.create_string_buffer(144)
        w.DWORD.from_buffer(dados, 16).value = 0x2000
        _exigir(c.sizeof(w.HANDLE) == 8 and
                biblioteca.SetInformationJobObject(job, 9, c.byref(dados), c.sizeof(dados)) and
                biblioteca.AssignProcessToJobObject(job, w.HANDLE(proc._handle)))
        return lambda: biblioteca.CloseHandle(job)
    except BaseException:
        biblioteca.CloseHandle(job)
        raise


def provar_ollama(pasta, executavel, soma):
    """Uma cópia do modelo e um executável previamente conferido. Nenhum texto do usuário."""
    _arquivo(executavel, 512 * 1024 * 1024)
    with executavel.open("rb") as f:
        _exigir(file_digest(f, "sha256").hexdigest() == soma ==
                "617acbf666264a4cce56b068280261f3e21eda9cc8983dee124c3a2791c6d00f")
    with TemporaryDirectory() as d:
        tmp = Path(d)
        resultado = _modelo(pasta, tmp / "modelos")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        ambiente = dict.fromkeys(("USERPROFILE", "HOME", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA"), d)
        ambiente.update(SystemRoot=os.environ["SystemRoot"], OLLAMA_HOST="127.0.0.1:" + str(porta),
                        OLLAMA_MODELS=str(tmp / "modelos"), OLLAMA_NO_CLOUD="1", OLLAMA_NOHISTORY="1",
                        OLLAMA_NOPRUNE="1", OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1",
                        CUDA_VISIBLE_DEVICES="-1", GGML_VK_VISIBLE_DEVICES="-1")
        proc = subprocess.Popen([str(executavel), "serve"], env=ambiente, cwd=d, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        finalizar = None
        try:
            finalizar = _isolar(proc)
            for _ in range(20):
                _exigir(proc.poll() is None)
                try:
                    resultado["versao"] = _local(porta, "version")["version"]
                    break
                except ConnectionRefusedError:
                    time.sleep(.1)
            _exigir(resultado.get("versao") == "0.40.22")
            modelos = _local(porta, "tags")["models"]
            _exigir(len(modelos) == 1 and modelos[0]["digest"] == _ORIGINAL)
            testes = []
            for i, (valores, esperado) in enumerate([([12, 7, -3, -2], 14), ([9, -4, -5], 0), ([5, -8], -3)]):
                inicio = time.perf_counter_ns()
                direto = sum(valores)
                ns = time.perf_counter_ns() - inicio
                pedido = dict(model=_MODELO, stream=False, keep_alive=0 if i == 2 else "1m",
                              prompt="Some os inteiros desta lista. Responda APENAS o inteiro: " + _json(valores),
                              options=dict(temperature=0, seed=42, num_ctx=1024, num_predict=20,
                                           num_thread=2, num_gpu=0))
                inicio = time.perf_counter_ns()
                r = _local(porta, "generate", pedido)
                ms = round((time.perf_counter_ns() - inicio) / 1e6, 1)
                _exigir(r.get("done") is True and r.get("model") == _MODELO)
                testes.append(dict(local_ns=ns, local_ok=direto == esperado, ollama_ms=ms,
                                   ollama_ok=r["response"].strip() == str(esperado),
                                   entrada=r.get("prompt_eval_count"), saida=r.get("eval_count")))
            return dict(resultado, testes=testes)
        finally:
            if finalizar:
                finalizar()
            elif proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=20)


_TABELA = """CREATE TABLE vinculos(
    escopo TEXT PRIMARY KEY, versao INTEGER NOT NULL, titular TEXT NOT NULL, identidade TEXT NOT NULL,
    solicitante TEXT NOT NULL, revisor TEXT, evidencia TEXT, estado TEXT NOT NULL) STRICT"""

_PERMISSOES = {"propor": "operar", "atestar": "decidir", "revogar": "decidir", "estado": "ler",
               "limitar": "configurar", "consumo": "auditar", "conciliar": "auditar"}


class _Livro(Consumo):
    def __init__(self, fila, autorizacao, verificar):
        super().__init__(fila.pasta.parent, fila.escopo[0], relogio=fila.relogio)
        self.fila = fila
        self.autorizacao = autorizacao
        self.verificar = verificar
        self.usuario = fila._sessao.nome

    def _politica(self, db, agora, escopo):
        from packages.enterprise.implantacao import exigir
        exigir(self.fila, self.autorizacao)
        _exigir(db.execute("PRAGMA user_version").fetchone()[0] == 2)
        _exigir(db.execute("SELECT 1 FROM vinculos WHERE escopo=?", (self._escopo(escopo),)).fetchone())
        return super()._politica(db, agora, escopo)

    def _titular(self, v, p):
        _exigir(v["estado"] == "ativa" and v["versao"] == p["revisao"] and
                self.usuario == v["titular"] and callable(self.verificar))
        _exigir(self.ativo(v["titular"], "operador") == v["solicitante"] and
                self.ativo(v["revisor"], "supervisor") == json.loads(v["evidencia"])["revisor"])
        rota, = json.loads(p["rotas"])
        return rota

    def _verificar_vinculo(self, v, p):
        rota = self._titular(v, p)
        # A sonda é do controlador, nunca um campo aceito no JSON do agente.
        _validar_prova(rota, v["identidade"], self.verificar(dict(rota)))

    def ativo(self, pessoa, papel):
        linha = self.autorizacao.execute("SELECT revisao FROM operadores WHERE ativo=1 AND nome=? AND papel=?",
                                         (pessoa, papel)).fetchone()
        _exigir(linha)
        return _hash(pessoa, papel, linha[0])


def _digest(s):
    _exigir(type(s) is str and re.fullmatch("[0-9a-f]{64}", s))
    return s


def _validar_prova(rota, identidade, prova):
    campos = ("conta", "modelo", "provedor", "modalidade")
    _exigir(type(prova) is dict and prova.keys() == {*campos, "disponivel", "identidade", "modalidade_validada"})
    _exigir(all(prova[c] == rota[c] for c in campos))
    _exigir(prova["disponivel"] is True and prova["modalidade_validada"] is True
            and _digest(prova["identidade"]) == identidade)


def _identidade(escopo, rota, email):
    _exigir(type(email) is str and re.fullmatch(r"[^@\s]{1,128}@[^@\s]{1,128}", email))
    return _hash("titular-v1", *escopo, rota["provedor"], rota["conta"], email)


def _assinatura(escopo, rota):
    """Descarta a identidade logo após derivar o vínculo. Não aciona inferência."""
    from packages.providers import assinaturas, claude
    _exigir(rota["modalidade"] == "assinatura")
    provedor = rota["provedor"]
    if provedor == "codex":
        email, modelos = assinaturas.modelos_chatgpt(identificar=True)
    elif provedor == "claude-code":
        with TemporaryDirectory(prefix="wolf-titular-") as local:
            email = claude._conta(claude._cliente(), local, claude._ambiente())
            modelos = claude._ALIASES
    else:
        # Login e cotas do Antigravity não comprovam o plano nem o titular.
        raise ValueError("Cliente sem prova de modalidade.")
    _exigir(rota["modelo"] in modelos)
    identidade = _identidade(escopo, rota, email)
    return dict(provedor=provedor, modelo=rota["modelo"], conta=rota["conta"], identidade=identidade,
                modalidade="assinatura", disponivel=True, modalidade_validada=True)


class Contas:
    """Usa sessões do projeto. Somente a integração confiável oferece a sonda da conta ativa."""

    def __init__(self, fila, *, verificar=None):
        self.fila = fila
        self.verificar = verificar

    @classmethod
    def assinaturas(cls, fila):
        return cls(fila, verificar=lambda rota: _assinatura(fila.escopo, rota))

    def executar(self, pedido):
        _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
        op = pedido["acao"]
        _exigir(op in _PERMISSOES)
        with self.fila._conexao(_PERMISSOES[op], "conta_" + op) as indice:
            _exigir(acesso.protegido(indice) and self.fila._sessao is not None)
            livro = _Livro(self.fila, indice, self.verificar)
            projeto = self.fila.escopo[1]
            if op in ("limitar", "consumo"):
                filtro = pedido.get("filtro", {})
                _exigir(type(filtro) is dict)
                if projeto != "administracao":
                    _exigir("projeto" not in filtro)
                    filtro = dict(filtro, projeto=projeto)
                if op == "limitar":
                    _exigir(pedido.keys() <= {"acao", "periodo", "turnos", "tokens", "micros", "filtro"})
                    livro.limitar(pedido["periodo"], pedido["turnos"], tokens=pedido.get("tokens"),
                                  micros=pedido.get("micros"), **filtro)
                else:
                    _exigir(pedido.keys() <= {"acao", "filtro"})
                return livro.consolidar(**filtro)
            escopo = (projeto, pedido["grupo"], pedido["agente"])
            chave = livro._escopo(escopo)
            with livro._db() as (db, agora):
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    _exigir(op == "propor")
                    db.execute(_TABELA)
                    db.execute("PRAGMA user_version=2")
                p = db.execute("SELECT * FROM politicas WHERE escopo=?", (chave,)).fetchone()
                v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
                campos = {"acao", "grupo", "agente"}
                if op == "conciliar":
                    _exigir(self.fila._sessao.papel == "auditor" and v and p)
                    _exigir(pedido.keys() == campos | {"missao", "chave", "versao", "conta", "provedor",
                                                       "referencia", "micros", "tokens", "confirmar"})
                    _exigir(pedido["confirmar"] is True)
                    recibo = livro._id(escopo, pedido["missao"], pedido["chave"])
                    r = db.execute("SELECT politica FROM recibos WHERE id=?", (recibo,)).fetchone()
                    # A política pode ter vencido após o envio. Conciliar nunca a reativa.
                    _exigir(r and r[0] == _numero(pedido["versao"], 1))
                    livro._conciliar(db, recibo, pedido["conta"], pedido["provedor"],
                                     _digest(pedido["referencia"]), pedido["micros"], pedido["tokens"])
                    return livro._publico(db.execute("SELECT * FROM recibos WHERE id=?", (recibo,)).fetchone())
                if op == "estado":
                    _exigir(pedido.keys() == campos and v and p)
                    estado = v["estado"]
                    if not p["validade"] or p["revisao"] != v["versao"]:
                        estado = "revogada"
                    elif p["validade"] <= agora:
                        estado = "expirada"
                    rota, = json.loads(p["rotas"])
                    return dict(estado=estado, versao=p["revisao"], validade=p["validade"], rota=rota,
                                titularidade="revisada" if v["evidencia"] else "pendente",
                                disponibilidade_atual=None)
                campos.add("versao")
                versao = _numero(pedido["versao"])
                _exigir(versao == (p["revisao"] if p else 0))
                nome = livro.usuario
                if op in ("propor","atestar") and pedido.get("consultar_cliente") is True:
                    _exigir(callable(self.verificar) and "prova" not in pedido and "identidade" not in pedido)
                    pedido = dict(pedido)
                    pedido.pop("consultar_cliente")
                    if op == "propor":
                        rota = asdict(Rota(**pedido["rota"]))
                    else:
                        _exigir(p and v and nome != v["titular"] and v["estado"] == "pendente")
                        rota, = json.loads(p["rotas"])
                    _exigir(rota["modalidade"] == "assinatura")
                    prova = self.verificar(dict(rota))
                    _validar_prova(rota, prova["identidade"], prova)
                    if op == "propor":
                        pedido["identidade"] = prova["identidade"]
                    else:
                        pedido["prova"] = prova
                if op == "propor":
                    _exigir(pedido.keys() == campos | {"rota", "identidade", "validade"})
                    _exigir(not p or (v and (p["validade"] <= agora or v["estado"] == "pendente")
                                       and (p["validade"] <= agora or nome == v["titular"])))
                    rota = Rota(**pedido["rota"])
                    _exigir(rota.disponivel and re.fullmatch("ref-[a-f0-9]{16}", rota.conta))
                    validade = _numero(pedido["validade"], agora + 1, agora + 31 * 86400)
                    db.execute("INSERT OR REPLACE INTO politicas VALUES(?,?,?,?,0)",
                               (chave, versao + 1, _json([asdict(rota)]), validade))
                    db.execute("INSERT OR REPLACE INTO vinculos VALUES(?,?,?,?,?,NULL,NULL,'pendente')",
                               (chave, versao + 1, nome, _digest(pedido["identidade"]), livro.ativo(nome,"operador")))
                    estado = "pendente"
                elif op == "atestar":
                    _exigir(pedido.keys() == campos | {"prova", "evidencia"} and v and p and
                            v["estado"] == "pendente" and p["validade"] > agora and nome != v["titular"])
                    _exigir(livro.ativo(v["titular"], "operador") == v["solicitante"])
                    rota, = json.loads(p["rotas"])
                    _validar_prova(rota, v["identidade"], pedido["prova"])
                    evidencia = _json(dict(revisor=livro.ativo(nome, "supervisor"),
                                           documento=_digest(pedido["evidencia"]), instante=agora))
                    db.execute("UPDATE vinculos SET revisor=?,evidencia=?,estado='ativa',versao=? WHERE escopo=?",
                               (nome, evidencia, versao + 1, chave))
                    db.execute("UPDATE politicas SET revisao=revisao+1 WHERE escopo=?", (chave,))
                    estado = "ativa"
                else:
                    _exigir(pedido.keys() == campos and v and p)
                    db.execute("UPDATE vinculos SET estado='revogada',versao=? WHERE escopo=?", (versao+1, chave))
                    db.execute("UPDATE politicas SET validade=0,revisao=revisao+1 WHERE escopo=?", (chave,))
                    estado = "revogada"
                return dict(estado=estado, versao=versao+1)

    def _operar(self, operacao, grupo, agente, missao, chave, campos):
        with self.fila._conexao("operar", "conta_" + operacao) as indice:
            _exigir(acesso.protegido(indice) and self.fila._sessao is not None)
            livro = _Livro(self.fila, indice, self.verificar)
            escopo = (self.fila.escopo[1], grupo, agente)
            return getattr(livro, operacao)(escopo, missao, chave, **campos)

    def reservar(self, grupo, agente, missao, chave, **campos):
        return self._operar("reservar", grupo, agente, missao, chave, campos)

    def despachar(self, grupo, agente, missao, chave):
        return self._operar("despachar", grupo, agente, missao, chave, {})


def _unicos(pares):
    d = dict(pares)
    _exigir(len(d) == len(pares))
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("diagnostico")
    provar = sub.add_parser("provar-ollama")
    provar.add_argument("modelos", type=Path)
    provar.add_argument("executavel", type=Path)
    provar.add_argument("--sha256", required=True)
    aplicar = sub.add_parser("executar")
    aplicar.add_argument("raiz", type=Path)
    for campo in ("organizacao", "projeto", "usuario"):
        aplicar.add_argument(campo)
    aplicar.add_argument("pedido", type=Path)
    args = parser.parse_args()
    try:
        if args.comando == "diagnostico":
            r = dict(ollama=bool(shutil.which("ollama.exe")), hermes=bool(shutil.which("hermes.exe")),
                     api="sem consulta", contas_verificadas=False)
        elif args.comando == "provar-ollama":
            r = provar_ollama(args.modelos, args.executavel, args.sha256.lower())
        else:
            _exigir(sys.stdin.isatty())
            _arquivo(args.pedido.absolute(), 8192)
            pedido = json.loads(args.pedido.read_bytes(), object_pairs_hook=_unicos)
            f = Fila(args.raiz, args.organizacao, args.projeto, existente=True)
            f.entrar(args.usuario, getpass.getpass("Senha da sessão: "))
            try:
                r = Contas.assinaturas(f).executar(pedido)
            finally:
                f.sair()
        print(json.dumps(r, indent=2))
    except (ValueError, KeyError, TypeError, OSError, RecursionError, sqlite3.Error, subprocess.SubprocessError):
        parser.error("Operação indisponível. Confira escopo, evidência e validade.")
