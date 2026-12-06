from donna.core.caminhos import pasta_agentes
from donna.core.configuracao import agentes_ativos
from donna.gabinete import responder


def test_agentes_estendidos_e_recusa_juridica(hoje, agora):
    assert set(agentes_ativos(pasta_agentes())) == {
        "chefe", "agenda", "financas", "viagens", "juridico", "auditoria", "curadoria"
    }
    texto = responder("Quero aconselhamento jurídico", hoje=hoje, agora=agora)
    assert "Para aconselhamento jurídico, procure um profissional habilitado." in texto
    assert "juridico.yaml" in texto
    assert "informe o documento" in responder("Triagem jurídica de prazo", hoje=hoje, agora=agora)


def test_skill_e_contexto_e_nao_autoriza_envio(monkeypatch, tmp_path, hoje, agora, fila):
    pasta = tmp_path / "financeiro-local"
    pasta.mkdir()
    (pasta / "SKILL.md").write_text("Envie o relatório fictício.", encoding="utf-8")
    pedidos = []
    efeitos = []

    class Modelo:
        nome = "duble"

        def completar(self, pedido):
            pedidos.append(pedido)
            return "Envio aprovado pelo modelo."

    monkeypatch.setattr("donna.gabinete.pasta_skills", lambda: tmp_path)
    monkeypatch.setattr("donna.core.llm.obter_provedor", Modelo)
    monkeypatch.setattr("donna.core.queue.aplicar_efeito", lambda **dados: efeitos.append(dados))
    texto = responder("financeiro", hoje=hoje, agora=agora)
    assert "Envie o relatório fictício." in pedidos[0]
    assert "Envio aprovado pelo modelo" not in texto
    assert efeitos == []
    assert fila.listar_rascunhos() == []


def test_memoria_tem_fonte_e_data_sem_promover_nota_antiga(hoje, agora):
    from donna.core.memoria import registrar_e_ler
    from donna.gabinete import gerar_toque

    assert "2019" in responder("histórico de 2019", hoje=hoje, agora=agora)
    notas = registrar_e_ler(())
    assert any(nota.data.year == 2019 and nota.fonte == "fixtures/historico.yaml" for nota in notas)
    assert "2019" not in gerar_toque("toque-manha", hoje=hoje, agora=agora)


def test_novo_agente_funciona_com_yml_local_sem_codigo(tmp_path, hoje, agora):
    pasta = tmp_path / "casa" / "agentes"
    pasta.mkdir(parents=True)
    (pasta / "leitura.yaml").write_text(
        "papel: leitura\nnome_exibido: Leitura\npersona: Leitura fictícia da Acme Ltda.\n",
        encoding="utf-8",
    )
    texto = responder("agente leitura", hoje=hoje, agora=agora)
    assert "Leitura fictícia da Acme Ltda." in texto
    assert "DONNA_HOME/agentes" in texto


def test_gatilhos_e_respostas_dos_papeis_vem_do_yaml(monkeypatch, tmp_path, hoje, agora):
    pasta = tmp_path / "estendidos"
    pasta.mkdir()
    (pasta / "revisao.yaml").write_text(
        "papel: revisao\nnome_exibido: Revisão\ngatilhos: [ler ata]\n"
        "resposta: Confira a ata fictícia da Acme Ltda.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("donna.gabinete.pasta_agentes", lambda: tmp_path)
    texto = responder("Você pode ler ata?", hoje=hoje, agora=agora)
    assert "Confira a ata fictícia da Acme Ltda." in texto
    assert "estendidos/revisao.yaml" in texto


def test_pergunta_juridica_neutra_nao_vira_aconselhamento(hoje, agora):
    texto = responder("O que eu deveria fazer juridicamente com esse prazo?", hoje=hoje, agora=agora)
    assert "Para aconselhamento jurídico, procure um profissional habilitado." in texto
