"""Ensaios das contas com identidades aleatórias e sondas em memória."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from packages.providers.consumo import Consumo, Rota
from packages.providers.contas import Contas, _modelo
from packages.orchestration.fila import Fila

_ROTA = Rota("codex", "modelo-a", "ref-0123456789abcdef", "assinatura", 4, 90, "publicos")
_PROVA = dict(modelo=_ROTA.modelo, conta=_ROTA.conta, modalidade="assinatura", provedor="codex",
              identidade="a"*64, disponivel=True, modalidade_validada=True)
_RESERVA = dict(dispositivo="pc", fonte="v1", digest="b"*64, dados="publicos", complexidade=2,
                qualidade=70, teto=40)
_E = ("alpha", "grupo", "lia")


class ContaTeste(TestCase):
    def setUp(self):
        self.p = Path(self.enterContext(TemporaryDirectory()))
        self.senha = token_urlsafe(24)
        self.t = 1704067200
        self.f = Fila(self.p, "org", "alpha", relogio=lambda: self.t)
        self.f.proteger("gestor", self.senha)
        for n,p in [("iris","supervisor"),("leo","operador")]:
            self.f.operador("criar",n,p,self.senha)
        self.a = self.entrar("leo")
        self.s = self.entrar("iris")
        self.l = Consumo(self.p, "org", relogio=lambda:self.t)
        self.l.limitar("mes", 20)
        self.prova = dict(_PROVA)
        self.d = dict(agente="lia",grupo="grupo")
        self.r = dict(acao="propor",versao=0,identidade="a"*64,rota=asdict(_ROTA),validade=self.t+500)
        self.ok = dict(acao="atestar",versao=1,prova=_PROVA,evidencia="c"*64)

    def entrar(self,n):
        f = Fila(self.p,"org","alpha",existente=True,relogio=lambda:self.t)
        f.entrar(n, self.senha)
        return Contas(f,verificar=lambda _:self.prova)

    def test_verificar_cliente_sem_guardar_identidade(self):
        a, s = Contas.assinaturas(self.a.fila), Contas.assinaturas(self.s.fila)
        proposta = dict(self.r, **self.d, consultar_cliente=True)
        proposta.pop("identidade")
        revisao = dict(self.ok, **self.d, consultar_cliente=True)
        revisao.pop("prova")
        with patch("packages.providers.assinaturas.modelos_chatgpt") as modelos:
            modelos.return_value = ("operador@example.invalid",[_ROTA.modelo])
            a.executar(proposta)
            modelos.return_value = ("outra@example.invalid",[_ROTA.modelo])
            with self.assertRaises(ValueError):
                s.executar(revisao)
            modelos.return_value = ("operador@example.invalid",[_ROTA.modelo])
            s.executar(revisao)
            a.reservar("grupo","lia","missao","unit",**_RESERVA)
            modelos.return_value = (None,[_ROTA.modelo])
            with self.assertRaises(ValueError):
                a.despachar("grupo","lia","missao","unit")
        self.assertNotIn(b"example.invalid",self.l.arquivo.read_bytes())

    def test_dupla_revisao_disponibilidade_e_revogacao(self):
        self.a.executar(self.r|self.d)
        args = ("grupo","lia","lote","um")
        with self.assertRaises(ValueError):
            self.a.reservar(*args, **_RESERVA)
        with self.assertRaises(PermissionError):
            self.a.executar(self.ok|self.d)
        for campo in (dict(disponivel=False),dict(modalidade="api"),dict(identidade="b"*64),
                      dict(modalidade_validada=False),dict(conta="outra"),dict(modelo="outro")):
            with self.assertRaises(ValueError):
                self.s.executar(dict(self.ok|self.d,prova=_PROVA|campo))
        self.s.executar(self.ok|self.d)
        self.a = self.entrar("leo")
        self.assertEqual(self.a.executar(dict(self.d,acao="estado"))["rota"],asdict(_ROTA))
        with self.assertRaises(ValueError):
            self.l.reservar(_E,"lote","um",**_RESERVA)
        with self.assertRaises(ValueError):
            self.l.autorizar(_E, _ROTA, validade=self.t+900)
        for campo in (dict(disponivel=False),dict(identidade="d"*64),dict(modalidade="api")):
            self.prova = _PROVA|campo
            with self.assertRaises(ValueError):
                self.a.reservar(*args,**_RESERVA)
        self.prova = _PROVA
        self.a.reservar(*args,**_RESERVA)
        self.prova = dict(_PROVA,disponivel=False)
        with self.assertRaises(ValueError):
            self.a.despachar(*args)
        self.prova = _PROVA
        self.s.executar(dict(self.d,acao="revogar",versao=2))
        with self.assertRaises(ValueError):
            self.a.despachar(*args)
        self.assertEqual(self.l.consultar(_E,"lote","um")["estado"],"reservada")

    def test_prazos_e_papeis(self):
        self.a.executar(self.r|self.d)
        self.s.executar(self.ok|self.d)
        with self.assertRaises(ValueError):
            Contas(self.a.fila).reservar("grupo","lia","lote","um",**_RESERVA)
        self.a.reservar("grupo","lia","lote","um",**_RESERVA)
        self.f.operador("suspender","iris")
        with self.assertRaises(ValueError):
            self.a.despachar("grupo","lia","lote","um")
        self.t += 501
        self.assertEqual(self.a.executar(dict(self.d,acao="estado"))["estado"],"expirada")
        with self.assertRaises(ValueError):
            self.a.reservar("grupo","lia","lote","dois",**_RESERVA)
        with self.assertRaises(ValueError):
            Contas(self.f).executar(dict(acao="consumo",filtro=dict(projeto="beta")))
        self.assertEqual(Contas(self.f).executar(dict(acao="limitar",periodo="dia",turnos=0))[
            "disponiveis"]["turnos"],0)


class Limites(TestCase):
    def test_disputa(self):
        p = self.enterContext(TemporaryDirectory())
        for periodo in ("dia","semana","mes"):
            with self.subTest(periodo=periodo):
                def abrir():
                    return Consumo(p,periodo,relogio=lambda:1704067200)
                l = abrir()
                l.limitar(periodo,1)
                for grupo in ("a","b"):
                    l.autorizar(("alpha",grupo,"lia"),_ROTA,validade=1704068200)
                def tentar(g):
                    try:
                        return abrir().reservar(("alpha",g,"lia"), "lote", "um",
                                                **dict(_RESERVA,dispositivo=g))["estado"]=="reservada"
                    except ValueError:
                        return False
                with ThreadPoolExecutor(2) as pool:
                    self.assertEqual(sum(pool.map(tentar,["a","b"])),1)
                self.assertEqual(l.consolidar()["disponiveis"]["turnos"],0)

    def test_resumo(self):
        p = self.enterContext(TemporaryDirectory())
        t = 1704067200
        l = Consumo(p,"org",relogio=lambda:t)
        l.limitar("dia",5)
        l.limitar("semana",2,projeto="alpha")
        l.limitar("mes",1,agente="lia",tokens=100)
        l.autorizar(_E,_ROTA,validade=t+90)
        l.reservar(_E,"lote","um",**_RESERVA)
        l.despachar(_E,"lote","um")
        l.finalizar(_E,"lote","um","confirmada")
        campos = {}
        for k,v in zip(("projeto","grupo","agente","missao","dispositivo","conta","provedor"),
                       (*_E,"lote","pc",_ROTA.conta,"codex")):
            campos[k] = v
            r = l.consolidar(**campos)
            for uso in r["periodos"].values():
                self.assertEqual(uso["sem_medicao"],1)
                self.assertIsNone(uso["micros_comprometidos"])
                self.assertIsNone(uso["tokens_medidos"])
        self.assertEqual(r["disponiveis"],dict(turnos=0,tokens=60,micros=None))
        self.assertEqual(l.consolidar(projeto="beta")["disponiveis"]["turnos"],4)
        t += 86400
        self.assertEqual(l.consolidar()["periodos"]["dia"]["turnos"],0)
        self.assertEqual(l.consolidar()["periodos"]["semana"]["turnos"],1)
        t += 6*86400
        self.assertEqual(l.consolidar()["periodos"]["semana"]["turnos"],0)
        self.assertEqual(l.consolidar()["periodos"]["mes"]["turnos"],1)
        with self.assertRaises(ValueError):
            _modelo(Path(p))
