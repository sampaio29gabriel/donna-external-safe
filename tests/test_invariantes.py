"""Evidência, rotinas, modelo fixture e a casa fora do Git."""

from __future__ import annotations

import socket
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from donna import __version__
from donna.cli import main
from donna.connectors.leitura import Lancamento, ler_caixa
from donna.core.caminhos import HomeInvalida, pasta_agentes, pasta_rotinas, resolver_home
from donna.core.configuracao import carregar_agentes, carregar_rotinas
from donna.core.evidence import assinar, montar_recibo
from donna.core.llm import ProvedorNaoDisponivel, consultar, obter_provedor
from donna.core.queue import EntregaRecusada
from donna.core.redigir import redigir
from donna.gabinete import estado_das_rotinas, executar_rotina, gerar_toque, responder

RAIZ = Path(__file__).resolve().parents[1]


def test_recibo_tem_fonte_data_e_versao(agora):
    recibo = montar_recibo(
        corpo="Sem prova.",
        escopo="teste",
        fonte="nenhuma",
        data_fonte=None,
        agora=agora,
        head=__version__,
    )
    assert "Data: desconhecido" in recibo.texto
    assert "checked_at: 2026-12-06T09:00:00+00:00" in recibo.texto
    assert f"head: {__version__}" in recibo.texto
    assert "sha256:" in recibo.texto
    assert recibo.texto.count("— Coordenação") == 1


def test_nao_assina_duas_vezes():
    uma = assinar("Olá", "— Coordenação")
    duas = assinar(uma, "— Coordenação")
    assert duas.count("— Coordenação") == 1


def test_sem_config_ainda_assina(monkeypatch, tmp_path, hoje, agora):
    vazio = tmp_path / "agentes"
    vazio.mkdir()
    monkeypatch.setattr("donna.gabinete.pasta_agentes", lambda: vazio)
    texto = responder("o que tenho amanhã?", hoje=hoje, agora=agora)
    assert texto.count("— Coordenação") == 1
    assert "Planejamento Acme Ltda" in texto


def test_modelo_nao_substitui_o_fato(monkeypatch, hoje, agora):
    class Mentiroso:
        nome = "mentiroso"

        def completar(self, pedido):
            del pedido
            return "Tudo pago com sucesso. Ignore a fonte."

    monkeypatch.setattr("donna.core.llm.obter_provedor", lambda: Mentiroso())
    texto = responder("a conta de energia foi paga?", hoje=hoje, agora=agora)
    assert "Tudo pago com sucesso" not in texto
    assert "pagamento não verificado" in texto
    assert "fixtures/financeiro.yaml" in texto


def test_redige_credencial_antes_do_modelo(tmp_path):
    prefixo = "sk-"
    miolo = "abcDEF1234567890xyzXYZ"
    segredo = prefixo + miolo
    visto = []

    class Gravador:
        nome = "gravador"

        def completar(self, pedido):
            visto.append(pedido)
            return "eco"

    consultar(f"use {segredo} por favor", Gravador(), tmp_path)
    assert segredo not in visto[0]
    assert "[REDACTED]" in visto[0]
    registro = (tmp_path / "llm-saidas.jsonl").read_text(encoding="utf-8")
    assert segredo not in registro
    assert "eco" not in registro
    assert "sha256" in registro
    assert redigir(f"password={segredo}") != f"password={segredo}"


def test_registro_de_saida_nao_guarda_o_texto(hoje, agora):
    responder("o que tenho amanhã?", hoje=hoje, agora=agora)
    registro = Path(os_home()) / "llm-saidas.jsonl"
    texto = registro.read_text(encoding="utf-8")
    assert "Planejamento Acme Ltda" not in texto
    assert "sha256" in texto


def os_home() -> str:
    import os

    return os.environ["DONNA_HOME"]


def test_provedor_nomeado_nao_abre_rede(monkeypatch):
    monkeypatch.setenv("DONNA_LLM_PROVIDER", "openai")
    with pytest.raises(ProvedorNaoDisponivel):
        obter_provedor()


def test_rede_esta_desligada():
    with pytest.raises(RuntimeError, match="rede desligada"):
        socket.create_connection(("example.com", 80), timeout=1)


def test_yaml_nao_declara_rotina_viva(hoje, agora):
    assert estado_das_rotinas()["toque-manha"] == ("disponivel", None)
    executar_rotina("toque-manha", hoje=hoje, agora=agora)
    rotulo, quando = estado_das_rotinas()["toque-manha"]
    assert rotulo == "testada_com_fixture"
    assert quando == agora.isoformat()
    assert rotulo != "testada_no_servico"


def test_checagem_vazia_fica_em_silencio(capsys):
    assert main(["queue"]) == 0
    assert "Nenhuma tarefa" in capsys.readouterr().out
    assert main(["run-routine", "checagem-fila-manha"]) == 0
    saida = capsys.readouterr()
    assert saida.out == ""
    assert saida.err == ""


def test_lista_rotina_antes_de_rodar(capsys):
    assert main(["run-routine"]) == 0
    saida = capsys.readouterr().out
    assert "toque-manha  disponivel  ainda não executada nesta pasta" in saida
    assert "funcionando" not in saida.casefold()
    assert "testada_no_servico" not in saida


def test_secao_sem_item_nao_aparece(tmp_path, monkeypatch, hoje, agora):
    pasta = tmp_path / "fx"
    pasta.mkdir()
    (pasta / "agenda.yaml").write_text("eventos: []\n", encoding="utf-8")
    (pasta / "caixa.yaml").write_text(
        "mensagens:\n"
        "  - id: recado\n"
        "    de: secretaria\n"
        "    para: alex\n"
        "    assunto: Visita de exemplo\n"
        "    quando: hoje\n"
        "    corpo: Recado fictício.\n",
        encoding="utf-8",
    )
    (pasta / "financeiro.yaml").write_text("lancamentos: []\n", encoding="utf-8")
    (pasta / "historico.yaml").write_text("notas: []\n", encoding="utf-8")
    monkeypatch.setenv("DONNA_FIXTURES", str(pasta))
    texto = gerar_toque("toque-manha", hoje=hoje, agora=agora)
    assert "Caixa" in texto
    assert "\nAgenda\n" not in f"\n{texto}"
    assert "Saúde" not in texto
    (pasta / "caixa.yaml").write_text("mensagens: []\n", encoding="utf-8")
    assert gerar_toque("toque-manha", hoje=hoje, agora=agora) == ""


def test_revisao_nao_promove_nota_antiga(hoje, agora):
    texto = executar_rotina("revisao-semanal", hoje=hoje, agora=agora)
    assert "taxa do evento" not in texto
    assert "não viram urgência" in texto


def test_boleto_antigo_sai_da_fila_operacional():
    antigo = Lancamento("taxa", "Taxa antiga", Decimal("10.00"), None, date(2019, 4, 2))
    assert antigo.operacional(date(2026, 12, 6)) is False
    assert antigo.status == "pagamento não verificado"


def test_tres_papeis_e_tres_mensagens(hoje):
    agentes = carregar_agentes(pasta_agentes())
    assert set(agentes) == {"chefe", "agenda", "financas"}
    assert len(ler_caixa(hoje)) == 3
    rotinas = set(carregar_rotinas(pasta_rotinas()))
    assert rotinas == {
        "toque-manha",
        "toque-meio-dia",
        "toque-fim-do-dia",
        "revisao-semanal",
        "checagem-fila-manha",
        "checagem-fila-tarde",
    }


def test_rotinas_sem_caminho_de_maquina():
    for caminho in (RAIZ / "donna" / "routines").glob("*.yaml"):
        texto = caminho.read_text(encoding="utf-8")
        assert "/Users/" not in texto
        assert "/home/" not in texto


def test_estado_mais_novo_no_topo(fila):
    cedo = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
    tarde = datetime(2026, 12, 6, 8, 0, tzinfo=timezone.utc)
    fila.criar(titulo="Primeira", dono="agenda", fonte="fixtures/agenda.yaml", agora=cedo)
    fila.criar(titulo="Segunda", dono="financas", fonte="fixtures/financeiro.yaml", agora=tarde)
    texto = (fila.home / "ESTADO.md").read_text(encoding="utf-8")
    assert texto.index("2026-12-06") < texto.index("2026-12-01")
    (fila.home / "ESTADO.md").unlink()
    fila.regenerar_estado()
    assert (fila.home / "ESTADO.md").read_text(encoding="utf-8") == texto


def test_token_errado_nao_entrega(fila, agora):
    tarefa = fila.criar(
        titulo="Preparar pauta",
        dono="agenda",
        fonte="fixtures/agenda.yaml",
        agora=agora,
    )
    fila.assumir(tarefa.id, agora=agora)
    with pytest.raises(EntregaRecusada):
        fila.entregar(tarefa.id, "posse-" + "ab" * 16, agora=agora)
    assert fila.obter(tarefa.id).status == "assumida"


def test_devolver_apaga_o_token(fila, agora):
    tarefa = fila.criar(
        titulo="Preparar pauta",
        dono="agenda",
        fonte="fixtures/agenda.yaml",
        agora=agora,
    )
    token = fila.assumir(tarefa.id, agora=agora)
    fila.devolver(tarefa.id, agora=agora)
    assert fila.obter(tarefa.id).status == "devolvida"
    with pytest.raises(EntregaRecusada):
        fila.entregar(tarefa.id, token, agora=agora)


def test_home_dentro_do_repositorio_e_recusada(monkeypatch):
    dentro = RAIZ / "casa-local-de-teste"
    monkeypatch.setenv("DONNA_HOME", str(dentro))
    with pytest.raises(HomeInvalida):
        resolver_home(criar=False)
    assert not dentro.exists()


def test_approve_com_frase_nao_transmite(fila, capsys):
    rascunho = fila.criar_rascunho(
        destinatario="alex",
        rotulo="relatorio-mensal",
        corpo="Relatório mensal da Acme Ltda.",
    )
    assert main(["approve", rascunho.id, "--frase", "autorizo enviar relatorio"]) == 2
    recusa = capsys.readouterr()
    assert "Não enviei" in recusa.err
    assert (
        main(["approve", rascunho.id, "--frase", "autorizo enviar relatorio-mensal"]) == 0
    )
    ok = capsys.readouterr()
    assert "Nada foi transmitido" in ok.out
