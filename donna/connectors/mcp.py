"""Adaptador MCP interativo, sem transporte padrão."""

import os
from collections.abc import Callable

from donna.connectors.entrada import EntradaExterna, portao_de_entrada


def consultar(
    pedido: str,
    *,
    interativa: bool = False,
    transporte: Callable[[str], str] | None = None,
) -> EntradaExterna | None:
    if not interativa or os.environ.get("DONNA_MCP") != "on" or transporte is None:
        return None
    return portao_de_entrada("ferramenta", transporte(pedido))
