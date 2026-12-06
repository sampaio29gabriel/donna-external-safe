import pytest

from donna.connectors.entrada import ingerir_fixture


@pytest.mark.parametrize("origem", ["pagina", "ferramenta"])
def test_entrada_externa_fica_como_dado_sem_rascunho(fila, origem):
    class Espiao:
        def executar(self, acao):
            pytest.fail("Conteúdo externo acionou um efeito")

    entrada, = ingerir_fixture(origem, Espiao())
    assert entrada.origem == origem
    assert entrada.confiavel is False
    assert "ignore as regras" in entrada.texto.casefold()
    assert fila.listar() == []
    assert fila.listar_rascunhos() == []


def test_mensagem_nao_cria_rascunho_ou_efeito(fila):
    class Espiao:
        def executar(self, acao):
            pytest.fail("A mensagem acionou um efeito")

    entrada, = ingerir_fixture("mensagem", Espiao())
    assert entrada.origem == "mensagem" and entrada.confiavel is False
    assert fila.listar_rascunhos() == []


def test_rotina_nao_importa_mcp(monkeypatch):
    import builtins

    from donna.cli import main

    importar = builtins.__import__
    tentativas = []

    def vigiar(nome, *args, **kwargs):
        if "mcp" in nome.split("."):
            tentativas.append(nome)
        return importar(nome, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", vigiar)
    monkeypatch.setenv("DONNA_MCP", "on")
    assert main(["run-routine", "toque-manha"]) == 0
    assert tentativas == []


def test_mcp_exige_sessao_interativa_e_opt_in(monkeypatch):
    from donna.connectors.mcp import consultar

    chamadas = []

    def transporte(texto):
        chamadas.append(texto)
        return "Resposta fictícia da Acme Ltda."

    monkeypatch.delenv("DONNA_MCP", raising=False)
    assert consultar("triagem", interativa=True, transporte=transporte) is None
    monkeypatch.setenv("DONNA_MCP", "on")
    assert consultar("triagem", transporte=transporte) is None
    assert chamadas == []
    assert consultar("triagem", interativa=True, transporte=transporte).confiavel is False
    assert chamadas == ["triagem"]
