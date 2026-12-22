"""Ponte local do Estúdio para projetos protegidos. Nenhum caminho vem do navegador."""
from pathlib import Path
import secrets
from threading import Lock
import time

from packages.security import acesso
from packages.core.caminhos import caminho_local
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro, validar_identificador


class Encerrada(PermissionError):
    pass


def _exigir(valor):
    if not valor:
        raise ValueError("Pedido indisponível.")


def _campos(d, *nomes):
    _exigir(type(d) is dict and d.keys() == {"acao", *nomes})


class Central:
    """Uma sessão independente por janela autenticada. A identidade fica na Fila."""

    def __init__(self, projetos):
        self.raiz = Path(projetos).absolute()
        self._sessoes = {}
        self._trava = Lock()

    def _registrar(self, fila):
        info = fila.identidade()
        _exigir(info["protegido"] and info["nome"])
        token = secrets.token_urlsafe(32)
        self._sessoes[token] = (fila, Lock(), info["validade"])
        org, projeto = fila.escopo
        return dict(token=token, organizacao=org, projeto=projeto, usuario=info["nome"],
                    papel=info["papel"], validade=info["validade"])

    def _nova(self, org, projeto, usuario, senha):
        _exigir(acesso._codificar(senha) is not None)
        destino = self.raiz / ("projeto-" + chave_registro((org, projeto)))
        # mkdir exclusivo impede que a ativação capture um índice existente.
        destino.mkdir(mode=0o700)
        fila = Fila(self.raiz, org, projeto)
        fila.proteger(usuario, senha)
        return fila

    def _abrir(self, pedido):
        _campos(pedido, "organizacao", "projeto", "usuario", "senha")
        org, projeto, usuario = (validar_identificador(pedido[k]) for k in ("organizacao", "projeto", "usuario"))
        caminho_local(self.raiz)
        if pedido["acao"] == "instalar":
            _exigir(projeto == "administracao")
            _exigir(acesso._codificar(pedido["senha"]) is not None)
            self.raiz.mkdir(mode=0o700, parents=True, exist_ok=True)
            _exigir(not any(self.raiz.iterdir()))
            # Arbitragem entre duas instâncias que viram a mesma raiz vazia.
            with (self.raiz / "WOLF-organizacao").open("xb") as f:
                f.write(chave_registro(org).encode("ascii"))
            fila = self._nova(org, projeto, usuario, pedido["senha"])
        else:
            fila = Fila(self.raiz, org, projeto, existente=True)
            fila.entrar(usuario, pedido["senha"])
        return self._registrar(fila)

    def _limpar(self):
        agora = int(time.time())
        for token, (fila, trava, validade) in list(self._sessoes.items()):
            if validade <= agora and not trava.locked():
                self._sessoes.pop(token)
                fila.sair()

    def habilitada(self, token):
        with self._trava:
            self._limpar()
            return token in self._sessoes

    def executar(self, area, pedido, token=""):
        _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
        acao = pedido["acao"]
        with self._trava:
            self._limpar()
            if area == "acesso" and acao in ("instalar", "entrar"):
                _exigir(not token and len(self._sessoes) < 12)
                return self._abrir(pedido)
            entrada = self._sessoes.get(token)
            if not entrada:
                raise Encerrada()
            fila, trava, _ = entrada
            if acao == "sair" and area == "acesso":
                _campos(pedido)
                self._sessoes.pop(token)
                if not trava.locked():
                    fila.sair()
                return {}
            _exigir(trava.acquire(blocking=False))
        try:
            if not fila.identidade()["nome"]:
                raise Encerrada()
            resultado = self._agir(fila, area, pedido)
            if area == "acesso" and acao == "senha":
                with self._trava:
                    self._sessoes.pop(token, None)
                return {}
            if not fila.identidade()["nome"]:
                raise Encerrada()
            with self._trava:
                if token not in self._sessoes:
                    raise Encerrada()
            return resultado
        except Encerrada:
            with self._trava:
                self._sessoes.pop(token, None)
            raise
        finally:
            with self._trava:
                if token not in self._sessoes:
                    fila.sair()
                trava.release()

    def _agir(self, fila, area, pedido):
        if area == "conversas":
            from packages.orchestration import entregas
            return entregas.executar(fila, pedido)
        if area == "operacao":
            from packages.enterprise import implantacao
            return implantacao.executar(fila, pedido)
        if area == "piloto":
            from packages.security import governanca
            return governanca.executar(fila, pedido)
        if area == "contas":
            from apps.studio import contas_ui
            return contas_ui.executar(fila, pedido)
        if area == "diario":
            from apps.studio import diario_ui
            return diario_ui.executar(fila, pedido)
        if area == "recuperacao":
            from apps.studio import recuperacao_ui
            return recuperacao_ui.executar(fila, pedido)
        _exigir(area == "acesso")
        acao = pedido["acao"]
        if acao == "estado":
            _campos(pedido)
            return fila.identidade()
        if acao == "auditoria":
            _campos(pedido)
            return dict(eventos=fila.auditoria())
        if acao == "projeto":
            _campos(pedido, "projeto", "usuario", "senha")
            projeto = validar_identificador(pedido["projeto"])
            with fila._conexao("administrar", "abrir_projeto", chave_registro(projeto)):
                _exigir(fila.escopo[1] == "administracao" and projeto != "administracao")
                nova = self._nova(fila.escopo[0], projeto, validar_identificador(pedido["usuario"]), pedido["senha"])
                nova.sair()
            return dict(projeto=projeto)
        if acao == "equipe":
            _campos(pedido)
        elif acao == "criar":
            _campos(pedido, "usuario", "papel", "senha")
            fila.operador(acao, pedido["usuario"], pedido["papel"], pedido["senha"])
        elif acao in ("suspender", "reativar"):
            _campos(pedido, "usuario")
            _exigir(pedido["usuario"] != fila._sessao.nome)
            fila.operador(acao, pedido["usuario"])
        elif acao == "senha":
            _campos(pedido, "senha")
            fila.operador(acao, fila._sessao.nome, senha=pedido["senha"])
            return {}
        else:
            raise ValueError("Ação desconhecida.")
        return dict(operadores=fila.operadores())
