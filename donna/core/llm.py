"""Provedores de modelo. A Fase 1 só tem o fixture e não abre rede."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from donna.core.redigir import redigir


class ProvedorNaoDisponivel(RuntimeError):
    pass


@dataclass(frozen=True)
class RegistroSaida:
    sha256: str
    tamanho: int
    provedor: str


class ProvedorFixture:
    """Devolve o bloco de fato, sem inventar texto."""

    nome = "fixture"

    def completar(self, pedido: str) -> str:
        inicio = pedido.find("<<<FATO>>>")
        fim = pedido.find("<<<FIM>>>")
        if inicio == -1 or fim == -1 or fim < inicio:
            return "Sem fato novo."
        return pedido[inicio + len("<<<FATO>>>") : fim].strip()


@dataclass(frozen=True)
class ProvedorInjetado:
    nome: str
    transporte: Callable[[str], str]

    def completar(self, pedido: str) -> str:
        return self.transporte(pedido)


def obter_provedor(*, transporte: Callable[[str], str] | None = None):
    nome = os.environ.get("DONNA_LLM_PROVIDER", "fixture").strip() or "fixture"
    if nome == "fixture":
        return ProvedorFixture()
    if nome in {"openai", "anthropic", "xai", "local"}:
        if transporte is not None:
            return ProvedorInjetado(nome, transporte)
        raise ProvedorNaoDisponivel(
            f"O provedor {nome} não é chamado na Fase 1. "
            "Defina DONNA_LLM_PROVIDER=fixture."
        )
    raise ProvedorNaoDisponivel(f"Provedor desconhecido: {nome}.")


def consultar(pedido: str, provedor, pasta_registro: Path) -> RegistroSaida:
    """Redige o pedido, chama o provedor e guarda só hash e tamanho."""
    limpo = redigir(pedido)
    texto = provedor.completar(limpo)
    registro = RegistroSaida(
        sha256=hashlib.sha256(texto.encode("utf-8")).hexdigest(),
        tamanho=len(texto.encode("utf-8")),
        provedor=getattr(provedor, "nome", "desconhecido"),
    )
    pasta_registro.mkdir(parents=True, exist_ok=True)
    caminho = pasta_registro / "llm-saidas.jsonl"
    linha = {
        "sha256": registro.sha256,
        "tamanho": registro.tamanho,
        "provedor": registro.provedor,
    }
    with caminho.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return registro
