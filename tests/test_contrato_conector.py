import pytest

from donna.connectors.contrato import selecionar
from donna.core.caminhos import pasta_fixtures


@pytest.mark.parametrize("variavel,fixture", [
    ("DONNA_EMAIL", "caixa.yaml"),
    ("DONNA_AGENDA", "agenda.yaml"),
])
@pytest.mark.parametrize("valor", [None, "off"])
def test_conector_desligado_fica_disponivel(monkeypatch, hoje, variavel, fixture, valor):
    class Transporte:
        rotulo = "configurada"

        def ler(self, hoje):
            pytest.fail("O conector desligado chamou o transporte")

    if valor is None:
        monkeypatch.delenv(variavel, raising=False)
    else:
        monkeypatch.setenv(variavel, valor)
    assert (pasta_fixtures() / fixture).is_file()
    conector = selecionar(variavel, Transporte())
    assert conector.rotulo == "disponivel"
    assert conector.ler(hoje) == ()


def test_caixa_chama_duble_so_quando_ligada(monkeypatch, hoje, agora, fila):
    from donna.connectors.leitura import ler_caixa
    from donna.gabinete import gerar_toque

    chamadas = []

    class Transporte:
        rotulo = "testada_com_fixture"

        def ler(self, dia):
            chamadas.append(dia)
            return tuple(ler_caixa(dia))

    monkeypatch.setenv("DONNA_EMAIL", "off")
    assert "Relatório ao cliente" in gerar_toque(
        "toque-manha", hoje=hoje, agora=agora, email=Transporte()
    )
    assert chamadas == []
    monkeypatch.setenv("DONNA_EMAIL", "on")
    texto = gerar_toque("toque-manha", hoje=hoje, agora=agora, email=Transporte())
    assert chamadas == [hoje]
    assert "Relatório ao cliente (dado, sem ação)" in texto
    assert fila.listar_rascunhos() == []


def test_rotulo_so_sobe_quando_leitura_confere_o_mesmo_identificador(hoje):
    from types import SimpleNamespace

    from donna.connectors.contrato import LeituraAcompanhada

    class Transporte:
        rotulo = "configurada"

        def __init__(self):
            self.identificador = "agenda-acme"

        def ler(self, dia):
            return (SimpleNamespace(id=self.identificador),)

    transporte = Transporte()
    servico = LeituraAcompanhada(transporte, origem="servico")
    assert servico.rotulo == "disponivel"
    servico.ler(hoje)
    assert servico.rotulo == "testada_no_servico"
    transporte.identificador = "agenda-acme-revisada"
    servico.ler(hoje)
    assert servico.rotulo == "testada_no_servico"
    servico.ler(hoje)
    assert servico.rotulo == "verificada_por_leitura"

    fixture = LeituraAcompanhada(transporte, origem="fixture")
    fixture.ler(hoje)
    fixture.ler(hoje)
    assert fixture.rotulo == "testada_com_fixture"
