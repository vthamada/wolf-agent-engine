"""Restrições compartilhadas pela fila e pelos processos do projeto piloto."""

from packages.security import acesso
from packages.orchestration.fila import Fila


class ErroMesa(ValueError):
    """Somente mensagens fixas destinadas à interface."""


_ESCOPO = ("local", "piloto")
_FONTES = ("nenhuma", "transitoria", "permanente")
_ACESSO = "Use apenas o projeto piloto sem proteção, com os exemplos sintéticos."


class _FilaPiloto(Fila):
    def _conferir(self, db):
        # Executado sob a trava do próprio índice em cada acesso, inclusive no meio de processar().
        super()._conferir(db)
        if acesso.protegido(db) or db.execute("""
            SELECT 1 FROM fila WHERE json_type(entrada,'$.linhas') IS NOT 'null'
               OR coalesce(json_extract(entrada,'$.fonte'),'') NOT IN (?,?,?) LIMIT 1
        """, _FONTES).fetchone():
            raise ErroMesa(_ACESSO)
