"""Lê os YAML de agentes e rotinas. Sumiço do arquivo não derruba a assinatura."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Agente:
    papel: str
    nome_exibido: str
    persona: str
    autonomia_teto: str
    ferramentas: tuple[str, ...]
    skill: str | None = None
    gatilhos: tuple[str, ...] = ()
    resposta: str | None = None
    triagem: str | None = None
    gatilhos_triagem: tuple[str, ...] = ()
    gatilhos_recusa: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rotina:
    id: str
    cron: str
    produz: str
    fontes: tuple[str, ...]
    silencio_se_vazio: bool


def ler_yaml(caminho: Path) -> dict:
    try:
        import yaml
    except ImportError as erro:
        raise RuntimeError(
            "Falta o pacote PyYAML. Na pasta do projeto, rode: pip install -e ."
        ) from erro
    with caminho.open(encoding="utf-8") as arquivo:
        dado = yaml.safe_load(arquivo)
    if dado is None:
        return {}
    if not isinstance(dado, dict):
        raise ValueError(f"O arquivo {caminho.name} precisa ser um mapa YAML.")
    return dado


def carregar_agentes(pasta: Path) -> dict[str, Agente]:
    if not pasta.is_dir():
        return {}
    agentes: dict[str, Agente] = {}
    for caminho in sorted(pasta.glob("*.yaml")):
        dado = ler_yaml(caminho)
        papel = str(dado.get("papel", "")).strip()
        if not papel:
            continue
        ferramentas = tuple(str(item) for item in (dado.get("ferramentas") or []))
        agentes[papel] = Agente(
            papel=papel,
            nome_exibido=str(dado.get("nome_exibido") or papel).strip(),
            persona=str(dado.get("persona") or "").strip(),
            autonomia_teto=str(dado.get("autonomia_teto") or "A0"),
            ferramentas=ferramentas,
            skill=dado.get("skill"),
            gatilhos=tuple(dado.get("gatilhos") or ()),
            resposta=dado.get("resposta"),
            triagem=dado.get("triagem"),
            gatilhos_triagem=tuple(dado.get("gatilhos_triagem") or ()),
            gatilhos_recusa=tuple(dado.get("gatilhos_recusa") or ()),
        )
    return agentes


def agentes_ativos(pasta: Path) -> dict[str, Agente]:
    return carregar_agentes(pasta) | carregar_agentes(pasta / "estendidos")


def assinatura_de(agentes: dict[str, Agente]) -> str:
    chefe = agentes.get("chefe")
    if chefe is None or not chefe.nome_exibido.strip():
        return "— Coordenação"
    return f"— {chefe.nome_exibido.strip()}"


def carregar_rotinas(pasta: Path) -> dict[str, Rotina]:
    if not pasta.is_dir():
        return {}
    rotinas: dict[str, Rotina] = {}
    for caminho in sorted(pasta.glob("*.yaml")):
        dado = ler_yaml(caminho)
        rotina_id = str(dado.get("id") or caminho.stem)
        fontes = tuple(str(item) for item in (dado.get("fontes") or []))
        rotinas[rotina_id] = Rotina(
            id=rotina_id,
            cron=str(dado.get("cron") or ""),
            produz=str(dado.get("produz") or ""),
            fontes=fontes,
            silencio_se_vazio=bool(dado.get("silencio_se_vazio", False)),
        )
    return rotinas
