import hashlib
import json

from donna.core.llm import consultar, obter_provedor


def test_modelo_nomeado_usa_so_transporte_injetado(monkeypatch, tmp_path):
    pedidos = []

    def transporte(texto):
        pedidos.append(texto)
        return "Resposta sintética da Acme Ltda."

    monkeypatch.setenv("DONNA_LLM_PROVIDER", "local")
    recibo = consultar("Pergunta fictícia", obter_provedor(transporte=transporte), tmp_path)
    assert pedidos == ["Pergunta fictícia"]
    log = json.loads((tmp_path / "llm-saidas.jsonl").read_text())
    resposta = "Resposta sintética da Acme Ltda.".encode()
    assert log == {
        "sha256": hashlib.sha256(resposta).hexdigest(),
        "tamanho": recibo.tamanho,
        "provedor": "local",
    }
