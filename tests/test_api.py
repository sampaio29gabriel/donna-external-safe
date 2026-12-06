import io
import json

import pytest

from donna.api import Aplicacao, Handler, criar_servidor


class Conexao:
    def __init__(self, pedido: bytes):
        self.entrada = io.BytesIO(pedido)
        self.saida = bytearray()

    def makefile(self, *_args):
        return self.entrada

    def sendall(self, dados):
        self.saida.extend(dados)


def chamar(app, caminho, *, host="127.0.0.1:8765", metodo="GET", dados=None):
    corpo = json.dumps(dados or {}).encode()
    pedido = (
        f"{metodo} {caminho} HTTP/1.1\r\nHost: {host}\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(corpo)}\r\n\r\n"
    ).encode() + corpo
    conexao = Conexao(pedido)
    Handler(conexao, ("127.0.0.1", 1), object(), app=app)
    cabecalho, corpo = bytes(conexao.saida).split(b"\r\n\r\n", 1)
    return int(cabecalho.split()[1]), corpo


def test_http_local_sem_socket(monkeypatch):
    chamadas = []

    def resposta(pergunta):
        chamadas.append(pergunta)
        return "Agenda da Acme Ltda."

    monkeypatch.setattr("donna.api.responder", resposta)
    app = Aplicacao()
    status, dados = chamar(app, "/health")
    assert status == 200 and json.loads(dados) == {"status": "ok"}
    status, dados = chamar(app, "/api/v2/today")
    assert status == 200 and json.loads(dados) == {"texto": "Agenda da Acme Ltda."}
    assert chamadas == ["o que tenho hoje?"]
    assert chamar(app, "/health", host="exemplo.invalid")[0] == 403


def test_servidor_recusa_bind_publico():
    with pytest.raises(ValueError, match="127.0.0.1"):
        criar_servidor("0.0.0.0")


@pytest.mark.parametrize(("decisao", "estado"), [("approve", "approved"), ("reject", "rejected")])
def test_projetos_e_decisao_sintetica_idempotente(decisao, estado):
    app = Aplicacao()
    for caminho in ("projects", "projects/acme", "projects/acme/actions", "actions"):
        assert chamar(app, f"/api/v2/{caminho}")[0] == 200
    rota = f"/api/v2/actions/resumo-acme/{decisao}"
    primeira = json.loads(chamar(app, rota, metodo="POST")[1])
    segunda = json.loads(chamar(app, rota, metodo="POST")[1])
    assert primeira["action"]["status"] == estado
    assert primeira["alterada"] and not segunda["alterada"]
    for secao in ("decisions", "activity"):
        status, dados = chamar(app, f"/api/v2/projects/acme/{secao}")
        assert status == 200
        assert len(json.loads(dados)[secao]) == 1
    assert chamar(app, "/api/v2/projects/inexistente")[0] == 404


def test_runs_registram_todas_as_transicoes_e_cancelamento():
    app = Aplicacao()
    primeira = app.demo.criar_run()
    segunda = app.demo.criar_run()
    assert json.loads(chamar(app, "/api/v2/runs")[1])["runs"] == [primeira, segunda]
    assert json.loads(chamar(app, f"/api/v2/runs/{primeira['id']}")[1]) == primeira

    cancelar = f"/api/v2/runs/{primeira['id']}/cancel"
    assert chamar(app, cancelar, metodo="POST")[0] == 200
    assert chamar(app, cancelar, metodo="POST")[0] == 409
    aprovar = f"/api/v2/actions/{segunda['action']}/approve"
    assert chamar(app, aprovar, metodo="POST")[0] == 200
    assert chamar(app, f"/api/v2/runs/{segunda['id']}/cancel", metodo="POST")[0] == 409

    eventos = json.loads(chamar(app, "/api/v2/events")[1])["events"]
    etapas = ["created", "planning", "queued", "running", "awaiting_approval"]
    for run, final in [(primeira, "cancelled"), (segunda, "completed")]:
        assert [e["status"] for e in eventos if e["run"] == run["id"]] == etapas + [final]


def test_demo_cria_run_sem_chamar_conector(monkeypatch):
    chamadas = []
    monkeypatch.setattr("donna.connectors.offline.ConectorOffline.executar", lambda *args: chamadas.append(args))
    status, dados = chamar(Aplicacao(), "/api/v2/demo/runs", metodo="POST")
    assert status == 201
    assert json.loads(dados)["status"] == "awaiting_approval"
    assert chamadas == []


def test_comando_reusa_responder_e_status_mostra_conectores_desligados(monkeypatch):
    monkeypatch.setenv("DONNA_EMAIL", "off")
    monkeypatch.delenv("DONNA_AGENDA", raising=False)
    monkeypatch.setattr("donna.api.responder", lambda pergunta: f"Resposta: {pergunta}")
    app = Aplicacao()
    status, dados = chamar(
        app, "/api/v2/command", metodo="POST", dados={"pergunta": "  agenda  "}
    )
    assert status == 200 and json.loads(dados)["texto"] == "Resposta: agenda"
    assert chamar(app, "/api/v2/command", metodo="POST", dados={"pergunta": 1})[0] == 400
    status, dados = chamar(app, "/api/v2/system/integrations")
    assert status == 200
    assert json.loads(dados) == {"integrations": [
        {"id": "email", "rotulo": "disponivel"}, {"id": "agenda", "rotulo": "disponivel"}
    ]}
    assert chamar(app, "/api/v2/system/runtimes")[0] == 200
    assert chamar(app, "/api/v2/system/status")[0] == 200


def test_cinco_paginas_usam_api_e_fixtures_nao_sao_servidas():
    app = Aplicacao()
    for rota in ("/hoje", "/projetos", "/acoes", "/conversar", "/sistema"):
        status, corpo = chamar(app, rota)
        assert status == 200 and b"/assets/app.js" in corpo
        assert b"fixtures/" not in corpo
    status, javascript = chamar(app, "/assets/app.js")
    assert status == 200
    assert b'/api/v2' in javascript
    assert b"fixtures/" not in javascript
    assert chamar(app, "/fixtures/agenda.yaml")[0] == 404


def test_consultas_nao_consomem_reembolso_ou_panorama(monkeypatch, hoje, agora):
    from donna.connectors.leitura import Evento
    from donna.gabinete import executar_rotina, responder

    def consulta(pergunta):
        return responder(pergunta, hoje=hoje, agora=agora)

    monkeypatch.setattr("donna.api.responder", consulta)
    eventos = []
    monkeypatch.setattr("donna.gabinete.ler_agenda", lambda _dia: eventos)
    app = Aplicacao()
    assert "Reembolsos" in consulta("o que tenho hoje?")
    assert "Reembolsos" in json.loads(chamar(app, "/api/v2/today")[1])["texto"]
    assert "Reembolsos" in executar_rotina("toque-manha", hoje=hoje, agora=agora)

    eventos.append(Evento("revisao-nova", "Revisão Acme Ltda", hoje, "22:00", ()))
    assert "Revisão Acme Ltda" in json.loads(chamar(app, "/api/v2/today")[1])["texto"]
    assert "Revisão Acme Ltda" in executar_rotina("radar-noturno", hoje=hoje, agora=agora)


def test_status_acompanha_leituras_de_transporte_injetado(monkeypatch):
    from donna.connectors.contrato import LeituraAcompanhada
    from donna.connectors.leitura import ler_agenda

    class AgendaLocal:
        def ler(self, hoje):
            return tuple(ler_agenda(hoje))

    monkeypatch.setenv("DONNA_AGENDA", "on")
    app = Aplicacao(agenda=LeituraAcompanhada(AgendaLocal(), origem="servico"))

    def estado():
        dados = json.loads(chamar(app, "/api/v2/system/integrations")[1])
        return next(item["rotulo"] for item in dados["integrations"] if item["id"] == "agenda")

    assert estado() == "disponivel"
    assert chamar(app, "/api/v2/today")[0] == 200
    assert estado() == "testada_no_servico"
    assert chamar(app, "/api/v2/today")[0] == 200
    assert estado() == "verificada_por_leitura"
    monkeypatch.setenv("DONNA_AGENDA", "off")
    assert estado() == "disponivel"


def test_acao_de_execucao_cancelada_retorna_conflito():
    app = Aplicacao()
    run = app.demo.criar_run()
    assert chamar(app, f"/api/v2/runs/{run['id']}/cancel", metodo="POST")[0] == 200
    status, dados = chamar(app, f"/api/v2/actions/{run['action']}/approve", metodo="POST")
    assert status == 409
    assert not json.loads(dados)["alterada"]
