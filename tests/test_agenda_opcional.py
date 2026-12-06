from donna.cli import main
from donna.connectors.leitura import ler_agenda
from donna.core.policy import Acao
from donna.gabinete import responder


def test_agenda_desligada_usa_fixture_e_ligada_le_duble(monkeypatch, hoje, agora):
    chamadas = []

    class Agenda:
        rotulo = "testada_com_fixture"

        def ler(self, dia):
            chamadas.append(dia)
            return tuple(ler_agenda(dia))

    monkeypatch.delenv("DONNA_AGENDA", raising=False)
    assert "fixtures/agenda.yaml" in responder("agenda", hoje=hoje, agora=agora, agenda=Agenda())
    assert chamadas == []
    monkeypatch.setenv("DONNA_AGENDA", "on")
    assert "Planejamento Acme Ltda" in responder("agenda", hoje=hoje, agora=agora, agenda=Agenda())
    assert chamadas == [hoje]


def test_agendar_exige_frase_inteira_e_rascunho_local(fila):
    chamadas = []

    class Agenda:
        def executar(self, acao):
            chamadas.append(acao)

    assert main([
        "agenda", "--rotulo", "Planejamento Acme Ltda", "--dia", "2026-12-07", "--hora", "10:00",
    ]) == 0
    rascunho, = fila.listar_rascunhos()
    assert rascunho.status == "rascunho"
    for frase in ("autorizo agendar Planejamento", "autorizo enviar Planejamento Acme Ltda"):
        resultado = fila.aprovar_rascunho(rascunho.id, frase=frase, conector=Agenda())
        assert resultado.motivo == "HUMAN_GATE"
    assert chamadas == []
    resultado = fila.aprovar_rascunho(
        rascunho.id, frase=" AUTORIZO  AGENDAR Planejamento ACME LTDA ", conector=Agenda()
    )
    assert resultado.executou
    assert chamadas == [Acao("agendar", "Planejamento Acme Ltda")]


def test_rascunho_da_fase_um_preserva_o_verbo_ao_abrir_banco_antigo(tmp_path):
    import sqlite3

    from donna.core.queue import Fila

    casa = tmp_path / "legado"
    casa.mkdir()
    banco = sqlite3.connect(casa / "fila.sqlite")
    with banco:
        banco.execute("""
            CREATE TABLE rascunhos (
                id TEXT PRIMARY KEY, destinatario TEXT NOT NULL, rotulo TEXT NOT NULL,
                corpo TEXT NOT NULL, status TEXT NOT NULL, criado_em TEXT NOT NULL
            )
        """)
        banco.execute(
            "INSERT INTO rascunhos VALUES (?, ?, ?, ?, ?, ?)",
            ("legado", "alex", "Resumo Acme", "Texto de exemplo", "rascunho", "2026-12-06"),
        )
    banco.close()

    fila = Fila.abrir(casa)
    try:
        rascunho = fila.obter_rascunho("legado")
        assert rascunho.verbo == "enviar"
        assert rascunho.status == "rascunho"
    finally:
        fila.fechar()
