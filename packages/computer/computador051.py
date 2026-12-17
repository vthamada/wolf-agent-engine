"""Ferramentas assistidas, disponíveis exclusivamente na janela individual."""
import sys
from threading import Lock
from time import monotonic, sleep
from wolf_engine import WorkerBusy
from packages.computer.ambientes051 import Ambientes
from packages.computer.estacao052 import Estacoes
from packages.computer.desktop053 import Maquinas
from packages.agents.catalogo_grupos import _id


class Computador:
    def __init__(self, catalogo, navegador):
        self.catalogo = catalogo
        self.trava_catalogo = Lock()
        self.navegador = navegador
        self.trava = Lock()
        self.dono = None
        self.app = self.web = None
        self.ambientes = Ambientes()
        self.estacoes = Estacoes()
        self.maquinas = Maquinas()
        self.leitor = self.roteiro = None
        if sys.platform == "win32":
            from packages.computer.aplicativo051 import Aplicativo
            from packages.browser.sessao051 import Sessoes
            from packages.computer.controle052 import Controle
            from packages.browser.roteiro052 import Roteiros
            self.leitor = Controle()
            self.app = Aplicativo()
            try:
                exe = navegador()
                self.web = Sessoes(exe)
                self.roteiro = Roteiros(exe)
            except OSError:
                pass

    def _editor(self, d, agente):
        with self.trava:
            estado = self.app.executar({"acao": "estado"})
            if estado["estado"] == "encerrado":
                self.dono = None
            if self.dono and self.dono != agente:
                if d == {"acao": "estado"}:
                    return {"estado": "ocupado"}
                raise ValueError()
            if d["acao"] != "abrir" and d != {"acao": "estado"} and self.dono != agente:
                raise ValueError()
            estado = self.app.executar(d)
            self.dono = None if estado["estado"] == "encerrado" else agente
            return estado

    def executar(self, d):
        if type(d) is not dict or set(d) != {"ferramenta", "agente", "pedido"}:
            raise ValueError()
        alvo, agente, pedido = d["ferramenta"], d["agente"], d["pedido"]
        if not _id(agente) or type(pedido) is not dict or type(pedido.get("acao")) is not str or "agente" in pedido:
            raise ValueError()
        # O perfil selecionado identifica o destino. Nenhuma permissão de IA é concedida.
        # O índice do catálogo exige acesso exclusivo até em leitura.
        # Nunca manter a trava enquanto um aplicativo opera ou na pausa geral.
        prazo = monotonic() + 3
        with self.trava_catalogo:
            while True:
                try:
                    perfis = self.catalogo.executar({"acao": "catalogo"})["agentes"]
                    break
                except WorkerBusy:
                    # Há outros leitores do índice fora de Computador. Só repetir
                    # a consulta local de autorização, nunca o comando do agente.
                    if monotonic() >= prazo:
                        raise
                    sleep(.03)
        if not any(a["id"] == agente for a in perfis):
            raise ValueError()
        if alvo == "computador" and pedido == {"acao": "estado"}:
            return {"navegador": bool(self.web), "rascunho": bool(self.app),
                    "leitor": self.leitor.executar(pedido, agente) if self.leitor else None,
                    "estacao": self.estacoes.executar(pedido, agente),
                    "vm": self.maquinas.executar(pedido, agente),
                    "roteiro": self.roteiro.executar(pedido, agente) if self.roteiro else None,
                    "ambiente": self.ambientes.executar(dict(pedido, agente=agente), agente),
                    "editor": self._editor(pedido, agente) if self.app else None,
                    "janela": self._janela(pedido, agente) if self.web else None}
        if alvo == "vm":
            return self.maquinas.executar(pedido, agente)
        if alvo == "estacao":
            return self.estacoes.executar(pedido, agente)
        if alvo == "leitor" and self.leitor:
            return self.leitor.executar(pedido, agente)
        if alvo == "roteiro" and self.roteiro:
            return self.roteiro.executar(pedido, agente)
        if alvo == "rascunho" and self.app:
            return self._editor(pedido, agente)
        if alvo == "navegador" and self.web:
            return self._janela(pedido, agente)
        if alvo == "ambiente":
            return self.ambientes.executar(dict(pedido, agente=agente), agente)
        raise ValueError()

    def _janela(self, pedido, agente):
        d = pedido if pedido["acao"] == "estado" else dict(pedido, agente=agente)
        todas = self.web.executar(d)["sessoes"]
        return next((j for j in todas if j["agente"] == agente), None)

    def parar(self):
        self.maquinas.parar()
        if self.roteiro:
            self.roteiro.parar()
        self.estacoes.parar()
        self.ambientes.parar()
        if self.leitor:
            self.leitor.parar()
        if self.app:
            self.app.parar()
        if self.web:
            self.web.parar()

    def fechar(self):
        self.maquinas.fechar()
        self.estacoes.fechar()
        self.ambientes.fechar()
        if self.leitor:
            self.leitor.fechar()
        if self.roteiro:
            self.roteiro.fechar()
        if self.app:
            self.app.fechar()
        if self.web:
            self.web.fechar()
