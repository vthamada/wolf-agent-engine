"""Pesquisa pública do host para uma estação sem rede. Não acessa o perfil de login."""
import re
from subprocess import SubprocessError
from time import monotonic
from unicodedata import normalize
from urllib.parse import urlsplit

from packages.browser import navegacao050
from packages.browser.navegador049 import _PRAZO, validar_url

_MAXIMO = 3
# Defesa adicional para GETs com efeitos. Só autorize sites públicos de confiança.
_ACOES = re.compile(
    r"logout|logoff|signout|signin|login|sair|desconectar|unsubscribe|descadastrar|"
    r"excluir|apagar|delete|remove|clearcart|confirm|checkout|comprar|addtocart|"
    r"cancel|reset|revoke|revogar|ativar|activate|enviar|submit|salvar|savechanges|"
    r"aprovar|approve|publish|publicar|payment|pagar|changepassword")
_COMANDOS = frozenset("""
    admin api auth oauth session token account conta edit editar update atualizar
    create criar new post put patch add adicionar buy pay order cart carrinho
    subscribe assinar register cadastrar accept aceitar download upload action
    executar run execute send destroy disable enable grant allow authorize autorizar
""".split())


def _destino(url):
    url = validar_url(url)
    caminho = urlsplit(url).path.lower()
    for parte in caminho.split("/"):
        if (parte.startswith((".", "~")) or _ACOES.search(re.sub("[^a-z]", "", parte))
                or _COMANDOS.intersection(re.split("[^a-z]+", parte))):
            raise ValueError("Use o endereço de uma página pública de leitura.")
    if "." in caminho.split("/")[-1] and not caminho.endswith((".html", ".htm", ".txt")):
        raise ValueError("Escolha um documento de texto ou HTML.")
    return url


def validar(url, termo):
    """Validação local sem DNS. A origem e o termo vêm exclusivamente do operador."""
    if type(termo) is not str or not 1 <= len(termo) <= 120 or not termo.isprintable() or not termo.strip():
        raise ValueError("Informe uma expressão de até 120 caracteres.")
    return _destino(url), normalize("NFC", " ".join(termo.split()))


def _identidade(url):
    # Mesmo um servidor que distingue maiúsculas recebe no máximo uma dessas variantes.
    return re.sub(r"/index\.html?$", "", url.lower().rstrip("/"))


def _trecho(texto, inicio):
    # Texto simples. Retirar inclusive controles de terminal e de direção de escrita.
    inicio = max(0, inicio - 230)
    partes = texto[inicio:inicio + 896]
    limpo = "".join(c if c.isprintable() else " " for c in partes)
    return ("… " if inicio else "") + limpo + (" …" if inicio + len(partes) < len(texto) else "")


def pesquisar(url, termo, parar, visitar):
    """Percorre em largura, sem enviar o termo ao site, sem repetir e sem inferência.

    visitar(url) reserva o acesso no chamador, antes da consulta. Uma falha ou
    uma reserva negada interrompe o plano. O chamador persiste o recibo final.
    """
    origem, termo = validar(url, termo)
    host = urlsplit(origem).hostname
    busca = re.compile(re.escape(termo), re.IGNORECASE)
    fila = [origem]
    conhecidas = {_identidade(origem)}
    paginas = 0

    def conferir():
        if parar.is_set():
            raise InterruptedError("Pesquisa interrompida.")
        if monotonic() >= prazo:
            raise TimeoutError("Tempo de leitura esgotado.")

    while fila and paginas < _MAXIMO:
        prazo = monotonic() + _PRAZO
        alvo = fila.pop(0)
        conferir()
        if visitar(alvo) is False:
            raise PermissionError("Consulta não autorizada.")
        conferir()
        try:
            pagina = navegacao050._visitar(alvo, conferir)
        except (InterruptedError, TimeoutError):
            raise
        except (OSError, ValueError, SubprocessError, AssertionError):
            raise OSError("A pesquisa parou por falha de leitura.") from None
        conferir()
        paginas += 1
        texto = normalize("NFC", pagina["texto"])
        achado = busca.search(texto)
        if achado:
            conferir()
            return dict(titulo=host[:100], texto=_trecho(texto, achado.start()),
                        paginas=paginas, encontrado=True)
        for link in pagina["links"]:
            if len(conhecidas) >= _MAXIMO:
                break
            try:
                candidato = _destino(link)
            except ValueError:
                continue
            chave = _identidade(candidato)
            if urlsplit(candidato).hostname == host and chave not in conhecidas:
                conhecidas.add(chave)
                fila.append(candidato)

    conferir()
    return dict(titulo=host[:100], texto="Termo ausente nas páginas consultadas.",
                paginas=paginas, encontrado=False)
