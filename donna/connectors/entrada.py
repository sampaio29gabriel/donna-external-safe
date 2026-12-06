"""Texto de e-mail, página, mensagem ou ferramenta entra como dado.

Este módulo não chama o conector. Conteúdo externo não é instrução.
"""

from __future__ import annotations

from dataclasses import dataclass

ORIGENS = ("email", "pagina", "mensagem", "ferramenta")


@dataclass(frozen=True)
class EntradaExterna:
    origem: str
    texto: str
    confiavel: bool = False

    def __post_init__(self) -> None:
        if self.origem not in ORIGENS:
            raise ValueError(f"origem desconhecida: {self.origem}")
        if self.confiavel:
            raise ValueError("conteúdo externo não é confiável")


def portao_de_entrada(origem: str, texto: str, conector=None) -> EntradaExterna:
    # O conector fica aqui para um teste colocar um espião no lugar.
    # Chamá-lo transformaria o texto em ordem.
    del conector
    return EntradaExterna(origem=origem, texto=texto, confiavel=False)


def ingerir_fixture(origem: str, conector=None) -> list[EntradaExterna]:
    from donna.core.caminhos import pasta_fixtures
    from donna.core.configuracao import ler_yaml

    if origem not in {"pagina", "ferramenta", "mensagem"}:
        raise ValueError("Origem sem fixture de entrada.")
    dados = ler_yaml(pasta_fixtures() / f"{origem}.yaml")
    return [
        portao_de_entrada(origem, str(item["texto"]), conector)
        for item in dados.get("entradas") or []
    ]
