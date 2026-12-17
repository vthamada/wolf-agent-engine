"""Provas em diretórios temporários e servidor HTTP de loopback sem contas."""
from contextlib import closing
from dataclasses import replace
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import os
import sqlite3
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from packages.agents import ferramentas as mod
from packages.agents.ferramentas import Ferramentas, Fonte

_CAMPOS = ("sku", "valor")
_DADOS = [{"sku":"<script>", "valor":0}, {"sku":"=3+3", "valor":None}]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.chamadas.append(self.path)
        if self.path == "/lenta":
            sleep(1.5)
        if self.path == "/salto":
            self.send_response(302)
            self.send_header("Location", "/outra")
            self.end_headers()
            return
        api = self.path == "/api"
        dados = (b'[{"sku":"A","valor":0,"privado":"oculto"}]' if api else
                 b'<html><script>proibido</script><a href="/outra">Leia</a></html>')
        self.send_response(200)
        self.send_header("Content-Type","application/json" if api else "text/html")
        self.send_header("Content-Length",str(len(dados)))
        try:
            self.end_headers()
            self.wfile.write(dados)
        except OSError:
            pass


class FerramentasTest(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.fontes = {
            "arquivo": Fonte("arquivo", "dados.csv"),
            "banco": Fonte("banco","fonte.sqlite",_CAMPOS,"estoque"),
            "documento": Fonte("documento","dados.html",_CAMPOS),
            "planilha": Fonte("planilha","dados.xlsx",_CAMPOS),
            "calculo": Fonte("calculo"),
        }
        self.f = self.nova()

    def nova(self, projeto="alpha", fontes=None):
        return Ferramentas(self.raiz, escopo=("empresa",projeto), fontes=fontes or self.fontes,
                            permitir=lambda e,a,n,o: e==("empresa","alpha") and a=="lia" and n==o)

    def web(self):
        srv = self.enterContext(HTTPServer(("127.0.0.1",0), Handler))
        srv.chamadas = []
        t = Thread(target=srv.serve_forever)
        t.start()
        self.addCleanup(t.join, 5)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}", srv.chamadas

    def test_isolamento_e_arquivo(self):
        (self.f.pasta/"dados.csv").write_bytes(b"sku,valor\nA,0\n")
        self.assertIn("A,0", self.f.executar("lia","arquivo",{})["dados"])
        beta = self.nova("beta")
        self.assertNotEqual(self.f.pasta, beta.pasta)
        beta.permitir = lambda *p: True
        with self.assertRaises(ValueError):
            beta.executar("lia","arquivo",{})
        try:
            os.link(self.f.pasta/"dados.csv",beta.pasta/"dados.csv")
        except PermissionError:
            # Sandboxes que bloqueiam a própria criação do hard link.
            dados = SimpleNamespace(st_mode=(self.f.pasta/"dados.csv").stat().st_mode, st_nlink=2)
            with patch.object(Path, "stat", return_value=dados):
                with self.assertRaises(ValueError):
                    mod._livre(self.f.pasta/"dados.csv")
            return
        with self.assertRaises(ValueError):
            beta.executar("lia","arquivo",{})

    def test_banco(self):
        with closing(sqlite3.connect(self.f.pasta/"fonte.sqlite")) as db, db:
            db.execute("CREATE TABLE estoque(sku,valor,outra)")
            db.executemany("INSERT INTO estoque VALUES(?,?,?)",[("A",0,2),("B",None,3)])
        self.assertEqual(self.f.executar("lia","banco",{})["dados"],
                         [{"sku":"A","valor":0},{"sku":"B","valor":None}])
        f = self.nova(fontes={"banco":replace(self.fontes["banco"],linhas=1)})
        with self.assertRaises(ValueError):
            f.executar("lia","banco",{})
        with self.assertRaises(ValueError):
            self.nova(fontes={"banco":replace(self.fontes["banco"],tabela="estoque,outra")})

    def test_pagina_api_limites(self):
        url, chamadas = self.web()
        fontes = dict(pagina=Fonte("pagina",url+"/p"), api=Fonte("api",url+"/api",_CAMPOS))
        f = self.nova(fontes=fontes)
        self.assertEqual(f.executar("lia","pagina",{})["dados"],"Leia")
        self.assertEqual(f.executar("lia","api",{})["dados"],[{"sku":"A","valor":0}])
        for origem in (Fonte("pagina",url+"/salto"),Fonte("pagina",url+"/lenta",prazo_ms=1000),
                       replace(fontes["api"],limite_bytes=10),replace(fontes["pagina"],limite_bytes=10)):
            with self.assertRaises(ValueError):
                self.nova(fontes={origem.operacao:origem}).executar("lia",origem.operacao,{})
        self.assertNotIn("/outra",chamadas)

    def test_documentos(self):
        for n in ("documento","planilha"):
            d = dict(linhas=_DADOS)
            self.f.executar("lia",n,d)
            with self.assertRaises(ValueError):
                self.f.executar("lia",n,d)
        html = (self.f.pasta/"dados.html").read_text("utf8")
        self.assertIn("&lt;script&gt;",html)
        self.assertNotIn("<script>",html)
        with ZipFile(self.f.pasta/"dados.xlsx") as z:
            self.assertIsNone(z.testzip())
            for nome in z.namelist():
                ET.fromstring(z.read(nome))
            folha = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            self.assertFalse(folha.findall(".//{*}f"))
            self.assertIn("=3+3",list(folha.itertext()))
            self.assertIn("0",list(folha.itertext()))

    def test_recusa_escopo_tempo_volume_destino(self):
        url, chamadas = self.web()
        self.fontes.update(pagina=Fonte("pagina",url),api=Fonte("api",url,_CAMPOS))
        for nome, fonte in self.fontes.items():
            args = (dict(linhas=_DADOS) if nome in ("documento","planilha") else
                    dict(expressao=["+",3,3]) if nome=="calculo" else {})
            for f,a,d in ((self.nova(),"outro",args), (self.nova(),"lia",dict(args,destino="outro")),
                          (self.nova(fontes={nome:replace(fonte,limite_bytes=1)}),"lia",args)):
                with self.subTest(nome=nome), self.assertRaises(ValueError):
                    f.executar(a,nome,d)
            def demorar(*a):
                sleep(.005)
                return True
            f = self.nova(fontes={nome:replace(fonte,prazo_ms=1)})
            f.permitir = demorar
            with self.assertRaises(ValueError):
                f.executar("lia",nome,args)
            with self.assertRaises(ValueError):
                self.nova(fontes={nome:replace(fonte,destino="../outro")})
        self.assertEqual(chamadas,[])
        self.assertFalse(list(self.f.pasta.iterdir()))

    def test_revogacao_antes_de_gravar(self):
        valores = iter([True,True,False])
        self.f.permitir = lambda *a: next(valores)
        with self.assertRaises(ValueError):
            self.f.executar("lia","documento",dict(linhas=_DADOS))
        self.assertFalse(list(self.f.pasta.iterdir()))

    def test_calculo(self):
        def calcular(x):
            return self.f.executar("lia","calculo",dict(expressao=x))["dados"]
        self.assertEqual(calcular(["*",["-",7,3],2]),8)
        for x in (["eval",3,4],["//",1,0], ["*",10**12,10**12]):
            with self.assertRaises(ValueError):
                calcular(x)
        prova = mod._ENTRADA.replace("_filho()", """import os, socket
assert "MARCADOR_TESTE" not in os.environ and not os.listdir(".")
import packages.agents.ferramentas as m
limitar = m._limitar
def verificar():
    limitar()
    for funcao in (lambda:open("projeto-vizinho"), socket.socket):
        try:
            funcao()
        except PermissionError:
            continue
        raise AssertionError
m._limitar=verificar
_filho()""")
        with patch.dict(os.environ, MARCADOR_TESTE="sintetico"), patch.object(mod,"_ENTRADA",prova):
            self.assertEqual(calcular(0),0)
