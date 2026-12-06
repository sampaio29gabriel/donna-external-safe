"""Portão puro de risco e autonomia.

A mesma entrada produz a mesma decisão. Este módulo não lê arquivo,
não abre banco, não chama modelo e não usa a rede.

Matriz da Fase 1, para um passo que não é irreversível:

    R0  qualquer autonomia válida  ALLOW
    R1  A0 DENY; A1–A2 PREPARE_ONLY; A3–A5 ALLOW
    R2  A0–A2 DENY; A3 PREPARE_ONLY; A4–A5 ALLOW
    R3  HUMAN_GATE, salvo autonomia A5 com grant exato
    R4  HUMAN_GATE

Pagar, apagar, enviar e agendar são irreversíveis: só viram ALLOW em R3 com a
frase exata. Grant, autonomia alta, capacidade e leitura verificada não
substituem essa frase. R4 não executa na Fase 1.
"""

from __future__ import annotations

from dataclasses import dataclass

RISCOS = ("R0", "R1", "R2", "R3", "R4")
AUTONOMIAS = ("A0", "A1", "A2", "A3", "A4", "A5")
VERBOS_IRREVERSIVEIS = ("pagar", "apagar", "enviar", "agendar")

_NIVEL = {nome: indice for indice, nome in enumerate(AUTONOMIAS)}


@dataclass(frozen=True)
class Acao:
    verbo: str
    rotulo: str


@dataclass(frozen=True)
class Grant:
    verbo: str
    rotulo: str


def normalizar_frase(texto: str) -> str:
    return " ".join(texto.casefold().split())


def frase_esperada(verbo: str, rotulo: str) -> str:
    return normalizar_frase(f"autorizo {verbo} {rotulo}")


def frase_confere(verbo: str, rotulo: str, frase: str | None) -> bool:
    """A frase inteira tem de bater. Trecho, maiúscula e espaço repetido não criam outro caso."""
    verbo = normalizar_frase(verbo)
    if frase is None or verbo not in VERBOS_IRREVERSIVEIS or not rotulo.strip():
        return False
    return normalizar_frase(frase) == frase_esperada(verbo, rotulo)


def _grant_exato(grant: Grant | None, acao: Acao) -> bool:
    if grant is None:
        return False
    if "*" in grant.verbo or "*" in grant.rotulo:
        return False
    if not grant.verbo.strip() or not grant.rotulo.strip():
        return False
    return grant.verbo == acao.verbo and grant.rotulo == acao.rotulo


def decidir(
    *,
    risco: str,
    autonomia: str,
    acao: Acao,
    frase: str | None = None,
    grant: Grant | None = None,
    capacidade: str | None = None,
    provedor_saudavel: bool | None = None,
    leitura_verificada: bool | None = None,
) -> str:
    """Devolve ALLOW, PREPARE_ONLY, HUMAN_GATE ou DENY.

    `capacidade`, `provedor_saudavel` e `leitura_verificada` existem para
    deixar explícito que não autorizam. São ignorados de propósito.
    """
    del capacidade, provedor_saudavel, leitura_verificada

    if risco not in RISCOS or autonomia not in AUTONOMIAS:
        return "DENY"
    if risco == "R4":
        return "HUMAN_GATE"
    verbo = normalizar_frase(acao.verbo)
    if verbo in VERBOS_IRREVERSIVEIS:
        if risco != "R3" or not acao.rotulo.strip():
            return "DENY"
        return "ALLOW" if frase_confere(verbo, acao.rotulo, frase) else "HUMAN_GATE"
    if risco == "R3":
        if autonomia == "A5" and _grant_exato(grant, acao):
            return "ALLOW"
        return "HUMAN_GATE"

    nivel = _NIVEL[autonomia]
    if risco == "R2":
        if nivel >= _NIVEL["A4"]:
            return "ALLOW"
        if nivel >= _NIVEL["A3"]:
            return "PREPARE_ONLY"
        return "DENY"
    if risco == "R1":
        if nivel >= _NIVEL["A3"]:
            return "ALLOW"
        if nivel >= _NIVEL["A1"]:
            return "PREPARE_ONLY"
        return "DENY"
    return "ALLOW"
