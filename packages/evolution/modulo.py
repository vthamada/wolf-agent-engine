"""Executa uma função WebAssembly aprovada, sem WASI, rede ou importações do host."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic


# O módulo não recebe o objeto de processo, nomes de arquivos ou APIs JS.
_EXECUTOR = """
const fs = require('node:fs');
try {
  const {codigo,numero}=JSON.parse(fs.readFileSync(0,"utf8"));
  const m=new WebAssembly.Module(Buffer.from(codigo,"hex"));
  if(WebAssembly.Module.imports(m).length!==0)throw Error();
  const e=WebAssembly.Module.exports(m);
  if(e.length!==1||e[0].name!=='calcular'||e[0].kind!=='function')throw Error();
  const i=new WebAssembly.Instance(m,Object.create(null));
  if(i.exports.calcular.length!==1)throw Error();
  const v=i.exports.calcular(numero);
  if(!Number.isSafeInteger(v))throw Error();
  process.stdout.write(String(v));
} catch {process.exitCode=1}
"""


@contextmanager
def _cotas(pid):
    import ctypes as c
    from ctypes import wintypes as w

    class Limites(c.Structure):
        _fields_ = [("cpu", c.c_int64), ("total", c.c_int64), ("flags", w.DWORD),
                    ("minimo", c.c_size_t), ("maximo", c.c_size_t), ("ativos", w.DWORD),
                    ("afinidade", c.c_size_t), ("prioridade", w.DWORD), ("agenda", w.DWORD),
                    ("io", c.c_uint64 * 6), ("memoria", c.c_size_t), ("resto", c.c_size_t * 3)]

    dll = c.WinDLL("kernel32")
    dll.CreateJobObjectW.restype = dll.OpenProcess.restype = w.HANDLE
    job = w.HANDLE(dll.CreateJobObjectW(None, None))
    proc = w.HANDLE(dll.OpenProcess(0x101, False, pid))
    try:
        cotas = Limites(cpu=10_000_000, flags=0x210a, ativos=1, memoria=256*1024**2)
        if not (job.value and proc.value and dll.SetInformationJobObject(job, 9, c.byref(cotas), c.sizeof(cotas))
                and dll.AssignProcessToJobObject(job, proc)):
            raise PermissionError("Não foi possível impor os limites.")
        yield
    finally:
        for h in (proc, job):
            if h.value:
                dll.CloseHandle(h)


def executar(codigo, numero, *, runtime, escopo, agente, permitido):
    """O controlador indica o executável local de confiança e autoriza o hash exato por escopo."""
    if (os.name != "nt" or type(codigo) is not bytes or not 8 <= len(codigo) <= 65536
            or not codigo.startswith(b"\0asm\1\0\0\0") or type(numero) is not int or not -2**31 <= numero < 2**31
            or not Path(runtime).is_absolute() or Path(runtime).name.lower() != "node.exe"
            or not Path(runtime).is_file() or type(escopo) is not tuple or len(escopo) != 2
            or not all(type(x) is str and x for x in (*escopo, agente))):
        raise ValueError("Módulo ou ambiente incompatível.")
    resumo = sha256(codigo).hexdigest()

    def verificar():
        if permitido(escopo, agente, "wasm", resumo) is not True:
            raise PermissionError("Sem autorização para executar este módulo.")

    verificar()
    inicio = monotonic()
    comando = [str(runtime), "--no-addons", "--permission", "--max-old-space-size=32",
               "--wasm-max-mem-pages=64", "--wasm-max-table-size=1000", "--wasm-num-compilation-tasks=1",
               "--wasm-max-code-space-size-mb=8", "--wasm-max-module-size=65536", "-e", _EXECUTOR]
    with TemporaryDirectory() as d, subprocess.Popen(comando, cwd=d, env={"SystemRoot": os.environ["SystemRoot"]},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        try:
            # A carga só é enviada após o sistema operacional impor as cotas ao filho.
            with _cotas(proc.pid):
                verificar()
                payload = json.dumps(dict(codigo=codigo.hex(), numero=numero)).encode()
                saida, _ = proc.communicate(payload, timeout=2)
        except subprocess.TimeoutExpired:
            raise ValueError("Tempo excedido.") from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        if proc.returncode or not saida:
            raise ValueError("Módulo recusado ou limite excedido.")
        verificar()
        return dict(valor=int(saida), sha256=resumo, ms=round(1000*(monotonic()-inicio)))
