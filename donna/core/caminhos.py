"""Pastas do repositório e da casa local.

A casa (`DONNA_HOME`) fica fora do Git. O padrão é `~/.donna/`.
"""

from __future__ import annotations

import os
from pathlib import Path


class HomeInvalida(RuntimeError):
    """DONNA_HOME apontaria para dentro do repositório."""


def raiz_do_codigo() -> Path:
    """Diretório que contém o pacote e, no checkout, as fixtures."""
    return Path(__file__).resolve().parents[2]


def pasta_agentes() -> Path:
    return Path(__file__).resolve().parents[1] / "agents"


def pasta_rotinas() -> Path:
    return Path(__file__).resolve().parents[1] / "routines"


def pasta_skills() -> Path:
    return Path(__file__).resolve().parents[1] / "skills"


def pasta_fixtures() -> Path:
    env = os.environ.get("DONNA_FIXTURES", "").strip()
    if env:
        caminho = Path(env).expanduser().resolve()
        if not caminho.is_dir():
            raise FileNotFoundError(f"DONNA_FIXTURES não é uma pasta: {caminho}")
        return caminho
    no_cwd = Path.cwd() / "fixtures"
    if (no_cwd / "agenda.yaml").is_file():
        return no_cwd.resolve()
    perto = raiz_do_codigo() / "fixtures"
    if (perto / "agenda.yaml").is_file():
        return perto
    instalada = Path(__file__).resolve().parents[1] / "_fixtures"
    if (instalada / "agenda.yaml").is_file():
        return instalada
    raise FileNotFoundError(
        "Não encontrei a pasta fixtures. Entre na raiz do repositório e tente de novo."
    )


def _raiz_repositorio() -> Path | None:
    for inicio in (Path.cwd(), raiz_do_codigo()):
        atual = inicio if inicio.is_dir() else inicio.parent
        for _ in range(8):
            if (atual / "pyproject.toml").is_file() and (atual / ".git").exists():
                return atual.resolve()
            if atual.parent == atual:
                break
            atual = atual.parent
    return None


def resolver_home(*, criar: bool = True) -> Path:
    bruto = os.environ.get("DONNA_HOME", "").strip()
    home = Path(bruto).expanduser() if bruto else Path.home() / ".donna"
    home = home.resolve()
    raiz = _raiz_repositorio()
    if raiz is not None:
        try:
            home.relative_to(raiz)
        except ValueError:
            pass
        else:
            raise HomeInvalida(
                "DONNA_HOME não pode ficar dentro do repositório. "
                "Deixe o padrão (~/.donna/) ou escolha uma pasta fora do Git."
            )
    if criar:
        home.mkdir(parents=True, exist_ok=True)
    return home
