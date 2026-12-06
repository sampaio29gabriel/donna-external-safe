import pytest

from donna.gabinete import executar_rotina


def test_vigia_informa_falha_da_ultima_rotina(monkeypatch, hoje, agora):
    def falhar(*args, **kwargs):
        raise RuntimeError("erro sintético")

    monkeypatch.setattr("donna.gabinete.gerar_toque", falhar)
    with pytest.raises(RuntimeError, match="erro sintético"):
        executar_rotina("toque-manha", hoje=hoje, agora=agora)
    assert executar_rotina("vigia-de-falha", hoje=hoje, agora=agora) == (
        "Última rotina com erro: toque-manha."
    )


def test_vigia_fica_mudo_apos_rotina_sem_erro(hoje, agora):
    assert executar_rotina("vigia-de-falha", hoje=hoje, agora=agora) == ""
    executar_rotina("toque-manha", hoje=hoje, agora=agora)
    assert executar_rotina("vigia-de-falha", hoje=hoje, agora=agora) == ""


def test_radar_so_fala_quando_a_fixture_muda(monkeypatch, hoje, agora):
    from donna.connectors.leitura import Evento, ler_agenda

    eventos = ler_agenda(hoje)
    monkeypatch.setattr("donna.gabinete.ler_agenda", lambda dia: eventos)
    executar_rotina("toque-manha", hoje=hoje, agora=agora)
    assert executar_rotina("radar-noturno", hoje=hoje, agora=agora) == ""
    eventos.append(Evento("evento-novo", "Revisão Acme Ltda", hoje, "22:00", ("Alex Exemplo",)))
    texto = executar_rotina("radar-noturno", hoje=hoje, agora=agora)
    assert "Revisão Acme Ltda" in texto
    assert "fixtures/agenda.yaml" in texto
    assert "Planejamento Acme Ltda" not in texto
    assert executar_rotina("radar-noturno", hoje=hoje, agora=agora) == ""


def test_manutencao_duas_vezes_registra_uma_decisao(fila, hoje, agora):
    assert executar_rotina("manutencao-diaria", hoje=hoje, agora=agora)
    assert executar_rotina("manutencao-diaria", hoje=hoje, agora=agora.replace(hour=10)) == ""
    estado = (fila.home / "ESTADO.md").read_text(encoding="utf-8")
    assert estado.count("Rotina manutencao-diaria executada localmente") == 1
    assert fila.estado_rotina("manutencao-diaria")[1] == agora.isoformat()


def test_preview_timer_grava_texto_local_sem_criar_processo(tmp_path, monkeypatch):
    from donna.cli import main

    def recusar_processo(*args, **kwargs):
        pytest.fail("A prévia tentou abrir um processo")

    monkeypatch.setattr("subprocess.Popen", recusar_processo)
    assert main(["preview-timer"]) == 0
    texto = (tmp_path / "casa" / "timer-preview.md").read_text(encoding="utf-8")
    assert "~/.donna/" in texto
    assert "donna run-routine toque-manha" in texto
    assert str(tmp_path) not in texto


def test_revisao_segunda_cala_com_diario_vazio(hoje, agora):
    assert executar_rotina("revisao-segunda", hoje=hoje, agora=agora) == ""


def test_revisao_segunda_le_so_o_diario_da_semana_anterior(fila, agora):
    from datetime import timedelta

    from donna.core.ledger import LedgerIdempotencia

    segunda = (agora + timedelta(days=1)).replace(hour=9)
    LedgerIdempotencia(fila._conn)
    for atraso in (0, 2, 20):
        fila._conn.execute(
            "INSERT INTO diario_tentativas (verbo, referencia, decisao, resultado, quando) "
            "VALUES (?, ?, ?, ?, ?)",
            ("enviar", "referencia-ficticia", "ALLOW", "incerto", (segunda - timedelta(days=atraso)).isoformat()),
        )
    fila._conn.commit()
    texto = executar_rotina("revisao-segunda", agora=segunda)
    assert "incerto: 1" in texto
    assert "diário local de tentativas" in texto
    assert "referencia-ficticia" not in texto
