"""Ledger de idempotência.

Só chama o efeito quando a decisão é ALLOW. HUMAN_GATE, PREPARE_ONLY,
DENY, já satisfeito, incerto e conflito não executam. Se o efeito falha,
o estado fica incerto e não há segunda tentativa.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from sqlite3 import Connection


@dataclass(frozen=True)
class ResultadoExecucao:
    executou: bool
    motivo: str
    valor: object = None


class LedgerIdempotencia:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS idempotencia (
                chave TEXT PRIMARY KEY,
                estado TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            )
            """
        )

        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS diario_tentativas (
                registro INTEGER PRIMARY KEY,
                verbo TEXT NOT NULL,
                referencia TEXT NOT NULL,
                decisao TEXT NOT NULL,
                resultado TEXT NOT NULL,
                quando TEXT NOT NULL
            )
            """
        )

    def resumir_tentativas(self, inicio: datetime, fim: datetime) -> tuple[tuple[str, int], ...]:
        return tuple(
            (linha[0], linha[1]) for linha in self._conn.execute(
                "SELECT resultado, count(*) FROM diario_tentativas "
                "WHERE julianday(quando) >= julianday(?) AND julianday(quando) < julianday(?) "
                "GROUP BY resultado ORDER BY resultado",
                (inicio.isoformat(), fim.isoformat()),
            )
        )

    def estado(self, chave: str) -> str | None:
        row = self._conn.execute(
            "SELECT estado FROM idempotencia WHERE chave = ?",
            (chave,),
        ).fetchone()
        if row is None:
            return None
        if hasattr(row, "keys"):
            return row["estado"]
        return row[0]

    def registrar(self, chave: str, estado: str) -> None:
        self._gravar(chave, estado)
        self._conn.commit()

    def _gravar(self, chave: str, estado: str) -> None:
        quando = datetime.now(timezone.utc).astimezone().isoformat()
        self._conn.execute(
            """
            INSERT INTO idempotencia (chave, estado, atualizado_em)
            VALUES (?, ?, ?)
            ON CONFLICT(chave) DO UPDATE SET
                estado = excluded.estado,
                atualizado_em = excluded.atualizado_em
            """,
            (chave, estado, quando),
        )

    def _anotar(self, verbo: str | None, chave: str, decisao: str, resultado: str) -> None:
        if verbo is not None:
            quando = datetime.now(timezone.utc).astimezone().isoformat()
            self._conn.execute(
                "INSERT INTO diario_tentativas (verbo, referencia, decisao, resultado, quando) "
                "VALUES (?, ?, ?, ?, ?)",
                (verbo, chave, decisao, resultado, quando),
            )

    def executar(
        self,
        decisao: str,
        chave: str,
        efeito: Callable[[], object],
        *,
        verbo: str | None = None,
        chave_legada: str | None = None,
    ) -> ResultadoExecucao:
        if decisao != "ALLOW":
            with self._conn:
                self._anotar(verbo, chave, decisao, "recusado")
            return ResultadoExecucao(False, decisao)
        with self._conn:
            if chave_legada is not None:
                self._conn.execute("BEGIN IMMEDIATE")
                if self.estado(chave_legada) is not None:
                    return ResultadoExecucao(False, "conflito_legado")
            reserva = self._conn.execute(
                "INSERT OR IGNORE INTO idempotencia VALUES (?, ?, ?)",
                (chave, "incerto", datetime.now(timezone.utc).astimezone().isoformat()),
            )
            if not reserva.rowcount:
                motivo = {"satisfeito": "ja_satisfeito", "incerto": "incerto"}.get(
                    self.estado(chave), "conflito"
                )
                return ResultadoExecucao(False, motivo)
        try:
            valor = efeito()
        except Exception:
            with self._conn:
                self._anotar(verbo, chave, decisao, "incerto")
            raise
        with self._conn:
            self._gravar(chave, "satisfeito")
            self._anotar(verbo, chave, decisao, "satisfeito")
        return ResultadoExecucao(True, "ALLOW", valor)
