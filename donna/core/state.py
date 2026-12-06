"""ESTADO.md regenerável. A decisão mais nova fica no topo."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Decisao:
    quando: str
    texto: str
    fonte: str


def render_estado(decisoes: list[Decisao]) -> str:
    partes = ["# Estado", ""]
    if not decisoes:
        partes.append("Nenhuma decisão registrada.")
        partes.append("")
        return "\n".join(partes)
    for item in decisoes:
        partes.append(f"## {item.quando}")
        partes.append("")
        partes.append(f"- {item.texto}")
        partes.append(f"- Fonte: {item.fonte}")
        partes.append("")
    return "\n".join(partes)


def gravar_estado(home: Path, decisoes: list[Decisao]) -> Path:
    destino = home / "ESTADO.md"
    destino.write_text(render_estado(decisoes), encoding="utf-8")
    return destino
