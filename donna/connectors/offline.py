"""Conector da Fase 1. Não abre rede e não transmite."""

from __future__ import annotations


class ConectorOffline:
    def executar(self, acao) -> str:
        del acao
        return "conector desligado: nada foi transmitido"
