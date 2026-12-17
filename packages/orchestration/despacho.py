"""Despacho unitário com titular autenticado, reserva e recuperação por chave."""
import argparse
import getpass
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Event

from packages.security import acesso, protecao_local
from packages.providers import assinaturas, claude
from packages.providers.consumo import _exigir, _hash, _numero
from packages.providers.contas import Contas, _Livro, _arquivo, _identidade, _unicos
from packages.orchestration.fila import Fila


_BASE = {"acao", "grupo", "agente", "missao", "chave", "versao"}
_ENVIO = {"dispositivo", "dados", "complexidade", "qualidade", "teto", "texto", "autorizar", "sem_excedente"}


def _contexto(identidade, pista):
    return _hash("resposta-despacho-v1", identidade, pista).encode()


class _Turno(_Livro):
    def __init__(self, fila, indice, versao):
        super().__init__(fila, indice, Contas.assinaturas(fila).verificar)
        self.versao = _numero(versao, 1)

    def _titular(self, v, p):
        rota = super()._titular(v, p)
        _exigir(p["revisao"] == self.versao and rota["modalidade"] == "assinatura"
                and rota["provedor"] in ("codex", "claude-code"))
        return rota

    def recuperar(self, escopo, identidade, pista):
        """Leitura local sem contatar o cliente. Nunca autoriza um envio."""
        with self._db() as (db, agora):
            chave = self._escopo(escopo)
            p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?", (chave, agora)).fetchone()
            _exigir(p and db.execute("PRAGMA user_version").fetchone()[0] == 2)
            v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
            _exigir(v)
            rota = self._titular(v, p)
            r = db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone()
            if not r:
                _exigir(pista is not None)
                return None
            _exigir(r["politica"] == self.versao and (pista is None or r["pista"] == pista))
            _exigir(all(r[k] == rota[k] for k in ("conta", "modelo", "provedor", "modalidade")))
            publico = self._publico(r)
            if r["resultado"] is not None and r["estado"] in ("confirmada", "conciliada"):
                contexto = _contexto(identidade, r["pista"])
                publico["texto"] = protecao_local.abrir(r["resultado"], contexto).decode()
            return publico

    def confirmar(self, identidade, pista, texto, tokens):
        # Persistir a medição mesmo se o acesso do operador expirar durante o turno.
        _exigir(type(texto) is str and texto.strip() and len(texto) <= 12000)
        blob = protecao_local.selar(texto.encode(), _contexto(identidade, pista))
        with self._db() as (db, agora):
            alterado = db.execute("""UPDATE recibos SET estado='confirmada', tokens=?, resultado=?, validade=?
                WHERE id=? AND pista=? AND politica=? AND estado='enviada'""",
                (_numero(tokens), blob, agora + 86400, identidade, pista, self.versao))
            _exigir(alterado.rowcount == 1)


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
        alvo = _hash("turno", *operacao)
        with self.fila._conexao("operar", "despacho_" + pedido["acao"], alvo) as indice:
            _exigir(acesso.protegido(indice) and self.fila._sessao is not None)
            livro = _Turno(self.fila, indice, consulta["versao"])
            identidade = livro._id(*operacao)
            if not enviar:
                return livro.recuperar(escopo, identidade, None)
            _exigir(pedido["autorizar"] is True and pedido["sem_excedente"] is True
                    and pedido["dados"] == "publicos")
            texto = pedido["texto"]
            _exigir(type(texto) is str and texto.strip() and len(texto.encode()) <= 12000)
            prompt = "Responda em texto e marque proximo como 0.\n" + texto
            campos = {k: pedido[k] for k in ("dispositivo", "dados", "complexidade", "qualidade", "teto")}
            campos.update(fonte="despacho-v1", modalidade="assinatura",
                          digest=_hash(prompt, livro.versao, campos["dispositivo"]))
            pista = livro._pista(**campos)
            anterior = livro.recuperar(escopo, identidade, pista)
            if anterior and anterior["estado"] != "reservada":
                return anterior
            protecao_local.selar(b"teste", _contexto(identidade, pista))
            from packages.enterprise import implantacao
            etapa = implantacao.exigir(self.fila, indice)
            livro.reservar(*operacao, **campos)
            recibo = livro.despachar(*operacao)

        def conferir(email):
            # Última barreira do cliente, após a sonda e antes de transmitir o texto.
            # Usa outra sessão de banco para detectar revogação posterior à reserva.
            with self.fila._conexao("operar", "despacho_validar", alvo) as indice:
                _exigir(implantacao.exigir(self.fila, indice) == etapa)
                atual = _Turno(self.fila, indice, consulta["versao"])
                with atual._db() as (db, agora):
                    chave = atual._escopo(escopo)
                    v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
                    p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?", (chave, agora)).fetchone()
                    _exigir(v and p)
                    rota = atual._titular(v, p)
                    _exigir(_identidade(self.fila.escopo, rota, email) == v["identidade"])
                    _exigir(all(recibo[k] == rota[k] for k in ("provedor", "conta", "modelo", "modalidade")))
                    _exigir(db.execute("""SELECT 1 FROM recibos WHERE id=? AND pista=? AND politica=?
                                       AND estado='enviada'""", (identidade, pista, atual.versao)).fetchone())

                implantacao.observar(self.fila, indice, etapa, identidade)

        # O commit de enviada antecede a única chamada. Uma queda aqui compromete o
        # turno até conciliação, inclusive quando o cliente nunca recebeu o pedido.
        try:
            cliente = {"codex": assinaturas.responder_chatgpt, "claude-code": claude.responder}[recibo["provedor"]]
            resposta, _, entrada, saida = cliente(prompt, recibo["modelo"], Event(), conferir=conferir)
            livro.confirmar(identidade, pista, resposta, _numero(entrada) + _numero(saida))
        except (ValueError, TypeError, RuntimeError, OSError, subprocess.SubprocessError):
            with livro._db() as (db, _):
                db.execute("""UPDATE recibos SET estado='incerta'
                              WHERE id=? AND politica=? AND pista=? AND estado='enviada'""",
                           (identidade, livro.versao, pista))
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
        _arquivo(args.pedido.absolute(), 8192)
        pedido = json.loads(args.pedido.read_bytes(), object_pairs_hook=_unicos)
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
