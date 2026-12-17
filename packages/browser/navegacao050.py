"""Sessão descartável de leitura assistida no Desktop. Sem credenciais ou escrita."""
from secrets import token_hex
from threading import Lock, Timer
from time import monotonic
from urllib.parse import urljoin, urlsplit

from packages.browser import navegador049 as leitor


_PAGINAS = 12
_LINKS = 32
_VALIDADE = 600
_CONFIRMACAO = 60


def _exigir(ok):
    if not ok:
        raise ValueError("Confira a sessão e a autorização para esta página.")


class _Links(leitor._Estatico):
    """Seleciona apenas destinos verificáveis. O rótulo exibido é o próprio URL."""
    def __init__(self, origem):
        super().__init__()
        self.origem = origem
        self.links = []
        self.base = False

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "base":
            self.base = True
        if self.oculto or tag != "a" or len(self.links) == _LINKS:
            return
        hrefs = [v for k, v in attrs if k == "href"]
        if len(hrefs) != 1 or not hrefs[0] or "download" in dict(attrs):
            return
        alvo = hrefs[0]
        if (len(alvo) > 1024 or not alvo.isascii() or not alvo.isprintable()
                or alvo.strip() != alvo or alvo.startswith("//")
                or any(c in alvo for c in ("?", "#", "\\"))):
            return
        try:
            url = leitor.validar_url(urljoin(self.origem, alvo))
        except ValueError:
            return
        if (urlsplit(url).netloc == urlsplit(self.origem).netloc
                and url != self.origem and url not in self.links):
            self.links.append(url)


def _visitar(url, conferir):
    conferir()
    exe = leitor._navegador()
    tipo, fonte = leitor._baixar(url, conferir)
    conferir()
    documento = leitor._documento(tipo, fonte, conferir)
    links = []
    if tipo == "text/html":
        parser = _Links(url)
        for pos in range(0, len(fonte), 16384):
            conferir()
            parser.feed(fonte[pos:pos + 16384])
        parser.close()
        if not parser.base:
            links = parser.links
    texto = leitor._renderizar(exe, documento, conferir)
    return dict(url=url, texto=texto, links=links)


class Navegacao:
    """Uma sessão por janela. A trava nunca permanece presa durante a visita."""
    def __init__(self):
        self._trava = Lock()
        self._fim = False
        self._timer = None
        self._limpar()

    def _limpar(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        self._sessao = None
        self._origem = None
        self._versao = 0
        self._estado = "vazia"
        self._expira = 0
        self._alvo = ""
        self._confirmar_ate = 0
        self._historico = []
        self._cache = {}
        self._tentativas = 0

    def _expirar(self, sessao):
        with self._trava:
            if self._sessao == sessao:
                self._limpar()

    def _mudar(self, estado):
        self._versao += 1
        self._estado = estado
        self._alvo = ""
        self._confirmar_ate = 0

    def _painel(self):
        pagina = self._cache[self._historico[-1]] if self._historico else None
        if pagina:
            pagina = dict(pagina, links=list(pagina["links"]))
        return dict(sessao=self._sessao, versao=self._versao, estado=self._estado,
                    pagina=pagina, voltar=len(self._historico) > 1, alvo=self._alvo,
                    salvo=self._alvo in self._cache, restantes=_PAGINAS - self._tentativas)

    def parar(self):
        """A parada geral descarta inclusive uma autorização ainda não enviada."""
        with self._trava:
            if self._sessao:
                self._mudar("manual")

    def fechar(self):
        with self._trava:
            self._fim = True
            self._limpar()

    def _preparar(self, d):
        _exigir(self._estado == "pronta")
        if self._historico:
            _exigir(set(d) == {"acao", "sessao", "versao", "link"} and type(d["link"]) is int)
            links = self._cache[self._historico[-1]]["links"]
            _exigir(0 <= d["link"] < len(links))
            url = links[d["link"]]
        else:
            _exigir(set(d) == {"acao", "sessao", "versao", "url"})
            url = leitor.validar_url(d["url"])
        _exigir(self._origem is None or urlsplit(url).netloc == self._origem)
        _exigir(url in self._cache or self._tentativas < _PAGINAS)
        self._mudar("confirmar")
        self._alvo = url
        self._confirmar_ate = monotonic() + _CONFIRMACAO

    def _mostrar(self, url):
        self._historico.append(url)
        self._historico = self._historico[-_PAGINAS:]
        self._mudar("pronta")
        return self._painel()

    def executar(self, d):
        _exigir(type(d) is dict and type(d.get("acao")) is str)
        acao = d["acao"]
        with self._trava:
            _exigir(not self._fim)
            if d == {"acao": "nova"}:
                self._limpar()
                self._sessao = token_hex(16)
                self._expira = monotonic() + _VALIDADE
                self._timer = Timer(_VALIDADE, self._expirar, args=(self._sessao,))
                self._timer.daemon = True
                self._timer.start()
                self._mudar("pronta")
                return self._painel()
            _exigir(self._sessao and d.get("sessao") == self._sessao)
            if monotonic() >= self._expira:
                self._limpar()
                raise ValueError("Sessão de leitura encerrada.")
            if acao in ("encerrar", "assumir", "estado"):
                _exigir(set(d) == {"acao", "sessao"})
                if acao == "encerrar":
                    self._limpar()
                    return {}
                if acao == "assumir":
                    self._mudar("manual")
                if self._estado == "confirmar" and monotonic() >= self._confirmar_ate:
                    self._mudar("pronta")
                return self._painel()

            _exigir(type(d.get("versao")) is int and d["versao"] == self._versao)
            if acao == "preparar":
                self._preparar(d)
                return self._painel()
            if acao in ("retomar", "voltar", "cancelar"):
                _exigir(set(d) == {"acao", "sessao", "versao"})
                if acao == "retomar":
                    _exigir(self._estado == "manual")
                elif acao == "voltar":
                    _exigir(self._estado == "pronta" and len(self._historico) > 1)
                    self._historico.pop()
                else:
                    _exigir(self._estado == "confirmar")
                self._mudar("pronta")
                return self._painel()

            _exigir(acao == "abrir" and self._estado == "confirmar"
                    and set(d) == {"acao", "sessao", "versao", "url", "confirmar"}
                    and d["confirmar"] is True and d["url"] == self._alvo
                    and monotonic() < self._confirmar_ate)
            url = self._alvo
            if url in self._cache:
                return self._mostrar(url)
            self._origem = urlsplit(url).netloc
            self._tentativas += 1
            self._mudar("lendo")
            chave = (self._sessao, self._versao)
            prazo = monotonic() + leitor._PRAZO

        def conferir():
            with self._trava:
                if chave != (self._sessao, self._versao) or monotonic() >= self._expira:
                    raise InterruptedError()
                if monotonic() >= prazo:
                    raise TimeoutError()

        try:
            pagina = _visitar(url, conferir)
            conferir()
        except Exception:
            # Não expor URL, HTML ou detalhes de rede. Não repetir a visita.
            with self._trava:
                if chave == (self._sessao, self._versao):
                    self._mudar("pronta")
            raise ValueError("Leitura interrompida ou indisponível.") from None
        with self._trava:
            _exigir(chave == (self._sessao, self._versao) and monotonic() < self._expira)
            self._cache[url] = pagina
            return self._mostrar(url)
