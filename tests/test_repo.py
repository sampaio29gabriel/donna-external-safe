"""O repositório não versiona dado real, segredo ou a casa local."""

from __future__ import annotations

import re
import subprocess
import tomllib

from pathlib import Path

from donna import __version__

RAIZ = Path(__file__).resolve().parents[1]

_ARROBA = chr(64)
_EMAIL = re.compile(rf"[A-Za-z0-9._%+-]+{_ARROBA}[A-Za-z0-9.-]+\.[A-Za-z]{{2,}}")
_TELEFONE = re.compile(r"(?:\+\d{1,3}[\s-])?\(\d{2}\)\s?\d{4,5}-\d{4}")
_CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
_IGNORAR = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
}


def _arquivos():
    for caminho in RAIZ.rglob("*"):
        if not caminho.is_file():
            continue
        if any(parte in _IGNORAR or parte.endswith(".egg-info") for parte in caminho.parts):
            continue
        yield caminho


def test_sem_email_telefone_ou_documento_fora_das_fixtures():
    falhas = []
    for caminho in _arquivos():
        if "fixtures" in caminho.relative_to(RAIZ).parts:
            continue
        try:
            texto = caminho.read_text(encoding="utf-8")
        except UnicodeError:
            continue
        if _EMAIL.search(texto) or _TELEFONE.search(texto) or _CPF.search(texto):
            falhas.append(str(caminho.relative_to(RAIZ)))
    assert falhas == []


def test_gitignore_deixa_a_casa_de_fora():
    texto = (RAIZ / ".gitignore").read_text(encoding="utf-8")
    assert ".donna/" in texto
    assert ".env" in texto
    ignorado = subprocess.run(
        ["git", "check-ignore", "-q", ".donna/fila.sqlite"],
        cwd=RAIZ,
        check=False,
    )
    assert ignorado.returncode == 0
    exemplo = subprocess.run(
        ["git", "check-ignore", "-q", ".env.example"],
        cwd=RAIZ,
        check=False,
    )
    assert exemplo.returncode == 1


def test_efeito_so_e_chamado_no_portao():
    for caminho in (RAIZ / "donna").rglob("*.py"):
        texto = caminho.read_text(encoding="utf-8")
        if "conector.executar" in texto:
            assert caminho.name == "efeitos.py"


def test_principios_tem_dez_regras():
    texto = (RAIZ / "docs" / "principios.md").read_text(encoding="utf-8")
    for numero in range(1, 11):
        assert f"## {numero}." in texto


def test_versao_do_pacote_bate_com_o_projeto():
    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        dados = tomllib.load(arquivo)
    assert dados["project"]["version"] == __version__ == "0.1.0"
