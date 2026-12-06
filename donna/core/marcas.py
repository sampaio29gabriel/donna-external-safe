"""Identificadores de fatos já apresentados em um toque."""

import json
from sqlite3 import connect
from collections.abc import Iterator
from contextlib import closing, contextmanager

from donna.core.caminhos import resolver_home
from donna.core.queue import conectar


def _marcados(escopo: str) -> set[str]:
    banco = resolver_home(criar=False) / "fila.sqlite"
    if not banco.is_file():
        return set()
    with closing(connect(banco.as_uri() + "?mode=ro", uri=True)) as conn:
        tabela = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'fatos_apresentados'"
        ).fetchone()
        if tabela is None:
            return set()
        return {
            fato for (fato,) in conn.execute(
                "SELECT fato FROM fatos_apresentados WHERE escopo = ?", (escopo,)
            )
        }


@contextmanager
def novos_fatos(
    escopo: str, fatos: dict[str, str], *, registrar: bool = True
) -> Iterator[tuple[str, ...]]:
    if not fatos:
        yield ()
        return
    if not registrar:
        marcados = _marcados(escopo)
        yield tuple(texto for chave, texto in fatos.items() if chave not in marcados)
        return
    with closing(conectar(resolver_home())) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fatos_apresentados (
                escopo TEXT NOT NULL,
                fato TEXT NOT NULL,
                PRIMARY KEY (escopo, fato)
            )
        """)
        novos = []
        for chave, texto in fatos.items():
            resultado = conn.execute(
                "INSERT OR IGNORE INTO fatos_apresentados VALUES (?, ?)", (escopo, chave)
            )
            if resultado.rowcount:
                novos.append(texto)
        yield tuple(novos)


@contextmanager
def atualizar_panorama(escopo: str, fatos: dict[str, str]) -> Iterator[tuple[str, ...]]:
    with closing(conectar(resolver_home())) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS panoramas (
                escopo TEXT PRIMARY KEY,
                fatos TEXT NOT NULL
            )
        """)
        conn.execute("BEGIN IMMEDIATE")
        anterior = conn.execute(
            "SELECT fatos FROM panoramas WHERE escopo = ?", (escopo,)
        ).fetchone()
        conn.execute(
            "INSERT INTO panoramas VALUES (?, ?) "
            "ON CONFLICT(escopo) DO UPDATE SET fatos = excluded.fatos",
            (escopo, json.dumps(fatos, ensure_ascii=False)),
        )
        if anterior is None:
            yield ()
            return
        anteriores = json.loads(anterior["fatos"])
        yield tuple(texto for chave, texto in fatos.items() if anteriores.get(chave) != texto)
