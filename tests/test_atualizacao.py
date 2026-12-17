"""Instalação offline em diretório descartável, sem contas ou clientes reais."""
import errno
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from scripts.empacotar_estudio import criar
from estudio import preparar
from apps.desktop import atualizacao as a
from packages.evolution.laboratorio import executar


class AtualizacaoTest(TestCase):
    def setUp(self):
        self.p = Path(self.enterContext(TemporaryDirectory()))
        self.zip = self.p / "pacote.zip"
        criar(self.zip)
        self.hash = a._hash(self.zip.read_bytes())
        self.origem, self.destino, self.copia = [self.p / n for n in ("ativa", "candidata", "copia")]
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))

    def criar(self):
        a.instalar(self.zip, self.hash, self.origem)
        dados = self.origem / a._DADOS
        with a.sessao(dados):
            m = preparar(dados)
            executar(m, dict(area="memoria", pedido=dict(acao="registrar", tipo="individual", texto="Saldo fictício",
                                                       fonte="Amostra", dias=5)))
            r = executar(m, dict(area="fila", pedido=dict(acao="criar", evento="lote", grupo="alpha", prioridade=1)))
            tarefa, = r["missoes"]
            executar(m, dict(area="fila", pedido=dict(acao="avancar", id=tarefa["id"], versao=tarefa["versao"])))

    def conferir(self, pasta):
        m = preparar(pasta)
        tarefa, = executar(m, dict(area="fila", pedido=dict(acao="estado")))["missoes"]
        self.assertEqual((len(tarefa["historico"]), tarefa["tentativas"]), (1, 1))
        nota, = executar(m, dict(area="memoria", pedido=dict(acao="estado")))["itens"]
        self.assertEqual(nota["texto"], "Saldo fictício")

    def atualizar(self):
        return a.atualizar(self.zip, self.hash, self.origem, self.destino, self.copia)

    def test_migrar_e_reverter(self):
        self.criar()
        dados = self.origem / a._DADOS
        antes = a._inventario(dados)
        recibo = self.atualizar()
        self.assertEqual(antes, a._inventario(dados))
        self.conferir(self.destino / a._DADOS)
        (self.destino / a._DADOS / "conhecimento.sqlite").write_bytes(b"interrompida")
        volta = self.p / "retorno"
        a.restaurar(self.copia, recibo, volta)
        self.assertEqual(antes, a._inventario(volta / a._DADOS))
        self.conferir(volta / a._DADOS)
        (self.copia / "LEIA-ME.txt").write_bytes(b"alterado")
        with self.assertRaises(ValueError):
            a.restaurar(self.copia, recibo, self.p / "outra")

    def test_sem_espaco_apos_backup(self):
        self.criar()
        antes = a._inventario(self.origem / a._DADOS)
        escrever = a._escrever

        def falhar(caminho, dados):
            if caminho == self.destino / "WOLF-Estudio.pyz":
                raise OSError(errno.ENOSPC, "disco cheio")
            escrever(caminho, dados)

        with patch.object(a, "_escrever", falhar), self.assertRaises(OSError) as erro:
            self.atualizar()
        self.assertEqual(erro.exception.errno, errno.ENOSPC)
        self.assertEqual((self.destino / a._MARCA).read_bytes(), b"incompleta")
        with self.assertRaises(ValueError), a.sessao(self.destino / a._DADOS):
            self.fail("Destino incompleto aceito.")
        self.assertEqual(antes, a._inventario(self.origem / a._DADOS))
        self.assertEqual(antes, a._inventario(self.copia / a._DADOS))
        self.conferir(self.origem / a._DADOS)

    def test_separacao_13(self):
        self.criar()
        # Simula o layout antigo sem importar ou executar uma cópia do programa 13.
        (self.origem / a._DADOS).rename(self.origem / "dados-estudio")
        with patch.object(a, "_ANTIGO", a._hash((self.origem / a._APP).read_bytes())):
            self.atualizar()
        self.conferir(self.destino / a._DADOS)
        with self.assertRaises(ValueError), a.sessao(self.origem / a._DADOS):
            self.fail()

    def test_sessao_e_formato(self):
        self.criar()
        with a.sessao(self.origem / a._DADOS), self.assertRaises(sqlite3.OperationalError):
            self.atualizar()
        (self.origem / a._MARCA).write_bytes(b"15")
        with self.assertRaises(ValueError):
            self.atualizar()
        with self.assertRaises(ValueError), a.sessao(self.origem / a._DADOS):
            self.fail()

    def test_integridade_e_destino(self):
        with self.assertRaises(ValueError):
            a.instalar(self.zip, "0"*64, self.origem)
        with ZipFile(self.zip, "a") as z:
            z.writestr("../fora", "indevido")
        with self.assertRaises(ValueError):
            a.instalar(self.zip, a._hash(self.zip.read_bytes()), self.origem)
        self.assertFalse(self.origem.exists())
        self.assertFalse((self.p / "fora").exists())

    def test_corte_no_preparo(self):
        self.criar()
        with patch.object(a, "_verificar", side_effect=OSError), self.assertRaises(OSError):
            self.atualizar()
        with self.assertRaises(ValueError), a.sessao(self.destino / a._DADOS):
            self.fail()
        self.conferir(self.origem / a._DADOS)

    def test_bloqueia_pastas_sobrepostas_e_diario(self):
        self.criar()
        with self.assertRaises(ValueError):
            a.atualizar(self.zip, self.hash, self.origem, self.origem / "nova", self.copia)
        (self.origem / a._DADOS / "catalogo.sqlite-wal").touch()
        with self.assertRaises(ValueError):
            self.atualizar()
        self.assertFalse(self.copia.exists())
