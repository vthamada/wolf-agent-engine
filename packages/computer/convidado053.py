"""Painel gráfico da estação WOLF. A única entrada é uma projeção pelo canal serial."""
import base64
from decimal import Decimal, localcontext
import re
from hashlib import sha256
import os
import stat
import json
import struct
import sys
import textwrap
import zlib

LARGURA, ALTURA = 800, 480
APPS = {"inicio": "Início", "notas": "Notas", "calculadora": "Calculadora", "navegador": "Navegador"}
LIMITES = {"nota": 500, "conta": 40, "resultado": 60, "titulo": 100, "texto": 900}
MARINHO = "#122338"
MUTED = "#486078"
MENTA = "#75e1ce"


def _bloco(tipo, dados):
    trecho = tipo + dados
    return struct.pack(">I", len(dados)) + trecho + struct.pack(">I", zlib.crc32(trecho))


def _png(arquivo):
    """XWD do Xvfb local, TrueColor 24 bits em palavras de 32 bits."""
    cab = struct.unpack(">25I", arquivo.read(100))
    if (not 100 <= cab[0] <= 4096 or cab[1:9] != (7, 2, 24, LARGURA, ALTURA, 0, 0, 32)
            or cab[10:17] != (32, 32, LARGURA * 4, 4, 0xff0000, 0xff00, 0xff)
            or cab[19] > 256):
        raise ValueError()
    arquivo.seek(cab[0] + cab[19] * 12)
    pixels = arquivo.read(LARGURA * ALTURA * 4)
    if len(pixels) != LARGURA * ALTURA * 4:
        raise ValueError()
    rgb = bytearray(LARGURA * ALTURA * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = pixels[2::4], pixels[1::4], pixels[::4]
    passo = LARGURA * 3
    linhas = b"".join(b"\0" + rgb[i:i+passo] for i in range(0, len(rgb), passo))
    inicio = struct.pack(">IIBBBBB", LARGURA, ALTURA, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _bloco(b"IHDR", inicio)
            + _bloco(b"IDAT", zlib.compress(linhas, 4)) + _bloco(b"IEND", b""))


def _unicos(pares):
    obj = dict(pares)
    if len(obj) != len(pares):
        raise ValueError()
    return obj


def _exigir(ok):
    if not ok:
        raise ValueError("Cálculo inválido.")


def _calcular(conta):
    _exigir(type(conta) is str and 0 < len(conta) <= 40)
    numero = r"([+-]?[0-9]{1,14}(?:[.,][0-9]{1,8})?)"
    partes = re.fullmatch(r" *" + numero + r" *([+*/-]) *" + numero + r" *", conta)
    _exigir(partes)
    a, op, b = partes.groups()
    with localcontext() as ctx:
        ctx.prec = 32
        a, b = Decimal(a.replace(",", ".")), Decimal(b.replace(",", "."))
        _exigir(op != "/" or b)
        valor = {"+": a.__add__, "-": a.__sub__, "*": a.__mul__, "/": a.__truediv__}[op](b)
        return format(valor.normalize(), "f").replace(".", ",")


def _validar(d):
    if (type(d) is not dict or set(d) != {*LIMITES, "app", "agente", "versao"}
            or type(d["app"]) is not str or d["app"] not in APPS
            or type(d["versao"]) is not int or not 0 <= d["versao"] < 2**63
            or type(d["agente"]) is not str or len(d["agente"]) != 32
            or set(d["agente"]) - set("0123456789abcdef")):
        raise ValueError()
    for k, limite in LIMITES.items():
        s = d[k]
        if (type(s) is not str or len(s) > limite
                or not all(ch.isprintable() or ch == "\n" for ch in s)):
            raise ValueError()


def _linhas(texto, largura, maximo):
    linhas = []
    for trecho in texto.split("\n"):
        linhas.extend(textwrap.wrap(trecho, largura) or [""])
        if len(linhas) > maximo:
            linhas[maximo - 1] = linhas[maximo - 1][:largura-1] + "…"
            break
    return "\n".join(linhas[:maximo])


class Tela:
    def __init__(self, raiz):
        import tkinter as tk
        self.raiz = raiz
        raiz.overrideredirect(True)
        raiz.geometry("800x480+0+0")
        self.c = tk.Canvas(raiz, width=800, height=480, bd=0, highlightthickness=0, cursor="none")
        self.c.pack()
        self._fundo()
        raiz.update()

    def _texto(self, x, y, s, tam, cor, peso="normal", *, ancora="nw", mono=False):
        letra = "DejaVu Sans Mono" if mono else "DejaVu Sans"
        self.c.create_text(x, y, text=s, font=(letra, -tam, peso), fill=cor, anchor=ancora, tags="app")

    def _caixa(self, x, y, w, h, r, cor):
        self.c.create_polygon(x+r, y, x+w-r, y, x+w, y, x+w, y+r, x+w, y+h-r,
                              x+w, y+h, x+w-r, y+h, x+r, y+h, x, y+h, x, y+h-r,
                              x, y+r, x, y, smooth=True, fill=cor, tags="app")

    def _fundo(self):
        c = self.c
        c.configure(bg="#d5ede9")
        c.create_oval(520, 64, 674, 218, fill="#ffbf8c", outline="")
        # Relevo em camadas. Os pontos fora da tela mantêm as bordas preenchidas.
        for cor, pontos in (
            ("#98cec8", [0, 224, 150, 200, 315, 225, 492, 136, 595, 198, 765, 114, 800, 130]),
            ("#529997", [0, 237, 154, 224, 278, 263, 429, 184, 553, 240, 800, 166]),
            ("#306d76", [0, 214, 90, 226, 315, 291, 453, 273, 632, 206, 800, 266]),
            ("#21505d", [0, 272, 190, 294, 328, 330, 548, 285, 735, 232, 800, 229]),
            ("#193c4b", [0, 348, 281, 324, 535, 368, 800, 281]),
        ):
            c.create_polygon(*pontos, 800, 435, 0, 435, fill=cor)
        c.create_rectangle(0, 426, 800, 480, fill=MARINHO, outline="")

    def _barra(self, app):
        for x, largura, (chave, nome) in zip((23, 155, 283, 458), (116, 112, 159, 153), APPS.items()):
            cor = MENTA if chave == app else "#c4d3df"
            if chave == app:
                self._caixa(x, 434, largura, 38, 10, "#254356")
            x += 16
            def linha(*p):
                self.c.create_line(*p, fill=cor, width=2, tags="app")
            if chave == "inicio":
                linha(x, 453, x+8, 445, x+16, 453)
                linha(x+2, 451, x+2, 460, x+14, 460, x+14, 451)
            elif chave == "navegador":
                self.c.create_oval(x, 445, x+16, 461, outline=cor, width=2, tags="app")
                self.c.create_oval(x+5, 445, x+11, 461, outline=cor, tags="app")
                linha(x, 453, x+16, 453)
            else:
                self.c.create_rectangle(x+1, 445, x+15, 461, outline=cor, width=2, tags="app")
                linha(x+4, 450, x+12, 450)
                if chave == "notas":
                    linha(x+4, 455, x+10, 455)
                else:
                    for pos in (x+4, x+10):
                        linha(pos, 454, pos+2, 454)
                        linha(pos, 458, pos+2, 458)
            self._texto(x+26, 453, nome, 14, cor, "bold", ancora="w")
        self.c.create_oval(679, 449, 687, 457, fill=MENTA, outline="", tags="app")
        self._texto(698, 453, "Linux", 14, "#dce8ec", ancora="w")

    def exibir(self, d):
        self.c.delete("app")
        app, texto = d["app"], self._texto
        texto(34, 16, "W O L F", 18, MARINHO, "bold")
        texto(132, 20, "Estação virtual", 14, MARINHO)
        texto(765, 20, "Agente  " + d["agente"][:8], 14, MARINHO, "bold", ancora="ne")
        if app == "inicio":
            texto(40, 108, "Área de trabalho", 37, MARINHO, "bold")
            texto(42, 166, "Notas, cálculos e leitura de páginas", 17, MARINHO)
        else:
            self._caixa(32, 61, 736, 346, 18, "#f9fbfd")
            texto(58, 80, APPS[app], 22, MARINHO, "bold")
            texto(742, 86, "Versão " + str(d["versao"]), 13, MUTED, ancora="ne")
            self.c.create_line(58, 121, 742, 121, fill="#d9e3ee", tags="app")
            if app == "notas":
                texto(58, 141, _linhas(d["nota"], 73, 11) or "Nota vazia", 15, MARINHO, mono=True)
                texto(58, 368, f'{len(d["nota"])} / 500 caracteres', 13, MUTED)
            elif app == "calculadora":
                texto(740, 151, _linhas(d["conta"], 40, 1) or "0", 22, MUTED, ancora="ne", mono=True)
                self._caixa(58, 204, 684, 172, 14, MARINHO)
                texto(82, 225, "RESULTADO", 13, MENTA, "bold")
                texto(718, 265, _linhas(d["resultado"], 26, 2) or "0", 38, "white", ancora="ne", mono=True)
            else:
                texto(58, 133, _linhas(d["titulo"], 60, 2) or "Página", 16, MARINHO, "bold", mono=True)
                texto(58, 183, _linhas(d["texto"], 85, 12), 13, MUTED, mono=True)
        self._barra(app)
        self.raiz.update()
        # Força uma resposta do servidor X antes de ler a imagem compartilhada.
        self.raiz.winfo_pointerxy()


_SLOT = struct.Struct(">8sQ32s32s")
_MARCA = b"WOLF053\0"


def _ler_slot(dados):
    if len(dados) != 512:
        raise ValueError()
    if dados == bytes(512):
        return None
    corpo = dados[:480]
    if sha256(corpo).digest() != dados[480:]:
        return False
    marca, versao, agente, resumo = _SLOT.unpack_from(corpo)
    if marca != _MARCA:
        raise ValueError()
    return versao, agente, resumo


def _registrar(disco, d):
    """Duas posições de 512 bytes em setores distintos. Nunca grava o texto."""
    identidade = sha256(d["agente"].encode("ascii")).digest()
    resumo = sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode("ascii")).digest()
    slots = []
    for offset in (0, 4096):
        disco.seek(offset)
        slots.append(_ler_slot(disco.read(512)))
    if any(s and s[1] != identidade for s in slots):
        raise ValueError()
    validos = [(s[0], i) for i, s in enumerate(slots) if s]
    anterior, pos = max(validos, default=(None, 1))
    if not validos and False in slots:
        raise ValueError()
    if anterior is not None:
        if d["versao"] < anterior:
            raise ValueError()
        if d["versao"] == anterior:
            if slots[pos][2] != resumo:
                raise ValueError()
            return anterior
    corpo = _SLOT.pack(_MARCA, d["versao"], identidade, resumo).ljust(480, b"\0")
    disco.seek(4096 * (1 - pos))
    if disco.write(corpo + sha256(corpo).digest()) != 512:
        raise OSError()
    disco.flush()
    os.fsync(disco.fileno())
    return anterior


def _disco():
    # A variante com disco é ativada exclusivamente pelo init do convidado.
    if os.environ.get("WOLF_DISCO_053") != "1":
        return None
    fd = os.open("/dev/vda", os.O_RDWR | os.O_NOFOLLOW | os.O_EXCL)
    try:
        if not stat.S_ISBLK(os.fstat(fd).st_mode) or os.lseek(fd, 0, os.SEEK_END) != 8388608:
            raise ValueError()
        return os.fdopen(fd, "r+b", buffering=0)
    except Exception:
        os.close(fd)
        raise


class Canal:
    def __init__(self, tela, disco=None):
        self.disco = disco
        self.tela = tela
        self.agente = None

    def processar(self, linha):
        d = json.loads(linha.decode("ascii"), object_pairs_hook=_unicos)
        if (type(d) is dict and set(d) == {"calcular", "agente"}
                and self.agente is not None and d["agente"] == self.agente):
            return {"resultado": _calcular(d["calcular"])}
        _validar(d)
        if self.agente is not None and self.agente != d["agente"]:
            raise ValueError()
        anterior = _registrar(self.disco, d) if self.disco is not None else None
        self.agente = d["agente"]
        self.tela.exibir(d)
        with open("/tmp/Xvfb_screen0", "rb") as arquivo:
            png = _png(arquivo)
        return {"ok": True, "disco": self.disco is not None, "anterior": anterior,
                "versao": d["versao"], "png": base64.b64encode(png).decode("ascii")}


def main():
    import tkinter as tk
    raiz = tk.Tk()
    canal = Canal(Tela(raiz), _disco())
    entrada = sys.stdin.buffer
    print('{"pronto":true}', flush=True)
    while True:
        linha = entrada.readline(24577)
        if not linha:
            break
        try:
            if len(linha) > 24576 or not linha.endswith(b"\n"):
                while linha and not linha.endswith(b"\n"):
                    linha = entrada.readline(24577)
                raise ValueError()
            resposta = canal.processar(linha)
        except Exception:
            resposta = {"ok": False}
        print(json.dumps(resposta, separators=(",", ":")), flush=True)
    if canal.disco is not None:
        canal.disco.close()
    raiz.destroy()


if __name__ == "__main__":
    main()
