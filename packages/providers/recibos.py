"""Reserva e recuperação do despacho protegido no livro de consumo."""
from packages.providers.consumo import _exigir, _hash, _numero
from packages.providers.contas import Contas, _Livro, _identidade
from packages.providers.transporte import admite_assinatura
from packages.security import protecao_local


def alvo_auditoria(operacao):
    return _hash("turno", *operacao)


def _contexto(identidade, pista):
    return _hash("resposta-despacho-v1", identidade, pista).encode()


class LivroDespacho(_Livro):
    def __init__(self, fila, indice, versao):
        super().__init__(fila, indice, Contas.assinaturas(fila).verificar)
        self.versao = _numero(versao, 1)

    def _titular(self, v, p):
        rota = super()._titular(v, p)
        _exigir(p["revisao"] == self.versao and admite_assinatura(rota))
        return rota

    def identificar(self, operacao):
        return self._id(*operacao)

    def preparar(self, pedido, prompt):
        campos = {k: pedido[k] for k in ("dispositivo", "dados", "complexidade", "qualidade", "teto")}
        campos.update(fonte="despacho-v1", modalidade="assinatura",
                      digest=_hash(prompt, self.versao, campos["dispositivo"]))
        pista = self._pista(**campos)
        return campos, pista

    def verificar_protecao(self, identidade, pista):
        protecao_local.selar(b"teste", _contexto(identidade, pista))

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

    def conferir_envio(self, escopo, identidade, pista, recibo, email):
        with self._db() as (db, agora):
            chave = self._escopo(escopo)
            v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
            p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?", (chave, agora)).fetchone()
            _exigir(v and p)
            rota = self._titular(v, p)
            _exigir(_identidade(self.fila.escopo, rota, email) == v["identidade"])
            _exigir(all(recibo[k] == rota[k] for k in ("provedor", "conta", "modelo", "modalidade")))
            _exigir(db.execute("""SELECT 1 FROM recibos WHERE id=? AND pista=? AND politica=?
                               AND estado='enviada'""", (identidade, pista, self.versao)).fetchone())

    def marcar_incerta(self, identidade, pista):
        with self._db() as (db, _):
            db.execute("""UPDATE recibos SET estado='incerta'
                          WHERE id=? AND politica=? AND pista=? AND estado='enviada'""",
                       (identidade, self.versao, pista))
