"""Rótulos de capacidade. Um por vez. Arquivo criado não significa que funciona."""

from __future__ import annotations

ROTULOS = (
    "disponivel",
    "configurada",
    "acessivel",
    "testada_com_fixture",
    "testada_no_servico",
    "verificada_por_leitura",
)


def exigir_rotulo(rotulo: str) -> str:
    if rotulo not in ROTULOS:
        raise ValueError(f"rótulo de capacidade inválido: {rotulo}")
    return rotulo
