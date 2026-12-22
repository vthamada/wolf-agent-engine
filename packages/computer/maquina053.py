"""Linux gráfico individual, QEMU TCG em contêiner sem rede, sem diretórios do host."""
import base64
import gzip
import hashlib
import io
import json
import os
import re
import tarfile
import secrets
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from queue import Queue, Empty
from time import monotonic

from packages.computer.ambientes051 import _IMAGEM, _cliente, _chamar, _descartar
from packages.core.caminhos import caminho_local
from packages.computer.estacao052 import _perfil

_QEMU = "e8b19c1e11f418dde2bb943173db3c324c75a51ca80a70edc53cd7099240d477"
_LINUX = {"vmlinuz": "ed8f0dbdbefe3994093937f5ee934818ae902b88cb0b6bc423811c10d55b87b0", "initramfs.cpio.gz": "4d36e596faed8269e6cb5f506319bde00f0fce022b79f8e60ec764dc02fdc71f"}
_ROTULO = "wolf.disco053"
_BOOT = """import sys, os, subprocess
from pathlib import Path
def receber(destino, teto):
    n = int(sys.stdin.buffer.readline(32))
    if n <= 0 or n > teto:
        raise ValueError()
    while n:
        b = sys.stdin.buffer.read(min(n,1048576))
        if not b: raise EOFError()
        destino.write(b)
        n -= len(b)
os.umask(0o077)
os.mkdir('/run/wolf')
os.chdir('/run/wolf')
with open('q.tar','xb') as f: receber(f, 48000000)
with open('vmlinuz','xb') as f: receber(f, 32000000)
with open('ram','xb') as f:
    receber(f, 240000000)
    f.write(bytes(-f.tell() % 4))
    receber(f, 120000)
subprocess.run(['tar','-xf','q.tar'], check=True)
for f in Path('.').glob('*.deb'):
    subprocess.run(['dpkg-deb','-x',str(f),'.'],check=True)
p = Path('/tmp/disco.raw')
if not p.exists() and sys.argv[1]=='novo':
    with p.open('xb') as f: f.truncate(8388608)
if p.is_symlink() or not p.is_file() or p.stat().st_size!=8388608 or p.stat().st_nlink!=1:
    raise ValueError()
env={'LD_LIBRARY_PATH':'/run/wolf/usr/lib/x86_64-linux-gnu:/run/wolf/usr/lib/x86_64-linux-gnu/pulseaudio',
     'QEMU_MODULE_DIR':'/run/wolf/usr/lib/x86_64-linux-gnu/qemu','HOME':'/run/wolf','TMPDIR':'/run/wolf'}
q='usr/bin/qemu-system-x86_64'
processo = subprocess.Popen([q,'-machine','pc,accel=tcg','-cpu','max','-m','640M','-smp','1',
 '-L','usr/share/qemu','-bios','usr/share/seabios/bios-256k.bin','-nodefaults','-nic','none',
 '-display','none','-monitor','none','-serial','stdio','-serial','file:/dev/stderr','-no-reboot',
 '-kernel','vmlinuz','-initrd','ram','-append','console=ttyS1,115200n8 quiet panic=1 random.trust_cpu=on',
 '-drive','file=/tmp/disco.raw,format=raw,if=virtio,cache=writethrough'],env=env,stdin=subprocess.PIPE)
# Se o cliente sumir no meio da sessão, EOF ou prazo encerra a VM.
import signal, threading
signal.alarm(1500)
def transmitir():
    try:
        while linha := sys.stdin.buffer.readline(24577):
            if not linha.endswith(b'\\n'): break
            processo.stdin.write(linha)
            processo.stdin.flush()
    finally:
        processo.kill()
threading.Thread(target=transmitir, daemon=True).start()
os._exit(processo.wait() & 255)
"""


def _ok(condicao):
    if not condicao:
        raise ValueError("Verifique a imagem Linux e a integridade da estação.")


def _arquivos():
    if hasattr(__loader__, "archive"):
        raiz = Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop" / "vm053"
    else:
        raiz = Path(__file__).resolve().parents[2] / ".private"
    return [(raiz / "qemu052.tar", _QEMU)] + [(raiz / "linux053" / n, h) for n, h in _LINUX.items()]


def conferir(dados, soma):
    if soma != _QEMU:
        _ok(hashlib.sha256(dados).hexdigest() == soma)
        return dados
    # O tar de apt tem datas variáveis. Validar cada pacote e recriar os
    # cabeçalhos para não extrair metadados, links ou caminhos fornecidos.
    hashes = {}
    saida = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(dados), mode="r:") as tar, tarfile.open(fileobj=saida, mode="w") as novo:
        for item in tar:
            _ok(item.isfile() and re.fullmatch(r"[A-Za-z0-9._+%~-]+\.deb", item.name)
                and item.name not in hashes and len(hashes) < 46 and 0 < item.size <= 24000000)
            b = tar.extractfile(item).read()
            hashes[item.name] = hashlib.sha256(b).hexdigest()
            atual = tarfile.TarInfo(item.name)
            atual.size = len(b)
            novo.addfile(atual, io.BytesIO(b))
    manifesto = "".join(f"{hashes[n]}  {n}\n" for n in sorted(hashes)).encode("ascii")
    _ok(hashlib.sha256(manifesto).hexdigest() == soma)
    return saida.getvalue()


def disponivel():
    return all(p.is_file() for p, _ in _arquivos())


def _cpio():
    # newc com um único programa próprio e sem acesso ao diretório de trabalho.
    codigo = (__loader__.get_data("packages/computer/convidado053.py") if hasattr(__loader__, "archive")
              else Path(__file__).with_name("convidado053.py").read_bytes())
    def entrada(nome, conteudo, numero):
        campos = (numero, 0o100444, 0, 0, 1, 0, len(conteudo), 0, 0, 0, 0, len(nome)+1, 0)
        inicio = b"070701" + b"".join(b"%08x" % x for x in campos) + nome + b"\0"
        return inicio + bytes(-len(inicio) % 4) + conteudo + bytes(-len(conteudo) % 4)
    return entrada(b"guest.py", codigo, 1) + entrada(b"TRAILER!!!", b"", 2)


def _volume(chamar, marca, novo):
    nome = "wolf-vm053-" + marca
    atual = chamar(["volume", "ls", "-q", "--filter", "name=^" + nome + "$"])
    if not atual:
        _ok(novo)
        atual = chamar(["volume", "create", "--driver", "local", "--label", _ROTULO + "=" + marca, nome])
    _ok(atual == nome.encode())
    info = chamar(["volume", "inspect", nome, "--format",
                   "{{.Name}} {{.Driver}} {{.Scope}} {{json .Options}} {{json .Labels}}"])
    prefixo = (nome + " local local null ").encode()
    _ok(info.startswith(prefixo) and json.loads(info[len(prefixo):]) == {_ROTULO: marca})
    return nome


class Linux:
    def __init__(self, agente, parar):
        self.agente, self.parar = agente, parar
        self.processo = self.selo = self.tmp = None

    def _aguardar(self, funcao, segundos):
        resultado = Queue(1)

        def fazer():
            try:
                resultado.put((True, funcao()))
            except Exception:
                resultado.put((False, None))
        fim = monotonic() + segundos
        Thread(target=fazer, daemon=True).start()
        while not self.parar.is_set() and monotonic() < fim:
            try:
                ok, r = resultado.get(timeout=.15)
                _ok(ok)
                return r
            except Empty:
                pass
        raise InterruptedError()

    def iniciar(self, novo):
        self.tmp = TemporaryDirectory(prefix="wolf-linux-", ignore_cleanup_errors=True)
        self.cli, self.op = _cliente(self.tmp.name)
        fim = monotonic() + 45

        def chamar(args):
            return _chamar(self.cli, self.op, args, fim, parar=self.parar)
        info = chamar(["image", "inspect", _IMAGEM, "--format",
                       "{{.Os}} {{.Architecture}} {{json .Config.Volumes}}"])
        _ok(info == b"linux amd64 null")
        self.marca = _perfil(self.agente)[0]
        self.volume = _volume(chamar, self.marca, novo)
        registro = caminho_local(_perfil(self.agente)[1].with_suffix(".vm053"))
        if registro.exists():
            chave = registro.read_text("ascii")
            _ok(re.fullmatch("[a-f0-9]{48}", chave))
            selo = "wolf.sessao053=" + chave
            anterior = chamar(["ps", "-aq", "--no-trunc", "--filter", "label="+selo])
            if anterior:
                # A posse exclusiva do Desktop exclui outra instância viva.
                _ok(_descartar(self.cli, self.op, selo, anterior))
        chave = secrets.token_hex(24)
        temporario = caminho_local(registro.with_suffix("." + chave + ".tmp"))
        with temporario.open("x", encoding="ascii") as f:
            f.write(chave)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, registro)
        self.selo = "wolf.sessao053=" + chave
        cmd = [*self.cli, "run", "--rm", "-i", "--pull=never", "--network=none", "--read-only",
               "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges=true",
               "--pids-limit=64", "--memory=1536m", "--memory-swap=1536m", "--cpus=1.5",
               "--log-driver=none", "--label", self.selo, "--tmpfs=/run:rw,exec,nosuid,nodev,size=650m,mode=1777",
               "--mount", "type=volume,source=" + self.volume + ",target=/tmp",
               "--entrypoint=/usr/local/bin/python3", _IMAGEM, "-I", "-B", "-S", "-c", _BOOT,
               "novo" if novo else "retomar"]
        self.processo = subprocess.Popen(cmd, stdin=subprocess.PIPE, **self.op)
        self._aguardar(self._arranque, 180)

    def _arranque(self):
        canal = self.processo.stdin
        for arquivo, soma in _arquivos():
            _ok(0 < caminho_local(arquivo).stat().st_size <= 240000000)
            dados = conferir(arquivo.read_bytes(), soma)
            canal.write(b"%d\n" % len(dados))
            canal.write(dados)
        guest = gzip.compress(_cpio(), mtime=0)
        canal.write(b"%d\n" % len(guest))
        canal.write(guest)
        canal.flush()
        _ok(json.loads(self.processo.stdout.readline(128)) == {"pronto": True})

    def _trocar(self, d):
        def enviar():
            self.processo.stdin.write(json.dumps(d, ensure_ascii=True).encode() + b"\n")
            self.processo.stdin.flush()
            return self.processo.stdout.readline(350000)
        return json.loads(self._aguardar(enviar, 35))

    def calcular(self, conta):
        return self._trocar({"calcular": conta, "agente": self.agente})["resultado"]

    def exibir(self, d):
        r = self._trocar(d)
        _ok(r["ok"] is True and r["versao"] == d["versao"] and r["disco"] is True)
        imagem = base64.b64decode(r["png"], validate=True)
        _ok(imagem.startswith(b"\x89PNG\r\n\x1a\n") and imagem[12:16] == b"IHDR"
            and struct.unpack(">II", imagem[16:24]) == (800, 480))
        anterior = r["anterior"]
        _ok(anterior is None or type(anterior) is int and 0 <= anterior <= d["versao"])
        return r["png"], anterior

    def fechar(self):
        if self.processo:
            if self.processo.poll() is None:
                self.processo.kill()
                self.processo.wait(timeout=5)
            self.processo.stdin.close()
            self.processo.stdout.close()
        if self.selo:
            try:
                filtro = ["ps", "-aq", "--no-trunc", "--filter", "label="+self.selo]
                atual = _chamar(self.cli, self.op, filtro, monotonic()+8)
                if atual:
                    _ok(_descartar(self.cli, self.op, self.selo, atual))
            finally:
                self.selo = None
        if self.tmp:
            self.tmp.cleanup()
