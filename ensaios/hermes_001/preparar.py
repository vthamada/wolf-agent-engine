"""Preparação em dois passos, somente com a biblioteca padrão e o pip da imagem."""

import hashlib
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tomllib
from urllib.parse import urlparse
from zipfile import ZipFile

ARCHIVE = Path("/source.tar.gz")
SOURCE_SHA = "59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119"
RUNTIME = Path("/runtime")
WHEELS = RUNTIME / "wheels"


def sources():
    with ARCHIVE.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA:
            raise ValueError("distribuição Hermes divergente")
    root = RUNTIME / "hermes"
    root.mkdir(exist_ok=True)
    with tarfile.open(ARCHIVE) as archive:
        for member in archive:
            parts = PurePosixPath(member.name).parts[1:]
            if not member.isfile() or not parts or any(p.startswith(".") for p in parts):
                continue
            if parts[0] in {"tests", "apps", "website", "docs", "skills", "examples", "scripts"}:
                continue
            if not member.name.endswith((".py", ".json", ".yaml", ".toml", ".yml", ".md", ".txt",
                                         ".jinja", ".j2", ".sql", "/LICENSE", "/uv.lock")):
                continue
            dest = root.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as src, dest.open("wb") as target:
                shutil.copyfileobj(src, target)
    return tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))["package"]


def artifacts(packages, *, acp=False):
    from pip._vendor.packaging.markers import Marker
    from pip._vendor.packaging.tags import sys_tags
    from pip._vendor.packaging.utils import parse_wheel_filename

    tags = {tag: index for index, tag in enumerate(sys_tags())}
    todo = [("hermes-agent", "", None)]
    if acp:
        todo.append(("hermes-agent", "acp", None))
    seen, files = set(), {}
    while todo:
        name, extra, version = todo.pop()
        if (name, extra) in seen:
            continue
        seen.add((name, extra))
        candidates = [p for p in packages if p["name"] == name and
                      (version is None or version == p["version"]) and
                      (name == "hermes-agent" or "registry" in p["source"])]
        if len(candidates) != 1:
            raise ValueError(f"seleção de pacote ambígua {name}")
        package = candidates[0]
        deps = package.get("optional-dependencies", {}).get(extra, []) if extra else package.get("dependencies", [])
        for dep in deps:
            if "marker" not in dep or Marker(dep["marker"]).evaluate({"extra": extra}):
                for feature in ["", *dep.get("extra", [])]:
                    todo.append((dep["name"], feature, dep.get("version")))
        if name == "hermes-agent" or extra:
            continue
        options = []
        for wheel in package.get("wheels", []):
            url = urlparse(wheel["url"])
            if url.scheme != "https" or url.netloc != "files.pythonhosted.org":
                raise ValueError("origem de wheel inesperada")
            filename = PurePosixPath(url.path).name
            for tag in parse_wheel_filename(filename)[-1]:
                if tag in tags:
                    options.append((tags[tag], filename, wheel["url"], wheel["hash"]))
        if not options:
            raise ValueError(f"sem wheel compatível {name}")
        _, filename, url, digest = min(options)
        files[filename] = (url, digest)
    if acp:
        nome = "agent_client_protocol-0.9.0-py3-none-any.whl"
        if files.get(nome, (None, None))[1] != "sha256:06911500b51d8cb69112544e2be01fc5e7db39ef88fecbc3848c5c6f194798ee":
            raise ValueError("Extra ACP divergente do lock estudado")
    return files


def download(files):
    from concurrent.futures import ThreadPoolExecutor
    from urllib.request import urlopen

    WHEELS.mkdir(exist_ok=True)

    def fetch(entry):
        filename, (url, expected) = entry
        dest = WHEELS / filename
        if not dest.exists():
            with urlopen(url, timeout=60) as response:
                data = response.read()
            if "sha256:" + hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("hash divergente " + filename)
            dest.write_bytes(data)
        with dest.open("rb") as stream:
            if "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError("wheel inválido " + filename)
        with ZipFile(dest) as z:
            for path in z.namelist():
                if path.endswith(".pth") or path.endswith("/sitecustomize.py"):
                    print("Revisar inicialização", filename, path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, sorted(files.items())))


def install(files):
    manifest = RUNTIME / "requirements.txt"
    manifest.write_text("".join(f"{WHEELS / filename} --hash={digest}\n"
                                for filename, (_, digest) in sorted(files.items())))
    subprocess.run([sys.executable, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
                    "install", "--no-index", "--no-compile", "--no-deps", "--no-cache-dir", "--quiet",
                    "--only-binary=:all:", "--require-hashes", "--target", "/runtime/deps",
                    "-r", str(manifest)], check=True)


if __name__ == "__main__":
    if sys.argv[2:] not in ([], ["--acp"]):
        raise SystemExit("Use verificar, baixar ou instalar com --acp opcional")
    files = artifacts(sources(), acp=bool(sys.argv[2:]))
    print(len(files), "wheels", sum(1 for _ in (RUNTIME / "hermes").rglob("*.py")), "fontes Python")
    print(" ".join("-".join(name.split("-")[:2]) for name in sorted(files)), flush=True)
    {"verificar": lambda _: None, "baixar": download, "instalar": install}[sys.argv[1]](files)
