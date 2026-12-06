"""Apaga credencial literal antes de um texto ir a um modelo."""

from __future__ import annotations

import re

_PADROES = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*"),
    re.compile(r"(?i)\b(api[_-]?key|secret|password|senha)\b\s*[:=]\s*\S+"),
)


def redigir(texto: str) -> str:
    limpo = texto
    for padrao in _PADROES:
        limpo = padrao.sub("[REDACTED]", limpo)
    return limpo
