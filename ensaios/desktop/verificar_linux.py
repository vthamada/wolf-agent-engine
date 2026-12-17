"""Homologa o pacote do Desktop em Linux sem montar o host ou o socket Docker."""
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ensaios.empacotar_estudio import montar

IMAGE = "sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c"
INICIO = """
from io import BytesIO
from zipfile import ZipFile
import subprocess, sys, os
from pathlib import Path
with ZipFile(BytesIO(sys.stdin.buffer.read())) as z:
    z.extractall()
if Path("abrir-wolf.sh").is_file():
    subprocess.run(["sh", "-n", "abrir-wolf.sh"], check=True)
Path('home').mkdir(mode=0o700)
subprocess.run([sys.executable, '-I', '-m', 'venv', 'venv'], check=True)
exe = 'venv/bin/python'
subprocess.run([exe,'-I','-m','pip','install','-q','--no-index','--no-cache-dir','--find-links=.',
                '--only-binary=:all:', '--require-hashes','-r','requirements-linux.txt'],check=True)
if Path("vm.py").is_file():
    subprocess.run([exe,'-I','-B','vm.py'], check=True)
os.execv(exe, [exe,'-I','-B','prova.py'])
"""


def main():
    arquivo = BytesIO()
    with ZipFile(arquivo, "w") as z:
        if sys.argv[2:] == ["--vm"]:
            z.writestr("vm.py", """import sys, unittest, os
sys.path.insert(0, 'WOLF-Estudio.pyz')
sys.path.insert(1, '.')
os.umask(0o077)
unittest.main(module=None, argv=['test','test_desktop053','test_pesquisa053','test_convidado053'])
""")
            for nome in ("test_desktop053.py", "test_convidado053.py", "test_pesquisa053.py"):
                z.write(ROOT / "tests" / nome, nome)
        elif sys.argv[2:]:
            raise SystemExit("Use o ZIP Linux e a opção --vm para incluir os testes do controlador.")
        if len(sys.argv) >= 2:
            with ZipFile(sys.argv[1]) as pacote:
                for item in ("WOLF-Estudio.pyz", "requirements-linux.txt", "abrir-wolf.sh"):
                    z.writestr(item, pacote.read(item))
                if pacote.read("WOLF-Estudio.pyz") != montar():
                    raise ValueError("Pacote incompatível com o checkout.")
        else:
            z.writestr("WOLF-Estudio.pyz", montar())
            z.write(ROOT / "requirements-linux.txt", "requirements-linux.txt")
        z.write(ROOT / "tests/test_linux051.py", "prova.py")
        for item in (ROOT / ".private/wheels051").glob("*.whl"):
            z.write(item, item.name)
    subprocess.run(["docker", "run", "--rm", "-i", "--pull=never", "--network=none", "--read-only",
                    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                    "--cpus=1", "--memory=512m", "--pids-limit=64",
                    "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=256m", "-e", "HOME=/tmp/home",
                    "-w", "/tmp", IMAGE, "python", "-IBS", "-c", INICIO],
                   input=arquivo.getvalue(), check=True, timeout=120)


if __name__ == "__main__":
    main()
