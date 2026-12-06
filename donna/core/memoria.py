"""Memória local de fatos históricos com fonte e data."""

from contextlib import closing
from dataclasses import dataclass
from datetime import date

from donna.core.caminhos import resolver_home
from donna.core.queue import conectar


@dataclass(frozen=True)
class FatoHistorico:
    id: str
    texto: str
    fonte: str
    data: date


def registrar_e_ler(fatos: tuple[FatoHistorico, ...]) -> tuple[FatoHistorico, ...]:
    with closing(conectar(resolver_home())) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memoria (
                id TEXT NOT NULL,
                texto TEXT NOT NULL,
                fonte TEXT NOT NULL,
                data TEXT NOT NULL,
                PRIMARY KEY (fonte, id)
            )
        """)
        conn.executemany(
            "INSERT INTO memoria VALUES (?, ?, ?, ?) ON CONFLICT(fonte, id) "
            "DO UPDATE SET texto = excluded.texto, data = excluded.data",
            ((fato.id, fato.texto, fato.fonte, fato.data.isoformat()) for fato in fatos),
        )
        return tuple(
            FatoHistorico(linha["id"], linha["texto"], linha["fonte"], date.fromisoformat(linha["data"]))
            for linha in conn.execute("SELECT * FROM memoria ORDER BY data DESC, fonte, id")
        )
