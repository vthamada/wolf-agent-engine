"""Prepara Linux gráfico de laboratório em Docker sem privilégios."""
from hashlib import sha256
from pathlib import Path
import subprocess
import io
import gzip
import lzma
import tarfile
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ensaios.desktop.provar_vm052 import PREPARAR
from packages.computer.ambientes051 import _IMAGEM, _cliente

PASTA = ROOT / ".private/linux053"
PACOTES = ("linux-image-cloud-amd64 busybox-static xvfb xdotool x11-utils x11-xkb-utils "
           "fonts-dejavu-core xkb-data xfonts-base python3-minimal python3-tk libtk8.6 "
           "libtcl8.6 libc6 libgcc-s1 libstdc++6 zlib1g libbz2-1.0 liblzma5 libzstd1 "
           "libexpat1 libffi8 libuuid1 libssl3t64 libcrypt1 libsqlite3-0 kmod")
BAIXAR = PREPARAR.replace("apt update", "touch /tmp/status\napt update").replace(
    "apt install", "apt -o Dir::State::status=/tmp/status install").replace(
    "qemu-system-x86 nasm", PACOTES)


def rodar(dados, script, rede=False):
    with TemporaryDirectory() as pasta:
        cli, kwargs = _cliente(pasta)
        kwargs.pop("stderr")
        cmd = [*cli, "run", "--pull=never", "--rm", "-i", "--read-only", "--cap-drop=ALL",
               "--security-opt=no-new-privileges=true", "--user=65534:65534", "--memory=2g", "--cpus=2",
               "--pids-limit=64", "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=1600m", "--log-driver=none"]
        if not rede:
            cmd.append("--network=none")
        return subprocess.run([*cmd, "--entrypoint=/bin/sh", _IMAGEM, "-ec", script], input=dados,
                              check=True, timeout=320, **kwargs).stdout


INICIO = """#!/bin/sh
export PATH=/bin:/usr/bin
export LANG=C.UTF-8 LC_ALL=C.UTF-8 HOME=/home/guest USER=guest LOGNAME=guest DISPLAY=:0
set -e
busybox mount -t proc proc /proc
busybox mount -t sysfs sysfs /sys
busybox mount -t devtmpfs devtmpfs /dev
busybox mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /tmp
busybox mkdir -p /dev/shm /dev/pts /tmp/.X11-unix /tmp/.ICE-unix /home/guest /var/lib/xkb
busybox mount -t devpts devpts /dev/pts
busybox mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /dev/shm
busybox chmod 1777 /tmp/.X11-unix /tmp/.ICE-unix
busybox chown 1000:1000 /home/guest /var/lib/xkb
busybox insmod /virtio_blk.ko
if [ -b /dev/vda ]; then
  busybox chown 1000:1000 /dev/vda
  busybox chmod 0600 /dev/vda
  export WOLF_DISCO_053=1
fi
busybox stty raw -echo 115200 < /dev/ttyS0
/usr/bin/python3 -IBS /sessao.py </dev/ttyS0 >/dev/ttyS0 2>/dev/ttyS1 || echo 'Falha no convidado.' >&2
busybox sync
busybox poweroff -f
"""

SESSAO = """
import os
import subprocess
import sys
import time

os.setgroups([])
os.setgid(1000)
os.setuid(1000)
os.chdir('/home/guest')
os.umask(0o077)
servidor = subprocess.Popen(['/usr/bin/Xvfb', ':0', '-screen', '0', '800x480x24',
                             '-nolisten', 'tcp', '-fbdir', '/tmp', '-extension', 'GLX', '-noreset'],
                            stdin=subprocess.DEVNULL, stdout=sys.stderr)
try:
    for _ in range(150):
        if servidor.poll() is not None:
            raise RuntimeError('Xvfb encerrou.')
        if os.path.isfile('/tmp/Xvfb_screen0') and os.path.exists('/tmp/.X11-unix/X0'):
            if subprocess.run(['/usr/bin/xdpyinfo'], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                break
        time.sleep(.1)
    else:
        raise RuntimeError('Xvfb indisponível.')
    with open('/tmp/Xvfb_screen0', 'rb') as tela:
        if len(tela.read(100)) != 100:
            raise RuntimeError('Framebuffer incompleto.')
    sys.exit(subprocess.call(['/usr/bin/python3', '-IBSu', '/guest.py']))
finally:
    servidor.terminate()
    servidor.wait(timeout=5)
"""


def _arquivo_deb(b):
    if b[:8] != b'!<arch>\n':
        raise ValueError("Pacote inválido.")
    pos = 8
    while pos < len(b):
        size = int(b[pos+48:pos+58])
        if b[pos:pos+8] == b'data.tar':
            return b[pos+60:pos+60+size]
        pos += 60 + size + (size % 2)
    raise ValueError("Conteúdo ausente.")


def _selecionar(n):
    if n.startswith('usr/bin/'):
        return n.split('/')[-1] in {'busybox', 'python3', 'python3.13', 'Xvfb', 'xdotool', 'xkbcomp', 'xdpyinfo', 'xmessage', 'xwininfo', 'xprop'}
    if n.startswith(('usr/lib/python3.13/', 'usr/lib/tcltk/', 'usr/lib64/', 'usr/lib/locale/C.utf8/')):
        return True
    if n.startswith('usr/lib/x86_64-linux-gnu/'):
        return ('.so' in n and n.count('/') == 3 and
                not any(z in n for z in ('libLLVM', 'libgallium', 'libvulkan', 'libGLX_mesa')))
    return n.startswith(('usr/share/fonts/truetype/dejavu/', 'etc/fonts/', 'usr/share/fontconfig/',
                         'usr/share/X11/', 'etc/X11/xkb/', 'usr/share/tcltk/', 'usr/share/X11/xkb/'))


def _cpio(itens):
    saida = io.BytesIO()
    for inode, (nome, (modo, dados)) in enumerate([*sorted(itens.items()), ('TRAILER!!!', (0,b''))], 1):
        n = nome.encode() + b'\0'
        minor = 1 if nome == 'dev/console' else 0
        campos = [inode, modo, 0, 0, 1, 0, len(dados), 0, 0, 5 if minor else 0, minor, len(n), 0]
        saida.write(b'070701' + ''.join('%08x' % v for v in campos).encode() + n)
        saida.write(b'\0' * (-saida.tell() % 4))
        saida.write(dados)
        saida.write(b'\0' * (-saida.tell() % 4))
    return saida.getvalue()


def montar(pacotes):
    original = Path(pacotes).read_bytes()
    if sha256(manifestar_bytes(original)).hexdigest() != MANIFESTO:
        raise ValueError("Pacotes divergentes.")
    itens = {}
    kernel = None
    with tarfile.open(fileobj=io.BytesIO(original), mode="r:") as bruto:
        for pacote in bruto:
            if not pacote.isfile() or not pacote.name.endswith('.deb'):
                raise ValueError("Arquivo inesperado.")
            if not pacote.name.startswith(('lib', 'x', 'zlib1g', 'linux-image-', 'python3', 'busybox-', 'font')):
                continue
            dados = _arquivo_deb(bruto.extractfile(pacote).read())
            with tarfile.open(fileobj=io.BytesIO(dados)) as arquivos:
                for obj in arquivos:
                    n = obj.name.removeprefix('./')
                    if n.startswith('boot/vmlinuz-'):
                        kernel = arquivos.extractfile(obj).read()
                    elif n.endswith('/virtio_blk.ko.xz'):
                        itens['virtio_blk.ko'] = (0o100600, lzma.decompress(arquivos.extractfile(obj).read()))
                    elif _selecionar(n):
                        if obj.isfile():
                            itens[n] = (0o100000 | (obj.mode & 0o755), arquivos.extractfile(obj).read())
                        elif obj.issym():
                            itens[n] = (0o120777, obj.linkname.encode())
    if not kernel or 'virtio_blk.ko' not in itens:
        raise ValueError('Kernel ou módulo ausente.')
    for nome, alvo in [('lib','usr/lib'), ('lib64','usr/lib64'), ('bin','usr/bin'), ('usr/bin/sh','busybox')]:
        itens[nome] = (0o120777, alvo.encode())
    itens['dev/console'] = (0o20600, b'')
    itens['etc/passwd'] = (0o100644, b'root:x:0:0::/root:/bin/sh\nguest:x:1000:1000::/home/guest:/bin/sh\n')
    itens['etc/group'] = (0o100644, b'root:x:0:\nguest:x:1000:\n')
    itens['etc/hosts'] = (0o100644, b'127.0.0.1 localhost\n')
    itens['etc/nsswitch.conf'] = (0o100644, b'hosts: files\npasswd: files\ngroup: files\n')
    itens['init'] = (0o100755, INICIO.encode())
    itens['sessao.py'] = (0o100600, SESSAO.encode())
    for nome in list(itens) + ['proc/', 'sys/', 'tmp/', 'home/', 'etc/X11/', 'var/', 'run/']:
        while '/' in nome:
            nome = nome.rsplit('/',1)[0]
            itens.setdefault(nome, (0o40755, b''))
    for nome, dados in [('vmlinuz',kernel), ('initramfs.cpio.gz',gzip.compress(_cpio(itens),compresslevel=3,mtime=0))]:
        (PASTA / nome).write_bytes(dados)
        print(nome, len(dados), sha256(dados).hexdigest(), flush=True)


MANIFESTO = "58cceba6aa65bebfbccad4a5063238a00382496f56d98b7b860c87f67c806cdb"
SOMAS = {
    "vmlinuz": "ed8f0dbdbefe3994093937f5ee934818ae902b88cb0b6bc423811c10d55b87b0",
    "initramfs.cpio.gz": "4d36e596faed8269e6cb5f506319bde00f0fce022b79f8e60ec764dc02fdc71f",
    "qemu052.tar": "1ac9f379527d955fc49dbf500326eac3360e6a6ce14e7b87c031054ce9d1eb49",
}

def manifestar(pacotes):
    return manifestar_bytes(Path(pacotes).read_bytes())


def manifestar_bytes(dados):
    somas = {}
    with tarfile.open(fileobj=io.BytesIO(dados), mode="r:") as bruto:
        for obj in bruto:
            if (not obj.isfile() or not obj.name.endswith(".deb")
                    or obj.name in somas or "/" in obj.name or "\\" in obj.name
                    or not obj.name.isascii() or any(c.isspace() for c in obj.name)):
                raise ValueError("Nome de pacote inválido.")
            somas[obj.name] = sha256(bruto.extractfile(obj).read()).hexdigest()
    return "".join(f"{somas[n]}  {n}\n" for n in sorted(somas)).encode("ascii")


PROVA = b"""
import os, struct, sys, tkinter as tk, tkinter.font
w = tk.Tk()
tk.Label(w, text='WOLF', font=('DejaVu Sans', 16)).pack()
w.update()
assert os.getuid() == os.getgid() == 1000 and not os.getgroups()
assert 'DejaVu Sans' in tkinter.font.families()
assert (w.winfo_screenwidth(), w.winfo_screenheight()) == (800, 480)
with open('/tmp/Xvfb_screen0', 'rb') as f:
    header = struct.unpack('>25I', f.read(100))
    assert header[1:6] == (7,2,24,800,480)
    assert f.seek(0,2) >= 800*480*4
assert os.environ['WOLF_DISCO_053'] == '1'
with open('/dev/vda','r+b',buffering=0) as d:
    assert d.seek(0,2) == 8388608
    d.seek(0)
    d.write(b'WOLF')
    os.fsync(d.fileno())
    d.seek(0)
    assert d.read(4) == b'WOLF'
print('WOLF Linux UID 1000 Tk 800x480x24 virtio 8 MiB')
"""

PARTIDA = """
export QEMU_MODULE_DIR=/tmp/q/usr/lib/x86_64-linux-gnu/qemu
truncate -s 8M disco
timeout 180 usr/bin/qemu-system-x86_64 -machine pc,accel=tcg -cpu qemu64 -m 640M \\
 -L /tmp/q/usr/share/qemu -bios /tmp/q/usr/share/seabios/bios-256k.bin \\
 -nodefaults -nic none -display none -monitor none -serial stdio -serial file:diagnostico \\
 -no-reboot -kernel vmlinuz -initrd initrd -append 'console=ttyS1,115200n8 quiet panic=1 random.trust_cpu=on' \\
 -drive file=disco,format=raw,if=virtio
grep -q 'Power down' diagnostico
"""


MANIFESTO_QEMU = "e8b19c1e11f418dde2bb943173db3c324c75a51ca80a70edc53cd7099240d477"


def qemu_verificado(pacotes):
    """Valida o conjunto e entrega ao tar convidado só as entradas conhecidas."""
    original = pacotes.read_bytes()
    if sha256(manifestar_bytes(original)).hexdigest() != MANIFESTO_QEMU:
        raise ValueError("Pacotes QEMU divergentes.")
    buf = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(original), mode="r:") as origem, tarfile.open(fileobj=buf, mode="w") as destino:
        for nome in sorted(origem.getnames()):
            item = tarfile.TarInfo(nome)
            item.size = origem.getmember(nome).size
            destino.addfile(item, origem.extractfile(nome))
    return buf.getvalue()


def provar():
    from ensaios.desktop.provar_vm052 import EXTRAIR
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        for nome, soma in SOMAS.items():
            pasta = PASTA.parent if nome == "qemu052.tar" else PASTA
            caminho = pasta / nome
            dados = qemu_verificado(caminho) if nome == "qemu052.tar" else caminho.read_bytes()
            if nome != "qemu052.tar" and sha256(dados).hexdigest() != soma:
                raise ValueError("Revisão de laboratório divergente.")
            if nome == "initramfs.cpio.gz":
                nome = "initrd"
                dados += gzip.compress(_cpio({"guest.py": (0o100644, PROVA)}), mtime=0)
            h = tarfile.TarInfo(nome)
            h.size = len(dados)
            t.addfile(h, io.BytesIO(dados))
    script = EXTRAIR.replace("tar -xf -", "tar -xf -\ntar -xf qemu052.tar") + PARTIDA
    saida = rodar(tar.getvalue(), script)
    if not saida.rstrip().endswith(b"WOLF Linux UID 1000 Tk 800x480x24 virtio 8 MiB"):
        raise RuntimeError("O convidado não concluiu os testes de tela, usuário e disco.")
    print("Linux em QEMU conferido com UID 1000, Tk, DejaVu Sans, XWD 800x480x24 e virtio-blk de 8 MiB.")


def executar():
    PASTA.mkdir(parents=True, exist_ok=True)
    pacotes = PASTA / "debian.tar"
    if sys.argv[1:] == ["--preparar"]:
        if pacotes.exists():
            raise FileExistsError("Já há um Debian privado preparado.")
        dados = rodar(b"", BAIXAR, rede=True)
        with pacotes.open("xb") as f:
            f.write(dados)
        print(sha256(dados).hexdigest(), len(dados))
        return
    if sys.argv[1:] == ["--provar"]:
        return provar()
    manifesto = sha256(manifestar(pacotes)).hexdigest()
    if sys.argv[1:] == ["--manifesto"]:
        print(manifesto)
        return
    if manifesto != MANIFESTO:
        raise ValueError("Pacotes divergentes. Revise as versões antes de atualizar o manifesto.")
    if sys.argv[1:] not in (["--montar"], [sha256(pacotes.read_bytes()).hexdigest()]):
        raise ValueError("Informe a soma SHA-256 dos pacotes preparados.")
    montar(pacotes)


if __name__ == "__main__":
    executar()
