"""Prova de CPU x86 emulada com dois discos descartáveis. Sem KVM ou rede no teste."""
from hashlib import sha256
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from packages.computer.ambientes051 import _IMAGEM, _cliente

PREPARAR = """
set -eu
cd /tmp
mkdir -p lists/partial debs/partial conf
echo 'deb https://deb.debian.org/debian trixie main' >base.list
echo 'Dir::Etc::parts "/tmp/conf";' > /tmp/apt.conf
export APT_CONFIG=/tmp/apt.conf
apt() { apt-get -o Debug::NoLocking=true -o Dir::Etc::sourcelist=/tmp/base.list -o Dir::Etc::sourceparts=- -o Dir::State::lists=/tmp/lists -o Dir::Cache::archives=/tmp/debs -o Dir::Cache::pkgcache="" -o Dir::Cache::srcpkgcache="" -o Acquire::Languages=none -o APT::Update::Error-Mode=any "$@"; }
apt update >&2
apt install -y --no-install-recommends --download-only qemu-system-x86 nasm >&2
cd debs
tar -cf - *.deb
"""

# Programa próprio sem rede, credenciais ou carga de código de terceiros.
# O BIOS lê o segundo setor, confere a identidade e incrementa o contador de inicializações.
BOOT = """
bits 16
org 0x7c00
cli
xor ax,ax
mov ds,ax
mov es,ax
mov ss,ax
mov sp,0x7c00
sti
mov bx,0x8000
mov dx,0x0080
mov cx,2
mov ax,0x0201
int 0x13
jc erro
cmp byte [0x8000],IDENTIDADE
jne erro
inc byte [0x8001]
mov bx,0x8000
mov dx,0x0080
mov cx,2
mov ax,0x0301
int 0x13
jc erro
mov al,[0x8001]
jmp fim
erro:
mov al,15
fim:
mov dx,0xf4
out dx,al
cli
hlt
times 510-($-$$) db 0
dw 0xaa55
"""

EXTRAIR = """
set -eu
mkdir /tmp/q
cd /tmp/q
tar -xf -
for deb in *.deb; do dpkg-deb -x "$deb" .; done
export LD_LIBRARY_PATH=/tmp/q/usr/lib/x86_64-linux-gnu:/tmp/q/usr/lib/x86_64-linux-gnu/pulseaudio
usr/bin/nasm -v
usr/bin/qemu-system-x86_64 --version
test -f usr/share/seabios/bios-256k.bin
"""

INICIAR = """
set -eu
cd /tmp/q
export LD_LIBRARY_PATH=/tmp/q/usr/lib/x86_64-linux-gnu:/tmp/q/usr/lib/x86_64-linux-gnu/pulseaudio
export QEMU_MODULE_DIR=/tmp/q/usr/lib/x86_64-linux-gnu/qemu
if [ ! -e disco ]; then
  cat > boot.asm <<'ASM'
""" + BOOT + """
ASM
  usr/bin/nasm -DIDENTIDADE=$1 -f bin -o disco boot.asm
  test "$(wc -c < disco)" = 512
  truncate -s 8M disco
  printf '%s' "$2" | dd of=disco bs=1 seek=512 conv=notrunc 2>/dev/null
fi
set +e
timeout 15 usr/bin/qemu-system-x86_64 -machine pc,accel=tcg -cpu qemu64 -m 32M \
  -L /tmp/q/usr/share/qemu -bios /tmp/q/usr/share/seabios/bios-256k.bin \
  -nodefaults -nic none -display none -monitor none -serial none -no-reboot \
  -device isa-debug-exit,iobase=0xf4,iosize=1 \
  -drive file=disco,format=raw,if=ide,index=0,cache=writethrough
rc=$?
set -e
test "$rc" = "$3"
od -An -tu1 -j512 -N2 disco
"""


def executar():
    with TemporaryDirectory() as pasta:
        cli, kwargs = _cliente(pasta)
        kwargs.pop("stderr")
        base = [*cli, "run", "--pull=never", "--rm", "-i", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges=true", "--user=65534:65534", "--memory=1g", "--cpus=1",
                "--pids-limit=64", "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=720m", "--log-driver=none"]
        if sys.argv[1:] == ["--preparar"]:
            dados = subprocess.run([*base, "--entrypoint=/bin/sh", _IMAGEM, "-ec", PREPARAR],
                                   check=True, timeout=195, **kwargs).stdout
            print(sha256(dados).hexdigest(), len(dados))
            with (ROOT / ".private/qemu052.tar").open("xb") as f:
                f.write(dados)
            return
        dados = (ROOT / ".private/qemu052.tar").read_bytes()
        if sys.argv[1:] != [sha256(dados).hexdigest()]:
            raise ValueError("Informe a soma do arquivo conferido.")
        discos = {}
        def chamar(args, entrada=b"", tempo=20):
            return subprocess.run([*cli, *args], input=entrada, check=True, timeout=tempo, **kwargs).stdout.strip()

        def maquina(nome, programa, opcoes=(), entrada=b""):
            args = [*base[len(cli):-2], "--network=none", "--log-driver=none", "--mount", f"type=volume,source={nome},target=/tmp",
                    "--entrypoint=/bin/sh", _IMAGEM, "-ec", programa, "vm", *opcoes]
            return chamar(args, entrada, 145)

        try:
            for letra in "AB":
                nome = "wolf-vm052-" + secrets.token_hex(16)
                marca = "wolf.vm052=" + secrets.token_hex(16)
                if chamar(["volume", "create", "--driver", "local", "--label", marca, nome]) != nome.encode():
                    raise RuntimeError("Falha na criação do volume.")
                discos[letra] = (nome, marca)
                if chamar(["volume", "ls", "-q", "--filter", "label=" + marca]) != nome.encode():
                    raise RuntimeError("Volume inesperado.")
                print(maquina(nome, EXTRAIR, entrada=dados).decode(), flush=True)
            contagem = {"A": 0, "B": 0}
            for letra in "ABAB":
                contagem[letra] += 1
                n = contagem[letra]
                args = [str(ord(letra)), letra, str(2 * n + 1)]
                valores = maquina(discos[letra][0], INICIAR, args)
                if list(map(int, valores.split())) != [ord(letra), n]:
                    raise RuntimeError("Disco divergente.")
                print(letra, n, flush=True)
        finally:
            for nome, marca in discos.values():
                if chamar(["volume", "ls", "-q", "--filter", "label=" + marca]) == nome.encode():
                    chamar(["volume", "rm", nome])


if __name__ == "__main__":
    executar()
