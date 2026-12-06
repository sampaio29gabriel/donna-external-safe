"""Fila SQLite local: tarefas, rascunhos e decisões.

O token de posse nasce ao assumir, fica só na fila e não entra em
resposta, histórico, log ou estado.
"""

from __future__ import annotations

import hmac
import json
import logging
import re
import secrets
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from donna import __version__
from donna.core.caminhos import resolver_home
from donna.core.efeitos import aplicar_efeito
from donna.core.evidence import montar_recibo
from donna.core.ledger import LedgerIdempotencia, ResultadoExecucao
from donna.core.policy import Acao
from donna.core.state import Decisao, gravar_estado

logger = logging.getLogger("donna")

DESTINATARIO_DONO = "proprio-dono"

STATUS = ("aberta", "assumida", "entregue", "devolvida")
DONOS = ("chefe", "agenda", "financas")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tarefas (
    id TEXT PRIMARY KEY,
    titulo TEXT NOT NULL,
    dono TEXT NOT NULL,
    status TEXT NOT NULL,
    token_de_posse TEXT,
    fonte TEXT NOT NULL,
    historico TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rascunhos (
    id TEXT PRIMARY KEY,
    destinatario TEXT NOT NULL,
    rotulo TEXT NOT NULL,
    corpo TEXT NOT NULL,
    status TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    verbo TEXT NOT NULL DEFAULT 'enviar',
    chave_por_id INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS decisoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL,
    texto TEXT NOT NULL,
    fonte TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotencia (
    chave TEXT PRIMARY KEY,
    estado TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS manutencoes (
    dia TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS execucoes_rotinas (
    id INTEGER PRIMARY KEY,
    rotina_id TEXT NOT NULL,
    resultado TEXT NOT NULL,
    quando TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rotinas_estado (
    rotina_id TEXT PRIMARY KEY,
    rotulo TEXT NOT NULL,
    executada_em TEXT
);
"""


class EntregaRecusada(Exception):
    pass


class FilaErro(Exception):
    pass


@dataclass(frozen=True)
class Tarefa:
    id: str
    titulo: str
    dono: str
    status: str
    fonte: str
    historico: tuple[dict, ...]


@dataclass(frozen=True)
class Rascunho:
    id: str
    destinatario: str
    rotulo: str
    corpo: str
    status: str
    criado_em: str
    verbo: str = "enviar"
    chave_por_id: bool = True


def conectar(home: Path) -> sqlite3.Connection:
    home.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(home / "fila.sqlite", timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        colunas = {linha["name"] for linha in conn.execute("PRAGMA table_info(rascunhos)")}
        if "verbo" not in colunas:
            conn.execute("ALTER TABLE rascunhos ADD verbo TEXT NOT NULL DEFAULT 'enviar'")
        if "chave_por_id" not in colunas:
            conn.execute("ALTER TABLE rascunhos ADD chave_por_id INTEGER NOT NULL DEFAULT 0")
    return conn


def _agora(agora: datetime | None) -> datetime:
    if agora is not None:
        if agora.tzinfo is None:
            raise FilaErro("a data precisa ter fuso")
        return agora
    return datetime.now(timezone.utc).astimezone()


def _novo_id() -> str:
    return uuid.uuid4().hex[:12]


def _novo_token() -> str:
    return "posse-" + secrets.token_hex(16)


_TOKEN_NO_TEXTO = re.compile(r"posse-[0-9a-fA-F]{32}")


def _recusar_token_no_texto(bruto: str, onde: str) -> str:
    if _TOKEN_NO_TEXTO.search(bruto):
        raise FilaErro(f"{onde} não pode carregar token")
    return bruto


def _historico_seguro(eventos: list[dict]) -> str:
    return _recusar_token_no_texto(json.dumps(eventos, ensure_ascii=False), "histórico")


def _carregar_historico(bruto: str) -> tuple[dict, ...]:
    return tuple(json.loads(bruto))


class Fila:
    def __init__(self, conn: sqlite3.Connection, home: Path) -> None:
        self._conn = conn
        self.home = home

    @classmethod
    def abrir(cls, home: Path | None = None) -> Fila:
        pasta = home or resolver_home(criar=True)
        return cls(conectar(pasta), pasta)

    def fechar(self) -> None:
        self._conn.close()

    def _quando(self, agora: datetime | None) -> str:
        return _agora(agora).isoformat()

    def _publica(self, row: sqlite3.Row) -> Tarefa:
        return Tarefa(
            id=row["id"],
            titulo=row["titulo"],
            dono=row["dono"],
            status=row["status"],
            fonte=row["fonte"],
            historico=_carregar_historico(row["historico"]),
        )

    def _obter_linha(self, tarefa_id: str) -> sqlite3.Row:
        row = self._conn.execute(
            "SELECT * FROM tarefas WHERE id = ?",
            (tarefa_id,),
        ).fetchone()
        if row is None:
            raise FilaErro(f"Não encontrei a tarefa {tarefa_id}.")
        return row

    def criar(
        self,
        *,
        titulo: str,
        dono: str,
        fonte: str,
        agora: datetime | None = None,
    ) -> Tarefa:
        titulo = titulo.strip()
        if not titulo:
            raise FilaErro("A tarefa precisa de um título.")
        if dono not in DONOS:
            raise FilaErro("O dono precisa ser um papel: chefe, agenda ou financas.")
        quando = self._quando(agora)
        tarefa_id = _novo_id()
        historico = [{"evento": "criada", "quando": quando, "dono": dono}]
        self._conn.execute(
            """
            INSERT INTO tarefas (
                id, titulo, dono, status, token_de_posse, fonte,
                historico, criado_em, atualizado_em
            ) VALUES (?, ?, ?, 'aberta', NULL, ?, ?, ?, ?)
            """,
            (tarefa_id, titulo, dono, fonte, _historico_seguro(historico), quando, quando),
        )
        self._decisao(quando, f"Tarefa {tarefa_id} aberta para {dono}: {titulo}.", fonte)
        self._conn.commit()
        logger.info("tarefa criada id=%s dono=%s", tarefa_id, dono)
        return self.obter(tarefa_id)

    def obter(self, tarefa_id: str) -> Tarefa:
        return self._publica(self._obter_linha(tarefa_id))

    def listar(self) -> list[Tarefa]:
        rows = self._conn.execute(
            """
            SELECT id, titulo, dono, status, fonte, historico
            FROM tarefas
            ORDER BY criado_em, id
            """
        ).fetchall()
        return [self._publica(row) for row in rows]

    def assumir(self, tarefa_id: str, agora: datetime | None = None) -> str:
        row = self._obter_linha(tarefa_id)
        if row["status"] != "aberta":
            raise FilaErro(
                f"A tarefa {tarefa_id} está {row['status']} e não pode ser assumida."
            )
        quando = self._quando(agora)
        token = _novo_token()
        historico = list(_carregar_historico(row["historico"]))
        historico.append({"evento": "assumida", "quando": quando, "dono": row["dono"]})
        self._conn.execute(
            """
            UPDATE tarefas
            SET status = 'assumida', token_de_posse = ?, historico = ?, atualizado_em = ?
            WHERE id = ?
            """,
            (token, _historico_seguro(historico), quando, tarefa_id),
        )
        self._decisao(quando, f"Tarefa {tarefa_id} assumida por {row['dono']}.", row["fonte"])
        self._conn.commit()
        logger.info("tarefa assumida id=%s dono=%s", tarefa_id, row["dono"])
        return token

    def devolver(self, tarefa_id: str, agora: datetime | None = None) -> Tarefa:
        row = self._obter_linha(tarefa_id)
        if row["status"] != "assumida":
            raise FilaErro(
                f"A tarefa {tarefa_id} está {row['status']} e não pode ser devolvida."
            )
        quando = self._quando(agora)
        historico = list(_carregar_historico(row["historico"]))
        historico.append({"evento": "devolvida", "quando": quando, "dono": row["dono"]})
        self._conn.execute(
            """
            UPDATE tarefas
            SET status = 'devolvida', token_de_posse = NULL, historico = ?, atualizado_em = ?
            WHERE id = ?
            """,
            (_historico_seguro(historico), quando, tarefa_id),
        )
        self._decisao(quando, f"Tarefa {tarefa_id} devolvida por {row['dono']}.", row["fonte"])
        self._conn.commit()
        logger.info("tarefa devolvida id=%s", tarefa_id)
        return self.obter(tarefa_id)

    def entregar(
        self,
        tarefa_id: str,
        token: str,
        agora: datetime | None = None,
    ) -> str:
        row = self._obter_linha(tarefa_id)
        if row["status"] == "entregue":
            raise EntregaRecusada("entrega recusada: tarefa já entregue")
        guardado = row["token_de_posse"]
        if not guardado or not token or not _token_confere(str(guardado), str(token)):
            raise EntregaRecusada("entrega recusada: posse inválida")
        momento = _agora(agora)
        quando = momento.isoformat()
        corpo = f"Tarefa {row['id']} entregue: {row['titulo']}."
        recibo = montar_recibo(
            corpo=corpo,
            escopo=f"entrega da tarefa {row['id']}",
            fonte=row["fonte"],
            data_fonte=quando,
            agora=momento,
            head=__version__,
        )
        historico = list(_carregar_historico(row["historico"]))
        historico.append(
            {
                "evento": "entregue",
                "quando": recibo.checked_at,
                "dono": row["dono"],
                "head": recibo.head,
                "sha256": recibo.sha256,
                "fonte": row["fonte"],
            }
        )
        self._conn.execute(
            """
            UPDATE tarefas
            SET status = 'entregue', token_de_posse = NULL, historico = ?, atualizado_em = ?
            WHERE id = ?
            """,
            (_historico_seguro(historico), quando, tarefa_id),
        )
        self._decisao(
            recibo.checked_at,
            (
                f"Tarefa {tarefa_id} entregue por {row['dono']}. "
                f"head {recibo.head}. sha256 {recibo.sha256}."
            ),
            row["fonte"],
        )
        self._conn.commit()
        logger.info("tarefa entregue id=%s", tarefa_id)
        return recibo.texto

    def entregar_local(self, tarefa_id: str, agora: datetime | None = None) -> str:
        """O dono local apresenta o token guardado na fila, sem imprimi-lo."""
        row = self._obter_linha(tarefa_id)
        token = row["token_de_posse"]
        if row["status"] == "entregue" or not token:
            raise EntregaRecusada("entrega recusada: tarefa já entregue")
        return self.entregar(tarefa_id, str(token), agora)

    def criar_rascunho(
        self,
        *,
        destinatario: str,
        rotulo: str,
        corpo: str,
        agora: datetime | None = None,
        verbo: str = "enviar",
    ) -> Rascunho:
        quando = self._quando(agora)
        if verbo not in {"enviar", "agendar"}:
            raise FilaErro("Verbo de rascunho inválido.")
        rotulo = rotulo.strip()
        if not rotulo:
            raise FilaErro("O rótulo do rascunho é obrigatório.")
        rascunho_id = _novo_id()
        self._conn.execute(
            """
            INSERT INTO rascunhos (id, destinatario, rotulo, corpo, status, criado_em, verbo, chave_por_id)
            VALUES (?, ?, ?, ?, 'rascunho', ?, ?, 1)
            """,
            (rascunho_id, destinatario.strip(), rotulo, corpo, quando, verbo),
        )
        self._conn.commit()
        logger.info("rascunho criado id=%s", rascunho_id)
        return self.obter_rascunho(rascunho_id)

    def obter_rascunho(self, rascunho_id: str) -> Rascunho:
        row = self._conn.execute(
            "SELECT * FROM rascunhos WHERE id = ?",
            (rascunho_id,),
        ).fetchone()
        if row is None:
            raise FilaErro(f"Não encontrei o rascunho {rascunho_id}.")
        return _rascunho(row)

    def listar_rascunhos(self) -> list[Rascunho]:
        rows = self._conn.execute(
            "SELECT * FROM rascunhos ORDER BY criado_em, id"
        ).fetchall()
        return [_rascunho(row) for row in rows]

    def aprovar_rascunho(
        self,
        rascunho_id: str,
        *,
        frase: str | None,
        conector,
        autonomia: str = "A2",
        agora: datetime | None = None,
    ) -> ResultadoExecucao:
        rascunho = self.obter_rascunho(rascunho_id)
        if rascunho.status != "rascunho":
            return ResultadoExecucao(False, "ja_satisfeito")
        if rascunho.destinatario == DESTINATARIO_DONO:
            opt_in = self.home / "mensagem-dono.opt-in"
            if not opt_in.is_file() or opt_in.read_text(encoding="utf-8").strip() != "on":
                return ResultadoExecucao(False, "sem_opt_in")
        ledger = LedgerIdempotencia(self._conn)
        resultado = aplicar_efeito(
            risco="R3",
            autonomia=autonomia,
            acao=Acao(rascunho.verbo, rascunho.rotulo),
            referencia=f"rascunho:{rascunho.id}",
            consultar_legado=not rascunho.chave_por_id,
            frase=frase,
            conector=conector,
            ledger=ledger,
        )
        if resultado.executou or resultado.motivo == "ja_satisfeito":
            quando = self._quando(agora)
            with self._conn:
                atualizacao = self._conn.execute(
                    "UPDATE rascunhos SET status = 'aprovada' WHERE id = ? AND status = 'rascunho'",
                    (rascunho_id,),
                )
                if atualizacao.rowcount:
                    self._decisao(
                        quando,
                        (
                            f"Rascunho {rascunho_id} aprovado para {rascunho.rotulo}. "
                            "Nada foi transmitido fora da máquina."
                        ),
                        "fila local",
                    )
        return resultado

    def registrar_execucao_de_rotina(
        self,
        rotina_id: str,
        rotulo: str,
        quando: str,
        fonte: str,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO rotinas_estado (rotina_id, rotulo, executada_em)
            VALUES (?, ?, ?)
            ON CONFLICT(rotina_id) DO UPDATE SET
                rotulo = excluded.rotulo,
                executada_em = excluded.executada_em
            """,
            (rotina_id, rotulo, quando),
        )
        self._decisao(
            quando,
            f"Rotina {rotina_id} executada localmente com fixtures. Rótulo {rotulo}.",
            fonte,
        )
        self._conn.commit()

    def resumir_tentativas(self, inicio: datetime, fim: datetime) -> tuple[tuple[str, int], ...]:
        return LedgerIdempotencia(self._conn).resumir_tentativas(inicio, fim)

    def registrar_manutencao(self, dia: str, quando: str) -> bool:
        with self._conn:
            insercao = self._conn.execute("INSERT OR IGNORE INTO manutencoes VALUES (?)", (dia,))
            if not insercao.rowcount:
                return False
            self.registrar_execucao_de_rotina(
                "manutencao-diaria",
                "testada_com_fixture",
                quando,
                "donna/routines/estendidas/manutencao-diaria.yaml",
            )
        return True

    def registrar_resultado_rotina(self, rotina: str, resultado: str, quando: str) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO execucoes_rotinas (rotina_id, resultado, quando) VALUES (?, ?, ?)",
                (rotina, resultado, quando),
            )

    def ultima_rotina_com_falha(self) -> str | None:
        linha = self._conn.execute(
            "SELECT rotina_id, resultado FROM execucoes_rotinas WHERE rotina_id != ? "
            "ORDER BY id DESC LIMIT 1",
            ("vigia-de-falha",),
        ).fetchone()
        return linha["rotina_id"] if linha and linha["resultado"] == "erro" else None

    def estado_rotina(self, rotina_id: str) -> tuple[str, str | None]:
        row = self._conn.execute(
            "SELECT rotulo, executada_em FROM rotinas_estado WHERE rotina_id = ?",
            (rotina_id,),
        ).fetchone()
        if row is None:
            return ("disponivel", None)
        return (row["rotulo"], row["executada_em"])

    def regenerar_estado(self) -> Path:
        self._gravar_estado()
        return self.home / "ESTADO.md"

    def _decisao(self, quando: str, texto: str, fonte: str) -> None:
        _recusar_token_no_texto(texto, "decisão")
        self._conn.execute(
            "INSERT INTO decisoes (quando, texto, fonte) VALUES (?, ?, ?)",
            (quando, texto, fonte),
        )
        self._gravar_estado()

    def _gravar_estado(self) -> None:
        rows = self._conn.execute(
            """
            SELECT quando, texto, fonte
            FROM decisoes
            ORDER BY quando DESC, id DESC
            """
        ).fetchall()
        decisoes = [
            Decisao(quando=row["quando"], texto=row["texto"], fonte=row["fonte"])
            for row in rows
        ]
        gravar_estado(self.home, decisoes)


def _rascunho(row: sqlite3.Row) -> Rascunho:
    return Rascunho(
        id=row["id"],
        destinatario=row["destinatario"],
        rotulo=row["rotulo"],
        corpo=row["corpo"],
        status=row["status"],
        criado_em=row["criado_em"],
        verbo=row["verbo"],
        chave_por_id=bool(row["chave_por_id"]),
    )


def _token_confere(guardado: str, apresentado: str) -> bool:
    try:
        return hmac.compare_digest(guardado, apresentado)
    except (TypeError, ValueError):
        return False
