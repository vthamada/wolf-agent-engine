"""Regressão do contrato de leitura, sem navegador ou serviço externo."""
import unittest
from unittest.mock import Mock, patch

from packages.browser import roteiro052 as r


class Roteiros(unittest.TestCase):
    def setUp(self):
        self.agente = "b" * 32
        self.servico = r.Roteiros("navegador")
        self.j = r._Roteiro("https://portal.example/")
        self.j.estado = "manual"
        self.j.enviar = Mock()
        self.servico.janelas[self.agente] = self.j
        self.d = dict(acao="consultar", sessao=self.j.sessao, confirmar=True,
                      caminhos=["/area", "/area/docs"], titulo="Tarefas")

    def test_limites(self):
        for paths in [[], ["/a"]*2, ["/a","/b","/c","/d","/e"], ["/a?x=2"], ["https://portal.example/"],
                      ["//outro.example"], ["/logout"], ["/area/.."], ["/a#b"], ["/%2f"], ["/a\\b"], [False]]:
            with self.assertRaises(ValueError):
                self.servico.executar(dict(self.d, caminhos=paths), self.agente)
        self.j.enviar.assert_not_called()

    def test_sem_delegacao_implicita(self):
        for d in [dict(self.d, sessao="outra"), dict(self.d, confirmar=1), dict(self.d, script="x"),
                  dict(self.d, titulo=""), dict(self.d, titulo="a\n"), dict(self.d, url="/a")]:
            with self.assertRaises(ValueError):
                self.servico.executar(d, self.agente)
        with self.assertRaises(ValueError):
            self.servico.executar(self.d, "c" * 32)
        self.j.enviar.assert_not_called()

    def test_sem_repetir(self):
        self.servico.executar(self.d, self.agente)
        self.servico.parar()
        self.assertEqual(self.j.estado, "incerto")
        with self.assertRaises(ValueError):
            self.servico.executar(self.d, self.agente)
        self.j.enviar.assert_called_once()
        self.assertNotIn("Tarefas", str(self.j.painel()))

    def test_expiracao(self):
        with patch.object(r, "monotonic", return_value=self.j.fim):
            with self.assertRaises(ValueError):
                self.servico.executar(self.d, self.agente)
        self.j.enviar.assert_not_called()

    def test_integridade(self):
        arquivo = Mock()
        arquivo.stat.return_value.st_size = 10
        arquivo.read_bytes.return_value = b"divergente"
        with self.assertRaises(ValueError):
            r.pacote(arquivo)
