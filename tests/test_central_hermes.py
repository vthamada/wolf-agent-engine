"""Confere o lançador sem rede, daemon, perfil real ou credencial."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from extensions.local.analistas import analisar
from ensaios.hermes_acp import central
from packages.orchestration.fila import Fila


def analisar_turno(etapa, modelo, linhas, prazo, *, consulta):
    return analisar(etapa, modelo, linhas, consulta=consulta)


class CentralHermesTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.raiz = self.pasta / "dados"
        self.origem = self.pasta / "artefato"
        self.origem.write_bytes(b"sintetico")

    def test_temporario_misto_com_reabertura_sem_inferencia_extra(self):
        for i, dupla in enumerate((("hermes", "hermes"), ("local", "hermes"), ("hermes", "local"))):
            raiz = self.pasta / str(i)
            turno = Mock(side_effect=analisar_turno)
            canal = central.preparar(raiz, turno, *dupla)
            turno.assert_not_called()
            resultado = central.demonstrar(raiz, canal)
            self.assertEqual(resultado["executores"], ["hermes-acp" if p == "hermes" else "wolf-local" for p in dupla])
            self.assertEqual(turno.call_count, dupla.count("hermes"))
            self.assertEqual([resultado[k] for k in ("releituras", "saldo", "achados", "consultas", "comparacoes")],
                             [0, 1, 5, 1, 36])
            self.assertEqual(Fila(raiz, *central.ESCOPO).analise(*central.PAR)["estado"], "concluida")
            with self.assertRaises(FileExistsError):
                central.preparar(raiz, turno, *dupla)

    def test_restricao_de_dados_tambem_na_chamada_direta(self):
        turno = Mock(side_effect=analisar_turno)
        canal = central.preparar(self.raiz, turno, "hermes", "hermes")
        central.demonstrar(self.raiz, canal)
        variacao = turno.call_args
        for numero in (9, 8.0, True):
            with self.assertRaises(PermissionError):
                canal(*variacao.args, consulta=[["r00006", "known", numero, "known", 2]])
        with self.assertRaises(PermissionError):
            canal("integridade", "cobertura", [], 60, consulta=[])
        self.assertEqual(turno.call_count, 2)

    def test_limite_e_resumo_invalidos(self):
        with patch.object(central, "MAXIMO", 1), self.assertRaises(ValueError):
            central.copiar(BytesIO(b"ab"), self.pasta / "longo")
        with self.assertRaises(ValueError):
            central.copiar(BytesIO(b"ab"), self.pasta / "curto")
        with patch.object(central.ponte, "docker", return_value=(["docker"], {})), patch.object(
                central, "_cliente", return_value=CompletedProcess([], 0, central.prova.IMAGE.encode())) as cliente:
            with self.assertRaises(ValueError), central.ambiente(self.pasta, self.origem):
                self.fail()
            self.assertEqual(cliente.call_count, 1)

    def preparar_cliente(self, falhar=False):
        def executar(cmd, env, *args, **opcoes):
            if args[0] == "image":
                saida = central.prova.IMAGE.encode()
            elif args[:2] == ("volume", "create"):
                saida = args[-1].encode()
            elif falhar and "baixar" in args:
                raise TimeoutExpired("docker", 900)
            else:
                saida = b""
            return CompletedProcess(args, 0, saida)

        self.enterContext(patch.object(central, "SOURCE_SHA", sha256(self.origem.read_bytes()).hexdigest()))
        self.enterContext(patch.object(central.ponte, "docker", return_value=(["docker"], {})))
        return self.enterContext(patch.object(central, "_cliente", side_effect=executar))

    def test_somente_download_com_rede_volume_efemero(self):
        cliente = self.preparar_cliente()
        with central.ambiente(self.pasta, self.origem) as volume:
            self.assertRegex(volume, "^wolf-estudo-001-[a-f0-9]{32}$")
        chamadas = [c.args[2:] for c in cliente.call_args_list]
        self.assertEqual([c[0] for c in chamadas], ["image", "volume", "run", "run", "run", "volume"])
        self.assertEqual(chamadas[-1], ("volume", "rm", volume))
        self.assertEqual([c[-2] for c in chamadas[2:5]], ["verificar", "baixar", "instalar"])
        self.assertEqual(["--network=none" in c for c in chamadas[2:5]], [True, False, True])
        for c in chamadas[2:5]:
            for flag in ("--read-only", "--cap-drop=ALL", "--rm", "--log-driver=none", "--acp", "--cidfile"):
                self.assertIn(flag, c)
            self.assertNotIn(str(self.origem), repr(c))

    def test_limpeza_na_falha_de_preparo(self):
        cliente = self.preparar_cliente(falhar=True)
        with patch.object(central.ponte, "_parar") as parar:
            with self.assertRaises(TimeoutExpired), central.ambiente(self.pasta, self.origem):
                self.fail()
            parar.assert_called_once()
        self.assertEqual(cliente.call_args.args[2:], ("volume", "rm", cliente.call_args_list[1].args[-1]))

    def test_sem_imagem_exige_autorizacao_antes_do_pull(self):
        cliente = Mock(return_value=CompletedProcess([], 1, b""))
        with self.assertRaises(RuntimeError):
            central._imagem(cliente, False)
        self.assertEqual(cliente.call_count, 1)
        cliente.side_effect = [CompletedProcess([], 1, b""), CompletedProcess([], 0, b""),
                               CompletedProcess([], 0, central.prova.IMAGE.encode())]
        central._imagem(cliente, True)
        self.assertEqual(cliente.call_args_list[-2].args, ("pull", "python@" + central.prova.IMAGE))

    def test_cli_exige_origem_explicita_e_nao_revela_erros_privados(self):
        with patch.object(central, "ambiente", side_effect=RuntimeError("marcador-sintetico")) as abrir:
            for args in ([], ["--obt"], ["--arquivo", "a", "--obter"]):
                with self.assertRaises(SystemExit):
                    central.main(args)
            abrir.assert_not_called()
            with redirect_stderr(StringIO()) as saida:
                self.assertEqual(central.main(["--obter"]), 1)
                self.assertNotIn("marcador-sintetico", saida.getvalue())
