import subprocess
from pathlib import Path

import pytest

from donna.cli import main


@pytest.mark.parametrize("entrada_vazia", [False, True])
def test_init_grava_persona_so_na_casa_e_pergunta_uma_vez(
    tmp_path, monkeypatch, entrada_vazia
):
    casa = tmp_path / "casa"
    nome_digitado = f"Alex Exemplo ({tmp_path.name})"
    entrada = "   " if entrada_vazia else f"  {nome_digitado}  "
    nome_esperado = "Alex Exemplo" if entrada_vazia else nome_digitado
    perguntas = []

    def responder(pergunta):
        perguntas.append(pergunta)
        return entrada if len(perguntas) == 1 else "Alex Exemplo"

    monkeypatch.setattr("builtins.input", responder)
    monkeypatch.setenv("DONNA_FIXTURES", str(tmp_path / "fixtures-ausentes"))

    assert main(["init"]) == 0
    assert main(["init"]) == 0
    assert len(perguntas) == 1
    assert (casa / "persona.txt").read_text(encoding="utf-8") == f"{nome_esperado}\n"
    assert {arquivo.name for arquivo in casa.iterdir()} == {
        "ESTADO.md",
        "fila.sqlite",
        "persona.txt",
    }
    if not entrada_vazia:
        busca = subprocess.run(
            ["git", "grep", "--untracked", "-I", "-F", "-l", "-e", nome_digitado],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            check=False,
        )
        assert busca.returncode == 1, busca.stdout


def test_ask_funciona_sem_init(tmp_path, monkeypatch, capsys):
    def recusar_pergunta(_pergunta):
        pytest.fail("donna ask pediu o nome da persona")

    monkeypatch.setattr("builtins.input", recusar_pergunta)

    assert main(["ask", "o que tenho amanhã?"]) == 0
    assert "fixtures/agenda.yaml" in capsys.readouterr().out
    assert not (tmp_path / "casa" / "persona.txt").exists()


def test_cli_consulta_persona_salva(tmp_path, capsys):
    casa = tmp_path / "casa"
    casa.mkdir()
    (casa / "persona.txt").write_text("Alex Exemplo (Acme)", encoding="utf-8")
    assert main(["persona"]) == 0
    assert capsys.readouterr().out == "Alex Exemplo (Acme)\n"
