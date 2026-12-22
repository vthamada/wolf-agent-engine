"""Provas de controle de custo sem contas ou chamadas externas."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.providers.consumo import Consumo, Rota


_P = ("projeto", "grupo", "lia")
_B = ("projeto", "outro", "lia")
_API = Rota("provedor", "modelo", "conta", "api", 4, 96, "internos", 30)
_PLANO = replace(_API, modalidade="assinatura", micros=None)
_LOCAL = Rota("wolf", "soma", "local", "local", 1, 100, "internos", 0)
_EXTRATO = dict(conta="conta", provedor="provedor", referencia="item-1", micros=12, tokens=9)


class ConsumoTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 1704067200  # segunda-feira, dia primeiro, 00h UTC
        self.c = self.cliente()
        self.fim = self.agora + 90 * 86400

    def cliente(self, org="empresa"):
        return Consumo(self.pasta, org, relogio=lambda: self.agora)

    def reservar(self, chave="um", escopo=_P, *, cliente=None, **campos):
        opcoes = dict(dispositivo="windows", fonte="v1", digest=sha256(b"op-v1").hexdigest(),
                      dados="internos", complexidade=3, qualidade=92, teto=20)
        return (cliente or self.c).reservar(escopo, "missao", chave, **{**opcoes, **campos})

    def test_excedente_medido_em_dispositivos_com_livro_comum(self):
        self.c.limitar("mes", 4, tokens=20, micros=40)
        self.c.autorizar(_P, _API, validade=self.fim)
        self.reservar()
        self.c.despachar(_P, "missao", "um")
        self.c.finalizar(_P, "missao", "um", "confirmada", tokens=29)
        self.c.conciliar(_P, "missao", "um", **dict(_EXTRATO, tokens=29, micros=46))
        outro = self.cliente()
        for uso in outro.consolidar(grupo="grupo")["periodos"].values():
            self.assertEqual((uso["acima_reserva"], uso["tokens_excedentes"]), (1, 9))
            self.assertEqual((uso["acima_estimativa"], uso["micros_excedentes"]), (1, 16))
        self.assertEqual(outro.resumo("mes", dispositivo="outro")["tokens_excedentes"], 0)
        with self.assertRaises(ValueError):
            self.reservar("dois", cliente=outro, dispositivo="outro")

    def test_negacao_orcamento_e_modalidade(self):
        with self.assertRaises(ValueError):
            self.reservar()
        self.c.autorizar(_P, _API, validade=self.fim)
        self.c.limitar("mes", 2)
        with self.assertRaises(ValueError):
            self.reservar()
        self.c.limitar("mes", 2, micros=31)
        with self.assertRaises(ValueError):
            self.c.autorizar(_P, _PLANO, alternativas=(_API,), validade=self.fim)
        self.c.autorizar(_P, replace(_PLANO, disponivel=False), validade=self.fim)
        with self.assertRaises(ValueError):
            self.reservar()
        self.assertEqual(self.c.resumo("mes")["turnos"], 0)

    def test_journal_desaparece_entre_operacoes_sem_aceitar_links(self):
        self.c.limitar("dia", 20)
        journal = self.c.arquivo.with_name(self.c.arquivo.name + "-journal")
        journal.touch()
        original = Path.stat
        leituras = []

        def observar(p, *, follow_symlinks=True):
            info = original(p, follow_symlinks=follow_symlinks)
            if p == journal:
                leituras.append(follow_symlinks)
                journal.unlink()
            return info

        with patch.object(Path, "stat", observar):
            self.assertEqual(self.c.resumo("dia")["turnos"], 0)
        self.assertEqual(leituras, [False])
        outro = self.pasta / "outro"
        outro.touch()
        journal.hardlink_to(outro)
        with self.assertRaises(ValueError):
            self.c.resumo("dia")
        journal.unlink()
        journal.mkdir()
        with self.assertRaises(ValueError):
            self.c.resumo("dia")

    def test_carga_e_desconexao_apos_envio(self):
        self.c.limitar("dia", 20)
        self.c.autorizar(_P, _PLANO, validade=self.fim)

        def disputar(n):
            chave = "item-" + str(n)
            c = self.cliente()
            try:
                self.reservar(chave, cliente=c, dispositivo="pc-" + str(n % 8))
            except ValueError:
                return None
            c.despachar(_P, "missao", chave)
            return chave

        with ThreadPoolExecutor(max_workers=8) as pool:
            aceitas = list(filter(None, pool.map(disputar, range(100))))
        self.assertEqual(len(aceitas), 20)
        for chave in aceitas[1:]:
            self.c.finalizar(_P, "missao", chave, "confirmada", tokens=1)
        # Perda de retorno após o envio. Reiniciar não concede um segundo despacho.
        perdida = aceitas[0]
        self.c.finalizar(_P, "missao", perdida, "incerta")
        outra = self.cliente()
        self.assertEqual(outra.consultar(_P, "missao", perdida)["estado"], "incerta")
        with self.assertRaises(ValueError):
            outra.despachar(_P, "missao", perdida)
        self.assertEqual(outra.resumo("dia")["turnos_disponiveis"], 0)
        outra.conciliar(_P, "missao", perdida, **_EXTRATO)
        self.assertEqual(outra.consultar(_P, "missao", perdida)["estado"], "conciliada")
        self.assertEqual(outra.resumo("dia")["turnos"], 20)

    def test_disputa_por_ultimo_turno(self):
        self.c.limitar("dia", 1)
        for s in (_P, _B):
            self.c.autorizar(s, _PLANO, validade=self.fim)
        def disputar(escopo):
            try:
                self.reservar(escopo=escopo, cliente=self.cliente(), dispositivo=escopo[1])
            except ValueError:
                return False
            return True
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(disputar, [_P, _B])), 1)
        uso = self.c.resumo("dia")
        self.assertEqual((uso["reservas"], uso["turnos_disponiveis"]), (1, 0))
        for campo in ("tokens_medidos", "micros_comprovados", "micros_estimados", "micros_comprometidos"):
            self.assertIsNone(uso[campo])
        self.assertEqual(self.cliente("outra").resumo("dia")["turnos"], 0)

    def test_roteamento_por_custo_qualidade_complexidade_dados_e_franquia(self):
        self.c.limitar("mes", 4, micros=55, tokens=70)
        self.c.limitar("semana", 1, conta="secundaria")
        opcoes = (replace(_API, micros=1, capacidade=2), replace(_API, micros=2, qualidade=90),
                  replace(_API, micros=3, dados="publicos"), replace(_API, micros=4, disponivel=False),
                  replace(_API, micros=20, conta="secundaria", provedor="outro"))
        self.c.autorizar(_P, _API, alternativas=opcoes, validade=self.fim)
        self.assertEqual(self.reservar()["provedor"], "outro")
        self.assertEqual(self.reservar("dois")["provedor"], "provedor")
        with self.assertRaises(ValueError):
            self.reservar("tres")
        self.assertEqual(self.c.resumo("mes")["micros_disponiveis"], 5)
        self.assertEqual(self.c.resumo("semana", conta="secundaria")["turnos_disponiveis"], 0)

    def test_limite_de_tokens_e_medicao(self):
        self.c.limitar("mes", 10, micros=200)
        self.c.limitar("semana", 4, tokens=32, projeto="projeto", agente="lia")
        self.c.autorizar(_P, _API, validade=self.fim)
        self.c.autorizar(_B, _API, validade=self.fim)
        self.reservar()
        with self.assertRaises(ValueError):
            self.reservar(escopo=_B)
        self.c.despachar(_P, "missao", "um")
        self.c.finalizar(_P, "missao", "um", "confirmada", tokens=9)
        self.reservar(escopo=_B)
        uso = self.c.resumo("semana", projeto="projeto", agente="lia")
        self.assertEqual((uso["tokens_medidos"], uso["tokens_disponiveis"]), (9,3))
        self.assertEqual(self.c.resumo("mes", grupo="outro", missao="missao")["turnos"], 1)
        self.c.conciliar(_P, "missao", "um", **_EXTRATO)
        self.c.conciliar(_P, "missao", "um", **_EXTRATO)
        self.c.despachar(_B, "missao", "um")
        self.c.finalizar(_B, "missao", "um", "incerta")
        with self.assertRaises(ValueError):
            self.c.conciliar(_B, "missao", "um", **_EXTRATO)
        self.assertEqual(self.c.resumo("mes")["micros_comprometidos"], 42)

    def test_retomada_incerta_entre_periodos(self):
        self.c.limitar("mes", 1, micros=35)
        self.c.autorizar(_P, _API, validade=self.fim)
        self.reservar()
        self.c.despachar(_P, "missao", "um")
        self.agora += 31 * 86400
        self.c = self.cliente()
        uso = self.c.resumo("mes")
        self.assertEqual((uso["incertas"], uso["sem_medicao"], uso["sem_extrato"]), (1, 1, 1))
        self.assertEqual(self.reservar()["estado"], "incerta")
        with self.assertRaises(ValueError):
            self.c.despachar(_P, "missao", "um")
        with self.assertRaises(ValueError):
            self.reservar("outra")
        with self.assertRaises(ValueError):
            self.c.conciliar(_P, "missao", "um", **dict(_EXTRATO, conta="outra"))
        self.c.conciliar(_P, "missao", "um", **_EXTRATO)
        self.assertEqual(self.c.consultar(_P, "missao", "um")["pago"], 12)
        self.assertEqual(self.c.resumo("mes")["turnos_disponiveis"], 1)
        self.reservar("outra")

    def test_revogacao_reducao_e_repeticao(self):
        self.c.limitar("mes", 2)
        self.c.autorizar(_P, _PLANO, validade=self.fim)
        self.assertEqual(self.reservar(), self.reservar())
        with self.assertRaises(ValueError):
            self.reservar(fonte="v2")
        self.c.limitar("mes", 0)
        with self.assertRaises(ValueError):
            self.c.despachar(_P, "missao", "um")
        self.c.limitar("mes", 2)
        self.c.revogar(_P)
        self.c.autorizar(_P, _PLANO, validade=self.fim)
        with self.assertRaises(ValueError):
            self.c.despachar(_P, "missao", "um")
        self.agora += 300
        self.assertEqual(self.c.consultar(_P, "missao", "um")["estado"], "cancelada")
        self.assertEqual(self.c.resumo("mes")["turnos"], 0)

    def test_cache_por_fonte_politica_escopo_e_prazo(self):
        self.c.limitar("dia", 10)
        outro = ("beta", "grupo", "lia")
        for s in (_P, outro):
            self.c.autorizar(s, _LOCAL, validade=self.fim, ttl=60)
        def somar(chave, fonte="v1", escopo=_P, valores=None):
            return self.c.somar(escopo, "missao", chave, dispositivo="pc", fonte=fonte,
                                valores=valores or [4,-4])
        self.assertEqual(somar("a"), 0)
        self.assertEqual(somar("b"), 0)
        self.assertEqual(self.c.consultar(_P, "missao", "b")["estado"], "reutilizada")
        self.assertEqual(somar("c", valores=[4,1]), 5)
        somar("d", fonte="v2")
        somar("e", escopo=outro)
        self.assertEqual(self.c.resumo("dia")["turnos"], 4)
        self.c.autorizar(_P, _LOCAL, validade=self.fim, ttl=60)
        with self.assertRaises(ValueError):
            self.c.ler(_P, "missao", "b")
        somar("f")
        self.agora += 60
        with self.assertRaises(ValueError):
            self.c.ler(_P, "missao", "f")
        somar("g")
        self.assertEqual(self.c.resumo("dia")["turnos"], 6)

    def test_outro_dispositivo_nao_duplica_despacho(self):
        self.c.limitar("dia", 1)
        self.c.autorizar(_P, _PLANO, validade=self.fim)
        self.reservar()
        self.c.despachar(_P, "missao", "um")
        with self.assertRaises(ValueError):
            self.cliente().despachar(_P, "missao", "um")
        self.c.finalizar(_P, "missao", "um", "confirmada")
        self.assertEqual(self.c.resumo("dia")["sem_medicao"], 1)
        with self.assertRaises(ValueError):
            self.c.consultar(_B, "missao", "um")
