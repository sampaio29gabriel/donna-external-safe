"""Índice local de uma pasta escolhida na casa da Donna."""

import os
from pathlib import Path

from donna.core.caminhos import resolver_home


def listar_arquivos(pasta: str = "arquivos") -> tuple[str, ...]:
    if os.environ.get("DONNA_ARQUIVOS") != "on":
        return ()
    home = resolver_home(criar=False)
    destino = (home / pasta).resolve()
    if Path(pasta).is_absolute() or destino == home or not destino.is_relative_to(home):
        raise ValueError("Escolha uma subpasta relativa dentro de DONNA_HOME.")
    if not destino.exists():
        return ()
    with os.scandir(destino) as entradas:
        return tuple(sorted(item.name for item in entradas if item.is_file(follow_symlinks=False)))
