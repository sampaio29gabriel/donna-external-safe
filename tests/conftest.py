"""Isola a casa local e recusa rede em todo teste."""

from __future__ import annotations

import socket
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from donna.core.queue import Fila

RAIZ = Path(__file__).resolve().parents[1]
_SOCKET_ORIGINAL = socket.socket


class SocketBloqueado(_SOCKET_ORIGINAL):
    def connect(self, address):  # noqa: ANN001
        raise RuntimeError("rede desligada nos testes")

    def connect_ex(self, address):  # noqa: ANN001
        raise RuntimeError("rede desligada nos testes")


def _rede_desligada(*_args, **_kwargs):
    raise RuntimeError("rede desligada nos testes")


@pytest.fixture(autouse=True)
def _isolamento(tmp_path, monkeypatch):
    monkeypatch.setenv("DONNA_HOME", str(tmp_path / "casa"))
    monkeypatch.setenv("DONNA_FIXTURES", str(RAIZ / "fixtures"))
    monkeypatch.setenv("DONNA_LLM_PROVIDER", "fixture")
    for nome in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "XAI_API_KEY"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr(socket, "socket", SocketBloqueado)
    monkeypatch.setattr(socket, "create_connection", _rede_desligada)


@pytest.fixture
def hoje():
    return date(2026, 12, 6)


@pytest.fixture
def agora():
    return datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def fila():
    aberta = Fila.abrir()
    try:
        yield aberta
    finally:
        aberta.fechar()
