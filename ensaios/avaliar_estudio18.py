"""Caracterização da revisão 38355fa. Reprodução local com organizações descartáveis."""
from pathlib import Path
from secrets import token_urlsafe
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.test_despacho import DespachoTeste
from tests.test_empresa_ui import EmpresaUI
from tests.test_implantacao import Implantacao
from packages.security import custodia
from packages.enterprise import implantacao
from packages.orchestration.fila import Fila


def copia(caso):
    token = caso.iniciar()

    def exportar(projeto, nome):
        fila = Fila(caso.raiz, "alfa", projeto, existente=True)
        fila.entrar("ana", caso.letra)
        custodia.exportar(fila, caso.pasta / nome, token_urlsafe(23))

    exportar("administracao", "antes.wolf15")
    assert (caso.pasta / "antes.wolf15").is_file()
    caso.chamar(dict(acao="projeto", projeto="loja", usuario="ana", senha=caso.letra), token)
    for projeto in ("administracao", "loja"):
        nome = projeto + ".wolf15"
        with caso.assertRaises(ValueError):
            exportar(projeto, nome)
        assert not (caso.pasta / nome).exists()
    print("20.4 | Cópia aceita com um projeto e recusada para ambos com dois projetos.")


def ampliacao(caso):
    caso.aceitar()
    etapa = implantacao.executar(caso.sup, dict(acao="estado"))
    assert etapa["percentual"] == 50 and not etapa["liberado"] and etapa["alcance"] == 0
    caso.d.avaliar["percentual"] = 100
    caso.d.revisao["data"] = "2026-12-15T12:00:00Z"
    caso.aceitar()
    caso.pedido["operadores"].append("segundo")
    fim = implantacao.executar(caso.sup, caso.pedido)
    assert fim["percentual"] == 100 and fim["liberado"] and fim["alcance"] == 2
    caso.cliente.assert_not_called()
    print("22.4 | Dois operadores liberados a 100% sem liberar a etapa de 50%.")


def orcamento(caso):
    caso.livro.limitar("mes", 20, tokens=10)
    recibo = caso.despacho.executar(caso.pedido | dict(teto=10))
    assert recibo["estado"] == "confirmada" and recibo["tokens"] == 20
    assert caso.livro.resumo("mes")["tokens_disponiveis"] == 0
    with caso.assertRaises(ValueError):
        caso.despacho.executar(caso.pedido | dict(chave="nova", teto=1))
    caso.codex.assert_called_once()
    print("18.2 | Reserva de 10 tokens, medição de 20 e próxima tentativa recusada.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com as verificações Python habilitadas.")
    for classe, observar in ((EmpresaUI, copia), (Implantacao, ampliacao), (DespachoTeste, orcamento)):
        caso = classe()
        try:
            caso.setUp()
            observar(caso)
        finally:
            if not caso.doCleanups():
                raise RuntimeError("Falha ao encerrar o ambiente descartável.")
