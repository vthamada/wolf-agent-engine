from hashlib import sha256
import os
from shutil import which
import unittest
from unittest.mock import patch

from packages.evolution.modulo import executar

_BASE = "0061736d01000000 01060160017f017f"
_FUNCAO = "03020100"
_EXPORTAR = "070c010863616c63756c61720000"
_CORPO = "0a09010700200041016a0b"
_SOMAR = bytes.fromhex(_BASE + _FUNCAO + _EXPORTAR + _CORPO)


@unittest.skipUnless(os.name == "nt" and which("node"), "Requer Windows e Node")
class ModuloTeste(unittest.TestCase):
    def chamar(self, codigo, escopo=("empresa", "projeto"), agente="lia", permitir=None):
        def autorizado(e, a, op, digest):
            return (e,a,op,digest)==(("empresa","projeto"),"lia","wasm",sha256(codigo).hexdigest())
        return executar(codigo, 41, escopo=escopo, agente=agente, runtime=which("node"),
                        permitido=permitir or autorizado)

    def test_codigo_sem_acesso(self):
        from subprocess import Popen
        with patch.dict(os.environ, {"MARCADOR_PRIVADO":"sintetico"}), patch(
                "packages.evolution.modulo.subprocess.Popen", wraps=Popen) as criar:
            self.assertEqual(self.chamar(_SOMAR)["valor"], 42)
            self.assertEqual(set(criar.call_args.kwargs["env"]), {"SystemRoot"})
        with self.assertRaises(PermissionError):
            self.chamar(_SOMAR, escopo=("outra", "projeto"))
        with self.assertRaises(PermissionError):
            self.chamar(_SOMAR, agente="caio")
        with self.assertRaises(PermissionError):
            self.chamar(_SOMAR, permitir=lambda *args, seq=iter([True,False]):next(seq))

    def test_limites(self):
        for binario in (_BASE + "020701016801660000" + _EXPORTAR,
                        _BASE + _FUNCAO + "0503010041" + _EXPORTAR + _CORPO,
                        _BASE + _FUNCAO + _EXPORTAR + "0a0b01090003400c000b41000b"):
            with self.assertRaises(ValueError):
                self.chamar(bytes.fromhex(binario))
