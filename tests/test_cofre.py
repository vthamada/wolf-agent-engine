"""Cópias de projetos sintéticos em pastas descartáveis. Senhas efêmeras."""

from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.security import cifra
from packages.security.cofre import restaurar_cifrada, salvar_cifrada
from packages.memory.copia import salvar
from packages.orchestration.fila import Fila


class TestCofre(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory(prefix="wolf-cofre-")))
        self.copia = self.tmp / "copia.wolf"
        self.raiz = self.tmp / "nova"
        self.t = 100
        self.f = self.abrir(self.tmp / "origem")
        self.senha = token_urlsafe(24)

    def abrir(self, raiz):
        return Fila(raiz, "org", "alpha", relogio=lambda: self.t)

    def recuperar(self):
        return restaurar_cifrada(self.copia, self.raiz, *self.f.escopo, self.senha)

    def test_cifra_indisponivel_nao_publica_copia_em_claro(self):
        self.f.nova("m")
        with patch.object(cifra, "disponivel", return_value=False):
            with self.assertRaises(RuntimeError):
                salvar_cifrada(self.f, self.copia, self.senha)
        self.assertEqual(list(self.tmp.iterdir()), [self.tmp / "origem"])

    def test_estrutura_interna_invalida_e_recusada_apos_autenticacao(self):
        # Simular somente a saída da cifra para verificar a validação independente do arquivo.
        def entrada(nome, dados):
            return pack(">HI", len(nome), len(dados)) + nome + dados

        manifesto = entrada(b"manifesto.json", b"{}")
        banco = entrada(b"indice.sqlite", bytes(512))
        outro = entrada(b"outro.sqlite", bytes(512))
        self.copia.write_bytes(bytes(60))
        for conteudo in (b"", manifesto, banco, manifesto + outro, manifesto + banco[:-1],
                         manifesto + banco + banco, manifesto + banco + b"."):
            with patch.object(cifra, "decifrar", return_value=conteudo) as decifrar:
                with self.assertRaises(ValueError):
                    self.recuperar()
                self.assertEqual(decifrar.call_count, 1)
            self.assertFalse(self.raiz.exists())

    def test_somente_gestor_ativo_pode_copiar_projeto_protegido(self):
        self.f.nova("m")
        gestor = token_urlsafe(24)
        self.f.proteger("admin", gestor)
        with self.assertRaises(PermissionError):
            salvar(self.f, self.tmp / "aberta")
        papeis = {p: token_urlsafe(24) for p in ("operador", "supervisor", "auditor")}
        for papel, senha in papeis.items():
            self.f.operador("criar", papel, papel, senha)
        self.t += 901
        with self.assertRaises(PermissionError):
            salvar_cifrada(self.f, self.copia, self.senha)
        self.f.sair()
        with self.assertRaises(PermissionError):
            salvar_cifrada(self.f, self.copia, self.senha)
        for papel, senha in papeis.items():
            with self.subTest(papel=papel):
                self.f.entrar(papel, senha)
                with self.assertRaises(PermissionError):
                    salvar_cifrada(self.f, self.copia, self.senha)
        self.assertEqual(list(self.tmp.iterdir()), [self.tmp / "origem"])

    @unittest.skipUnless(sys.platform == "win32", "Requer Windows CNG")
    def test_projeto_protegido_reabre_sem_sessao_e_retoma_espera(self):
        s = self.f.nova("m")
        s = self.f.agir("m", "autorizar", s["pedido"])
        s = self.f.processar("m", s["pedido"])
        self.assertEqual((s["estado"], s["leituras"], len(s["resultados"])), ("espera", 5, 4))
        gestor, operador, supervisor = (token_urlsafe(24) for _ in range(3))
        self.f.proteger("admin", gestor)
        self.f.operador("criar", "execucao", "operador", operador)
        self.f.operador("criar", "decisao", "supervisor", supervisor)
        info = salvar_cifrada(self.f, self.copia, self.senha)
        self.assertEqual(info, dict(organizacao="org", projeto="alpha", missoes=1, equipes=0, bancos=3))
        self.assertEqual(self.recuperar(), info)
        f = self.abrir(self.raiz)
        self.assertEqual(f.identidade(), dict(protegido=True, nome=None, papel=None, validade=None))
        with self.assertRaises(PermissionError):
            f.ver("m")
        with self.assertRaises(PermissionError):
            f.entrar("admin", self.senha)
        f.entrar("admin", gestor)
        self.assertEqual(f.ver("m"), self.f.ver("m"))
        self.assertEqual(f.cota(), self.f.cota())
        registros = repr((f.auditoria(), self.f.auditoria()))
        self.assertFalse(any(p in registros for p in (gestor, operador, supervisor, self.senha)))
        self.t += 3
        f.entrar("execucao", operador)
        fim = f.processar("m", s["pedido"])
        self.assertEqual((fim["estado"], fim["leituras"], len(fim["resultados"])), ("aprovacao", 11, 10))
        with self.assertRaises(PermissionError):
            f.agir("m", "aprovar", fim["pedido"])
        f.entrar("decisao", supervisor)
        aprovado = f.agir("m", "aprovar", fim["pedido"])
        self.assertEqual((aprovado["estado"], aprovado["leituras"]), ("concluida", 11))
        self.assertEqual(self.f.ver("m")["leituras"], 5)

    @unittest.skipUnless(sys.platform == "win32", "Requer Windows CNG")
    def test_projeto_aberto_e_recusa_de_sobrescrita(self):
        self.f.nova("m")
        for destino in (self.tmp / "invalida.zip", self.f.pasta / "interna.wolf"):
            with self.assertRaises(ValueError):
                salvar_cifrada(self.f, destino, self.senha)
            self.assertFalse(destino.exists())
        with self.assertRaises(ValueError):
            salvar_cifrada(self.f, self.copia, token_urlsafe(6))
        self.assertFalse(self.copia.exists())
        info = salvar_cifrada(self.f, self.copia, self.senha)
        original = sha256(self.copia.read_bytes()).digest()
        with self.assertRaises(ValueError):
            salvar_cifrada(self.f, self.copia, token_urlsafe(24))
        self.assertTrue(sha256(self.copia.read_bytes()).digest() == original)
        self.assertEqual(self.recuperar(), info)
        f = self.abrir(self.raiz)
        self.assertFalse(f.identidade()["protegido"])
        self.assertEqual(f.ver("m"), self.f.ver("m"))
        f.nova("outra")
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertEqual(len(f.listar()), 2)

    @unittest.skipUnless(sys.platform == "win32", "Requer Windows CNG")
    def test_senha_escopo_e_conteudo_invalidos_sem_restauracao_parcial(self):
        self.f.nova("m")
        salvar_cifrada(self.f, self.copia, self.senha)
        for org, projeto, senha in (("org", "alpha", token_urlsafe(24)),
                                    ("outra", "alpha", self.senha), ("org", "beta", self.senha)):
            with self.assertRaises(ValueError):
                restaurar_cifrada(self.copia, self.raiz, org, projeto, senha)
            self.assertFalse(self.raiz.exists())
        original = self.copia.read_bytes()
        for pos in (44, -1):
            dados = bytearray(original)
            dados[pos] ^= 1
            self.copia.write_bytes(dados)
            with self.assertRaises(ValueError):
                self.recuperar()
            self.assertFalse(self.raiz.exists())
        self.copia.write_bytes(original[:-1])
        with self.assertRaises(ValueError):
            self.recuperar()
        self.assertFalse(self.raiz.exists())


if __name__ == "__main__":
    unittest.main()
