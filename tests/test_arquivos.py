"""Importação imutável, exportação aprovada e retomada sem o arquivo de origem."""

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.core.arquivos import importar, exportar
from packages.orchestration.fila import Fila

ROOT = Path(__file__).resolve().parents[1]


class ArquivosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.fila = Fila(self.pasta, "org", "alpha")
        self.csv = self.pasta / "itens.csv"
        shutil.copyfile(ROOT / "fixtures/catalogo-exemplo.csv", self.csv)

    def test_fluxo_sem_origem_em_seis_processos(self):
        def executar(*args):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", str(ROOT / "wolf.py"),
                                "--pasta", str(self.pasta), "--organizacao", "org", *args],
                               cwd=self.pasta, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)

        inicial = executar("importar", "saida", str(self.csv))
        self.csv.write_text("item,valor\nALTERADO,100", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.fila.nova("saida", arquivo=self.csv)
        s = executar("agir", "saida", "autorizar", "--pedido", inicial["pedido"])
        s = executar("processar", "saida", "--pedido", s["pedido"])
        self.assertEqual((s["estado"], s["leituras"], s["chamadas"]), ("aprovacao", 10, 0))
        self.assertNotIn("SKU-", json.dumps(s["trilha"]))
        self.assertNotIn("ALTERADO", json.dumps(s))
        self.assertNotIn(self.csv.name, json.dumps(s))
        self.assertEqual(s["resultados"][3]["value"], 7.5)
        destino = self.pasta / "entrega.csv"
        with self.assertRaises(PermissionError):
            exportar(destino, s)
        self.assertFalse(destino.exists())
        aprovado = executar("agir", "saida", "aprovar", "--pedido", s["pedido"])
        self.assertEqual([r["item"] for r in aprovado["propostas"]], ["SKU-006", "SKU-002", "SKU-008"])
        self.assertEqual(executar("exportar", "saida", str(destino))["exportados"], 10)
        reaberto = executar("ver", "saida")
        self.assertEqual(reaberto, dict(aprovado, relogio=reaberto["relogio"]))
        with destino.open(encoding="utf-8-sig", newline="") as f:
            linhas = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual((linhas[1]["valor"], linhas[5]["valor"], linhas[5]["qualidade"]), ("0", "", "missing"))
        self.assertEqual(linhas[3]["valor"], "7,5")
        antes = destino.read_bytes()
        with self.assertRaises(FileExistsError):
            exportar(destino, aprovado)
        self.assertEqual(antes, destino.read_bytes())
        with self.assertRaises(PermissionError):
            self.fila.equipe("saida")
        with self.assertRaises(ValueError):
            self.fila.nova("simulado", arquivo=self.csv, modo="delegado")

    def test_limites_e_entradas_indevidas(self):
        for linha in ("item,valor\n", "x,y\na,2", "item,valor\na,1,2", "item,valor\na,1\na,1",
                      "item,valor\na,NaN", "item,valor\n-0001,10", "item,valor\nx,9999999999999999999",
                      "item,valor\nx,=A1", "item,valor\n=cmd,8", "item,valor\n+0001,2", "item,valor\n@x,3",
                      "item,valor\nx,Infinity", "item,valor\n\"a\nb\",0", "item,valor\n" + "a" * 1_000_000):
            with self.subTest(prefixo=linha[:18]), self.assertRaises(ValueError):
                self.csv.write_text(linha, encoding="utf-8")
                self.fila.nova("inadmissivel", arquivo=self.csv)
        self.assertEqual(self.fila.listar(), [])
        self.csv.write_bytes(b"item,valor\nA,\xff")
        with self.assertRaises(ValueError):
            importar(self.csv)

    def test_entrada_e_perfil_vinculados_ao_pedido_e_ao_banco(self):
        def conferir(raiz, item, perfil):
            fila = Fila(self.pasta / raiz, "org", "alpha", relogio=lambda: 100)
            self.csv.write_text(f"item,valor\n{item},1\n", encoding="utf-8")
            s = fila.nova("m", arquivo=self.csv, perfil=perfil)
            s = fila.agir("m", "autorizar", s["pedido"])
            return fila, fila.processar("m", s["pedido"])

        a, inicial = conferir("a", "X", "qualidade")
        for raiz, item, perfil in (("b", "Y", "qualidade"), ("c", "X", "disponibilidade")):
            outra, atual = conferir(raiz, item, perfil)
            self.assertNotEqual(inicial["pedido"], atual["pedido"])
            with self.assertRaises(PermissionError):
                outra.agir("m", "aprovar", inicial["pedido"])
            self.assertEqual(outra.ver("m")["estado"], "aprovacao")
            shutil.copyfile(next(a.pasta.rglob("missao.sqlite")), next(outra.pasta.rglob("missao.sqlite")))
            with self.assertRaises(ValueError):
                outra.ver("m")

    def test_numeros_preservados_ou_recusados_sem_arredondamento(self):
        for campo in ("1000000000000000.01", "1000000000000000.02", "9223372036854775808.0"):
            self.csv.write_text("item,valor\nx," + campo, encoding="utf-8")
            with self.assertRaises(ValueError):
                importar(self.csv)
        self.csv.write_text("item;valor\nx;9223372036854775807,00\ny;0,000000000001", encoding="utf-8")
        self.assertEqual(importar(self.csv), [["x", 2**63 - 1], ["y", 1e-12]])

    def test_exportacao_interrompida_nao_publica_parcial(self):
        s = self.fila.nova("saida", arquivo=self.csv)
        s = self.fila.agir("saida", "autorizar", s["pedido"])
        s = self.fila.processar("saida", s["pedido"])
        s = self.fila.agir("saida", "aprovar", s["pedido"])
        destino = self.pasta / "resultado.csv"
        with patch("packages.core.arquivos.os.fsync", side_effect=OSError()), self.assertRaises(OSError):
            exportar(destino, s)
        self.assertFalse(destino.exists())
        self.assertFalse(list(self.pasta.glob(".wolf-*.tmp")))
        with patch("packages.core.arquivos.os.fsync", side_effect=lambda _: destino.write_bytes(b"existente")):
            with self.assertRaises(FileExistsError):
                exportar(destino, s)
        self.assertEqual(destino.read_bytes(), b"existente")
        with patch.object(Path, "is_symlink", side_effect=AssertionError("acesso indevido")):
            with self.assertRaises(ValueError):
                importar("//teste.invalid/remoto/itens.csv")
            with self.assertRaises(ValueError):
                exportar("//teste.invalid/remoto/saida.csv", s)

    def test_retomada_preserva_referencias_longas(self):
        self.csv.write_text("item,valor\n" + "".join(f"cod-{i},{i}\n" for i in range(101)), encoding="utf-8-sig")
        s = self.fila.nova("lote", arquivo=self.csv)
        s = self.fila.agir("lote", "autorizar", s["pedido"])

        def interromper(fase, item, *_):
            if fase == "after_commit" and item == "i00099":
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            self.fila.agir("lote", "avancar", s["pedido"], corte=interromper)
        nova = Fila(self.pasta, "org", "alpha")
        antigo = nova.ver("lote")
        self.assertEqual(antigo["leituras"], 99)
        with self.assertRaises(PermissionError):
            nova.agir("lote", "avancar", s["pedido"])
        s = nova.processar("lote", antigo["pedido"])
        self.assertEqual(s["leituras"], 101)
        self.assertEqual([(r["item"], r["value"]) for r in s["resultados"]],
                         [(f"cod-{i}", i) for i in range(101)])
        self.assertEqual(nova.cota()["gasto"], 0)

    def test_pausa_depois_do_item_corrente_nao_repete_consulta(self):
        s = self.fila.nova("pausavel", arquivo=self.csv)
        s = self.fila.agir("pausavel", "autorizar", s["pedido"])
        sinais = iter([False, False, False, True])
        atualizacoes = []
        s = self.fila.processar("pausavel", s["pedido"], pausa=lambda: next(sinais),
                                progresso=lambda n, total: atualizacoes.append((n, total)))
        self.assertEqual(atualizacoes, [(1, 10), (2, 10), (3, 10)])
        self.assertEqual((s["estado"], s["leituras"], len(s["resultados"])), ("pausada", 3, 3))
        nova = Fila(self.pasta, "org", "alpha")
        s = nova.agir("pausavel", "retomar", s["pedido"])
        s = nova.processar("pausavel", s["pedido"], progresso=lambda n, total: atualizacoes.append((n, total)))
        self.assertEqual(atualizacoes, [(n, 10) for n in range(1, 11)])
        self.assertEqual((s["estado"], s["leituras"]), ("aprovacao", 10))

    def test_comparacao_dos_dois_arquivos_da_distribuicao(self):
        for nome in ("exemplo", "revisao"):
            arq = ROOT / "fixtures" / f"catalogo-{nome}.csv"
            s = self.fila.nova(nome, arquivo=arq)
            s = self.fila.agir(nome, "autorizar", s["pedido"])
            s = self.fila.processar(nome, s["pedido"])
            self.fila.agir(nome, "aprovar", s["pedido"])
        d = self.fila.comparar("exemplo", "revisao")
        self.assertEqual((d["total"], d["iguais"], len(d["alteracoes"])), (11, 4, 7))
        self.assertEqual(d["contagens"]["ficou_zero"], 1)
        self.assertEqual(d["contagens"]["recuperado"], 1)
        self.assertEqual(d["contagens"]["saiu"], 1)
        self.assertEqual([s["leituras"] for s in self.fila.listar()], [10, 10])
