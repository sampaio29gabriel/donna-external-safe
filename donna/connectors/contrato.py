"""Leitura opcional com seleção explícita e sem transporte padrão."""

from __future__ import annotations

import os
from datetime import date
from threading import Lock
from typing import Protocol, TypeVar

Item = TypeVar("Item", covariant=True)


class ConectorLeitura(Protocol[Item]):
    @property
    def rotulo(self) -> str: ...

    def ler(self, hoje: date) -> tuple[Item, ...]: ...


class ConectorDesligado:
    rotulo = "disponivel"

    def ler(self, hoje: date) -> tuple[()]:
        return ()


def selecionar(
    variavel: str, transporte: ConectorLeitura[Item] | None = None
) -> ConectorLeitura[Item] | ConectorDesligado:
    if transporte is not None and os.environ.get(variavel) == "on":
        return transporte
    return ConectorDesligado()


class LeituraAcompanhada:
    """Registra a origem da última leitura bem-sucedida e confere seus IDs."""

    def __init__(self, transporte: ConectorLeitura, *, origem: str) -> None:
        if origem not in {"fixture", "servico"}:
            raise ValueError("Origem esperada: fixture ou serviço.")
        self._transporte = transporte
        self._origem = origem
        self._identificadores: frozenset[str] = frozenset()
        self._trava = Lock()
        self.rotulo = "disponivel"

    def ler(self, hoje: date) -> tuple:
        itens = self._transporte.ler(hoje)
        identificadores = frozenset(item.id for item in itens)
        with self._trava:
            if self._origem == "fixture":
                self.rotulo = "testada_com_fixture"
            elif identificadores & self._identificadores:
                self.rotulo = "verificada_por_leitura"
            else:
                self.rotulo = "testada_no_servico"
            self._identificadores = identificadores
        return itens
