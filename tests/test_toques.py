from datetime import timedelta

import pytest

from donna.connectors.leitura import Evento
from donna.gabinete import gerar_toque


@pytest.mark.parametrize(("rotina", "hora", "presentes"), [
    ("toque-manha", 8, {"Reunião cedo", "Reunião tarde", "Planejamento Acme Ltda"}),
    ("toque-meio-dia", 12, {"Reunião tarde"}),
    ("toque-fim-do-dia", 18, {"Reunião cedo", "Reunião tarde"}),
])
def test_toque_filtra_agenda_pelo_horario(monkeypatch, hoje, agora, rotina, hora, presentes):
    eventos = [
        Evento("cedo", "Reunião cedo", hoje, "09:00", ("Alex Exemplo",)),
        Evento("tarde", "Reunião tarde", hoje, "15:00", ("Alex Exemplo",)),
        Evento("amanha", "Planejamento Acme Ltda", hoje + timedelta(days=1), "10:00", ()),
    ]
    monkeypatch.setattr("donna.gabinete.ler_agenda", lambda _dia: eventos)
    texto = gerar_toque(rotina, hoje=hoje, agora=agora.replace(hour=hora))
    assert {evento.titulo for evento in eventos if evento.titulo in texto} == presentes
    assert "2019" not in texto


def test_reembolso_so_aparece_quando_ha_elo_novo(hoje, agora):
    primeira = gerar_toque("toque-manha", hoje=hoje, agora=agora)
    assert "Reembolsos" in primeira
    assert "nota nota-caderno" in primeira
    assert "pagamento não verificado" in primeira
    assert "fixtures/financeiro.yaml" in primeira
    assert "Reembolsos" not in gerar_toque("toque-manha", hoje=hoje, agora=agora)


def test_fim_do_dia_mostra_apenas_itens_que_ficaram(monkeypatch, hoje, agora):
    eventos = [
        Evento("concluido", "Reunião concluída", hoje, "09:00", (), concluido=True),
        Evento("pendente", "Revisão pendente", hoje, "10:00", ()),
    ]
    monkeypatch.setattr("donna.gabinete.ler_agenda", lambda _dia: eventos)
    texto = gerar_toque("toque-fim-do-dia", hoje=hoje, agora=agora.replace(hour=18))
    assert "Revisão pendente" in texto and "Reunião concluída" not in texto


def test_reembolso_permanece_novo_se_o_toque_falhar(monkeypatch, hoje, agora):
    with monkeypatch.context() as isolado:
        isolado.setenv("DONNA_LLM_PROVIDER", "openai")
        from donna.core.llm import ProvedorNaoDisponivel

        with pytest.raises(ProvedorNaoDisponivel):
            gerar_toque("toque-manha", hoje=hoje, agora=agora)
    texto = gerar_toque("toque-manha", hoje=hoje, agora=agora)
    assert "nota nota-caderno" in texto
    assert "comprovante fixture-comprovante-pasta" in texto
