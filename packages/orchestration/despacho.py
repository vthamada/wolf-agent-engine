"""Despacho unitário com titular autenticado, reserva e recuperação por chave."""
import argparse
import getpass
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from packages.providers.contas import Contas, ler_pedido
from packages.providers.recibos import LivroDespacho, alvo_auditoria
from packages.providers.transporte import enviar_assinatura
from packages.orchestration.fila import Fila


_BASE = {"acao", "grupo", "agente", "missao", "chave", "versao"}
_ENVIO = {"dispositivo", "dados", "complexidade", "qualidade", "teto", "texto", "autorizar", "sem_excedente"}


def _exigir(ok):
    if not ok:
        raise ValueError("Pedido ou etapa de despacho inválida.")


class Despacho:
    def __init__(self, fila):
        self.fila = fila

    def executar(self, pedido):
        _exigir(type(pedido) is dict and pedido.get("acao") in ("enviar", "consultar"))
        enviar = pedido["acao"] == "enviar"
        _exigir(pedido.keys() == (_BASE | _ENVIO if enviar else _BASE))
        consulta = {campo: pedido[campo] for campo in _BASE}
        consulta["acao"] = "consultar"
        escopo = self.fila.escopo[1], consulta["grupo"], consulta["agente"]
        operacao = escopo, consulta["missao"], consulta["chave"]
        alvo = alvo_auditoria(operacao)
        with self.fila.operacao_protegida("operar", "despacho_" + pedido["acao"], alvo) as (indice, _):
            livro = LivroDespacho(self.fila, indice, consulta["versao"])
            identidade = livro.identificar(operacao)
            if not enviar:
                return livro.recuperar(escopo, identidade, None)
            _exigir(pedido["autorizar"] is True and pedido["sem_excedente"] is True
                    and pedido["dados"] == "publicos")
            texto = pedido["texto"]
            _exigir(type(texto) is str and texto.strip() and len(texto.encode()) <= 12000)
            prompt = "Responda em texto e marque proximo como 0.\n" + texto
            campos, pista = livro.preparar(pedido, prompt)
            anterior = livro.recuperar(escopo, identidade, pista)
            if anterior and anterior["estado"] != "reservada":
                return anterior
            livro.verificar_protecao(identidade, pista)
            from packages.enterprise import implantacao
            etapa = implantacao.exigir(self.fila, indice)
            livro.reservar(*operacao, **campos)
            recibo = livro.despachar(*operacao)

        def conferir(email):
            # Última barreira do cliente, após a sonda e antes de transmitir o texto.
            # Usa outra sessão de banco para detectar revogação posterior à reserva.
            with self.fila.operacao_protegida("operar", "despacho_validar", alvo) as (indice, _):
                _exigir(implantacao.exigir(self.fila, indice) == etapa)
                atual = LivroDespacho(self.fila, indice, consulta["versao"])
                atual.conferir_envio(escopo, identidade, pista, recibo, email)
                implantacao.observar(self.fila, indice, etapa, identidade)

        # O commit de enviada antecede a única chamada. Uma queda aqui compromete o
        # turno até conciliação, inclusive quando o cliente nunca recebeu o pedido.
        try:
            resposta, tokens = enviar_assinatura(recibo, prompt, conferir=conferir)
            livro.confirmar(identidade, pista, resposta, tokens)
        except (ValueError, TypeError, RuntimeError, OSError, subprocess.SubprocessError):
            livro.marcar_incerta(identidade, pista)
        return self.executar(consulta)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    for campo in ("organizacao", "projeto", "usuario"):
        parser.add_argument(campo)
    parser.add_argument("pedido", type=Path)
    parser.add_argument("--mostrar", action="store_true")
    args = parser.parse_args(argv)
    try:
        _exigir(sys.stdin.isatty() and (not args.mostrar or sys.stdout.isatty()))
        pedido = ler_pedido(args.pedido)
        _exigir(type(pedido) is dict and not {"texto", "autorizar", "sem_excedente"}.intersection(pedido))
        f = Fila(args.raiz, args.organizacao, args.projeto, existente=True)
        f.entrar(args.usuario, getpass.getpass("Senha da sessão: "))
        try:
            if pedido.get("acao") == "enviar":
                estado = Contas.assinaturas(f).executar(dict(acao="estado", grupo=pedido["grupo"], agente=pedido["agente"]))
                _exigir(estado["estado"] == "ativa" and estado["versao"] == pedido["versao"])
                print(json.dumps(estado["rota"]))
                pedido["texto"] = getpass.getpass("Texto público: ")
                _exigir(input("Confirme assinatura sem excedente e envio deste texto público (ENVIAR): ") == "ENVIAR")
                pedido.update(autorizar=True, sem_excedente=True)
            resultado = Despacho(f).executar(pedido)
        finally:
            f.sair()
        if not args.mostrar:
            resultado.pop("texto", None)
        print(json.dumps(resultado, indent=2))
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, RecursionError, sqlite3.Error,
            subprocess.SubprocessError, EOFError):
        parser.error("Operação indisponível. Consulte o recibo antes de qualquer nova tentativa.")


if __name__ == "__main__":
    main()
