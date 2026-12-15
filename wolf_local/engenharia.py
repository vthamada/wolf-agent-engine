"""Gera um patch de classificação revisável em repositório Git descartável, sem checkout ou rede."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic


def _classe(limiar):
    return (f"LIMIAR = {limiar}\n\n\ndef priorizar(valor):\n"
            "    return None if valor is None else abs(valor) >= LIMIAR\n").encode("ascii")


def comparar_codigo(limiar):
    if type(limiar) is not int or not 1 <= limiar <= 100:
        raise ValueError("Limiar fora da política.")
    git = shutil.which("git")
    if not git:
        raise ValueError("Git indisponível para revisão.")
    with TemporaryDirectory() as d:
        raiz = Path(d)
        modelo = raiz / "vazio"
        modelo.mkdir()
        ident = dict(NAME="WOLF", EMAIL="wolf@localhost.invalid", DATE="2000-01-01T00:00:00Z")
        env = {f"GIT_{papel}_{k}": v for papel in ("AUTHOR", "COMMITTER") for k, v in ident.items()}
        env.update(HOME=d, USERPROFILE=d, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", TEMP=d, TMP=d)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        fim = monotonic() + 20

        def rodar(exe, *args, dados=b""):
            restante = fim - monotonic()
            if restante <= 0:
                raise ValueError("Tempo esgotado.")
            try:
                return subprocess.run([exe, *args], cwd=raiz, input=dados, env=env, check=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      timeout=min(restante, 5), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                                      ).stdout
            except (subprocess.SubprocessError, OSError):
                raise ValueError("Falha no teste de engenharia.") from None

        def g(*args, dados=b""):
            return rodar(git, "--no-pager", *args, dados=dados).decode("ascii").strip()

        g("init", "--bare", "--initial-branch=base", "--template=" + str(modelo), ".")
        branch = "codex/ajuste-prioridade"

        def registrar(nome, valor, pai=None):
            texto = _classe(valor)
            blob = g("hash-object", "-w", "--stdin", dados=texto)
            arvore = g("mktree", dados=f"100644 blob {blob}\tprioridade.py\n".encode())
            commit = g("commit-tree", arvore, *(("-p", pai) if pai else ()), "-m", nome)
            g("update-ref", "refs/heads/" + nome, commit)
            conteudo = rodar(git, "show", commit + ":prioridade.py")
            if conteudo != texto or g("ls-tree", "--name-only", commit) != "prioridade.py":
                raise ValueError("Alteração fora da lista permitida.")
            # Não se executa texto de uma ficha. O código é o molde fixo com um inteiro limitado.
            teste = (b"\nxs=(None,0,5,-9,-10,12,-17,18,21)\n"
                     b"print(sum(priorizar(x)==(None if x is None else abs(x)>=10) for x in xs))\n")
            return commit, int(rodar(sys.executable, "-I", "-B", "-S", "-", dados=conteudo + teste))

        base, antes = registrar("base", 18)
        candidata, depois = registrar(branch, limiar, base)
        diff = g("diff", "--no-ext-diff", "--no-textconv", base, candidata)
        return dict(branch=branch, base=base, candidata=candidata, arquivo="prioridade.py",
                    patch=diff, sha256=sha256(diff.encode()).hexdigest(), antes=antes, depois=depois,
                    arquivos_permitidos=1, orcamento_externo=0, integrado=False)
