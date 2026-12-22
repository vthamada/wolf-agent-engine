"""Recursos nativos de processos Windows, carregados apenas quando usados."""
import sys


def _exigir(ok):
    if not ok:
        raise ValueError("Não foi possível vincular o processo ao grupo do Windows.")


def isolar_processo(proc):
    """Retorna a função que fecha o Job Object e encerra o grupo de processos."""
    _exigir(sys.platform == "win32")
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
