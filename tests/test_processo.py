"""Provedores locais sobre dados sintéticos, inclusive com o código em zipapp."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from packages.providers import processo
from packages.core.execucao import RespostaOmitida, TurnoCancelado, TurnoInterrompido


INTEGRIDADE = [["r00001", "known", None, "missing", None]]
VARIACAO = [["r00002", "known", 12, "known", 0]]
ROOT = Path(__file__).resolve().parents[1]


def encaminhar(**opcoes):
    return processo.despachar("processo", "integridade", "cobertura", INTEGRIDADE, **opcoes)


class ProcessoTest(unittest.TestCase):
    def test_mesmo_contrato_em_dois_provedores(self):
        for etapa, modelos, dados, motivo in (
            ("integridade", ("cobertura", "cadastro"), INTEGRIDADE, "ausente"),
            ("variacao", ("limiar", "robusto"), VARIACAO, "ficou_zero"),
        ):
            for modelo in modelos:
                for perfil in ("local", "processo"):
                    recebido = processo.despachar(perfil, etapa, modelo, dados)
                    self.assertEqual(recebido, [{"ref": dados[0][0], "motivo": motivo}])

    def test_dez_mil_linhas_e_limite_de_entrada(self):
        dados = [[f"r{i:05d}", "known", None, "failed", None] for i in range(10000, 0, -1)]
        resultado = processo.despachar("processo", "integridade", "cadastro", dados)
        self.assertEqual(resultado, [dict(ref=f"r{i:05d}", motivo="falhou") for i in range(1, 10001)])
        with patch.object(processo, "_executar") as executar:
            with self.assertRaises(ValueError):
                processo.despachar("processo", "integridade", "cadastro", dados + dados[:1])
            executar.assert_not_called()

    def test_recusa_antes_de_despachar(self):
        with patch.object(processo, "_executar") as executar:
            for p, etapa, modelo, dados in (
                ("externo", "integridade", "cadastro", INTEGRIDADE),
                ("processo", "integridade", "limiar", INTEGRIDADE),
                ("processo", "integridade", "cadastro", VARIACAO),
                ("processo", "variacao", "robusto", [["texto-externo", "known", 1, "known", 2]]),
            ):
                with self.assertRaises(ValueError) as erro:
                    processo.despachar(p, etapa, modelo, dados)
                self.assertNotIn("texto-externo", str(erro.exception))
            for prazo in (True, -1, 0, float("nan"), float("inf"), 301):
                with self.assertRaises(ValueError):
                    encaminhar(timeout=prazo)
            executar.assert_not_called()

    def test_perfil_temporario_sem_ambiente_pessoal(self):
        checar = """import os, sys
assert sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.no_site
assert 'WOLF_MARCA_TESTE' not in os.environ
assert os.path.samefile(os.environ['HOME'], os.getcwd())
assert all(os.environ[k] == os.environ['HOME'] for k in ('USERPROFILE','TMP','TEMP','TMPDIR'))
"""
        with patch.dict(os.environ, WOLF_MARCA_TESTE="dado-ficticio"), \
                patch.object(processo, "_INICIO", checar + processo._INICIO):
            self.assertEqual(encaminhar(), [dict(ref="r00001", motivo="ausente")])

    def test_expiracao_encerra_filho_real(self):
        filhos = []
        abrir = subprocess.Popen

        def vigiar(*args, **kwargs):
            filhos.append(abrir(*args, **kwargs))
            return filhos[-1]

        with patch.object(processo, "_INICIO", "import time\ntime.sleep(30)"), \
                patch.object(subprocess, "Popen", side_effect=vigiar):
            with self.assertRaises(TimeoutError):
                encaminhar(timeout=0.15)
        self.assertEqual(len(filhos), 1)
        self.assertIsNotNone(filhos[0].poll())

    def test_vigia_apos_saida_parcial_nao_libera_alternativa(self):
        with patch.object(processo, "Timer") as vigia, patch.object(subprocess, "Popen") as abrir:
            filho = abrir.return_value.__enter__.return_value
            filho.poll.return_value = None

            def ler(limite):
                vigia.call_args.args[1]()
                filho.poll.return_value = -9
                return b'[1,"texto-externo"'

            filho.stdout.read.side_effect = ler
            filho.wait.return_value = -9
            with self.assertRaises(TurnoInterrompido) as erro:
                encaminhar()
            filho.kill.assert_called_once()
            self.assertNotIn("texto-externo", str(erro.exception))
            self.assertIsNone(erro.exception.__context__)

    def test_erro_saida_excessiva_e_resposta_de_outro_pedido(self):
        for codigo in (
            "raise RuntimeError('texto-externo')",
            "import sys\nsys.stdout.buffer.write(b'a' * 3000000)",
            "print('texto-externo')",
            """print('[1,"outro",[]]')""",
        ):
            with patch.object(processo, "_INICIO", codigo):
                with self.assertRaises(RuntimeError) as erro:
                    encaminhar()
                self.assertNotIn("texto-externo", str(erro.exception))

    def test_fim_espontaneo_do_filho_e_resposta_corrompida(self):
        for codigo, tipo in (
            ("import sys\nsys.exit(0)", TurnoInterrompido),
            ("import sys\nsys.exit(2)", TurnoInterrompido),
            (processo._INICIO.replace("sys.exit(_worker())", "_worker()\nsys.exit(2)"), TurnoInterrompido),
            ("print('texto-externo')", RuntimeError),
        ):
            with patch.object(processo, "_INICIO", codigo), self.assertRaises(RuntimeError) as erro:
                encaminhar()
            self.assertIs(type(erro.exception), tipo)
            self.assertNotIn("texto-externo", str(erro.exception))
            self.assertIsNone(erro.exception.__context__)

    def test_omissao_exige_resumo_correto_e_subsequencia_sem_outras_falhas(self):
        consulta = [["r00001", "known", 8, "known", 2], ["r00003", "known", 8, "known", 8]]
        dados = [2, "variacao", "limiar", VARIACAO, consulta]
        resumo = sha256(processo._codificar(dados)).hexdigest()
        esperado = processo.analisar("variacao", "limiar", VARIACAO, consulta=consulta)
        a, b = esperado["respostas"]
        for chave, parcial, tipo in (
            (resumo, dict(esperado, respostas=[b]), RespostaOmitida),
            (resumo, dict(esperado, respostas=[a]), RespostaOmitida),
            (resumo, dict(esperado, respostas=[]), RespostaOmitida),
            (resumo, dict(esperado, achados=[]), RespostaOmitida),
            ("0" * 64, dict(esperado, respostas=[]), RuntimeError),
            (resumo, dict(esperado, respostas=[b, a]), RuntimeError),
            (resumo, dict(esperado, respostas=[a, a]), RuntimeError),
            (resumo, dict(esperado, respostas=[dict(a, motivo="alta")]), RuntimeError),
            (resumo, dict(esperado, respostas=[], extra=True), RuntimeError),
        ):
            saida = processo._codificar([2, chave, parcial])
            with patch.object(processo, "_executar", return_value=saida), self.assertRaises(RuntimeError) as erro:
                processo.despachar("processo", "variacao", "limiar", VARIACAO, consulta=consulta)
            self.assertIs(type(erro.exception), tipo)

    def test_omissao_da_versao_um_confere_o_lote_que_saiu(self):
        lote = [list(INTEGRIDADE[0])]

        def resposta(pedido, fim):
            lote[0][3] = "known"
            return processo._codificar([1, sha256(pedido).hexdigest(), []])

        with patch.object(processo, "_executar", side_effect=resposta), self.assertRaises(RespostaOmitida):
            processo.despachar("processo", "integridade", "cobertura", lote)

    def test_classificacao_preservada_sem_texto_da_excecao(self):
        for tipo in (RespostaOmitida, TurnoInterrompido, TurnoCancelado, RuntimeError, ValueError):
            with patch.object(processo, "_executar", side_effect=tipo("texto-externo")), \
                    patch.object(processo, "monotonic", side_effect=[0, 20]), self.assertRaises(RuntimeError) as erro:
                encaminhar(timeout=15)
            self.assertIs(type(erro.exception), RuntimeError if tipo is ValueError else tipo)
            self.assertIsNone(erro.exception.__context__)
            self.assertNotIn("texto-externo", str(erro.exception))

    def test_rejeita_referencia_motivo_campos_e_ordem(self):
        ok = dict(ref="r00001", motivo="ausente")
        dados = INTEGRIDADE + [["r00002", "known", None, "missing", None]]
        for resposta in (
            [dict(ok, ref="r00003")], [dict(ok, motivo="entrou")], [dict(ok, motivo="alta")],
            [dict(ok, outro="texto-externo")], [ok, ok], [dict(ok, ref="r00002"), ok], None,
        ):
            with patch.object(processo, "analisar", return_value=resposta):
                with self.assertRaises(RuntimeError):
                    processo.despachar("local", "integridade", "cobertura", dados)

    def test_worker_em_zipapp_sem_checkout(self):
        with TemporaryDirectory(prefix="wolf-zip-") as tmp:
            pasta = Path(tmp)
            pacote = pasta / "WOLF.pyzw"
            with ZipFile(pacote, "w") as z:
                for nome in ("packages", "packages/providers", "extensions", "extensions/local"):
                    z.writestr(nome + "/__init__.py", "")
                for nome in ("packages/core/__init__.py", "packages/core/execucao.py", "packages/providers/processo.py",
                             "extensions/local/analistas.py"):
                    z.write(ROOT / nome, nome)
                z.writestr("__main__.py", """from packages.providers.processo import despachar
resultado = despachar('processo', 'variacao', 'limiar', [['r00002','known',12,'known',0]])
if resultado != [dict(ref='r00002',motivo='ficou_zero')]:
    raise SystemExit(1)
""")
            ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR")}
            executaveis = [Path(sys.executable)]
            if os.name == "nt":
                ambiente["SystemRoot"] = os.environ["SystemRoot"]
                pythonw = Path(sys.executable).with_name("pythonw.exe")
                if pythonw.is_file():
                    executaveis.append(pythonw)
            for python in executaveis:
                r = subprocess.run([str(python), "-I", "-B", "-S", "WOLF.pyzw"], cwd=pasta, env=ambiente,
                                   capture_output=True, timeout=35,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.assertEqual(r.returncode, 0)
            self.assertEqual(list(pasta.iterdir()), [pacote])
