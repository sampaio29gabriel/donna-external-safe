import pytest

from donna.core.efeitos import chave_da_acao
from donna.core.ledger import LedgerIdempotencia
from donna.core.policy import VERBOS_IRREVERSIVEIS, Acao, decidir
from donna.core.queue import FilaErro


@pytest.mark.parametrize("verbo", VERBOS_IRREVERSIVEIS)
@pytest.mark.parametrize("risco", ["R0", "R1", "R2"])
def test_portao_reserva_verbos_irreversiveis_para_r3(verbo, risco):
    acao = Acao(verbo.upper(), "Revisão Acme")
    assert decidir(risco=risco, autonomia="A5", acao=acao) == "DENY"
    frase = f"autorizo {verbo} Revisão Acme"
    assert decidir(risco=risco, autonomia="A5", acao=acao, frase=frase) == "DENY"


def test_apagar_exige_frase_inteira_e_rotulo_identificavel():
    acao = Acao("apagar", "Rascunho Acme")
    assert decidir(risco="R3", autonomia="A2", acao=acao, frase="autorizo apagar Rascunho") == "HUMAN_GATE"
    assert decidir(risco="R3", autonomia="A2", acao=acao, frase=" AUTORIZO APAGAR  Rascunho Acme ") == "ALLOW"
    assert decidir(risco="R3", autonomia="A2", acao=Acao("apagar", " "), frase="autorizo apagar") == "DENY"


def test_fila_recusa_rascunho_sem_rotulo(fila):
    with pytest.raises(FilaErro, match="rótulo"):
        fila.criar_rascunho(destinatario="alex", rotulo="   ", corpo="Resumo fictício.")
    assert fila.listar_rascunhos() == []


class ConectorLocal:
    def __init__(self):
        self.chamadas = []

    def executar(self, acao):
        self.chamadas.append(acao)


def test_idempotencia_se_aplica_ao_id_do_rascunho(fila):
    conector = ConectorLocal()
    for corpo in ("Primeiro resumo fictício.", "Segundo resumo fictício."):
        rascunho = fila.criar_rascunho(destinatario="alex", rotulo="Resumo Acme", corpo=corpo)
        dados = {"frase": "autorizo enviar Resumo Acme", "conector": conector}
        assert fila.aprovar_rascunho(rascunho.id, **dados).executou
        assert not fila.aprovar_rascunho(rascunho.id, **dados).executou
    assert len(conector.chamadas) == 2


def test_rascunho_legado_com_efeito_incerto_precisa_reconciliacao(fila):
    dados = {"destinatario": "alex", "rotulo": "Resumo Acme", "corpo": "Resumo fictício."}
    rascunho = fila.criar_rascunho(**dados)
    fila._conn.execute("UPDATE rascunhos SET chave_por_id = 0 WHERE id = ?", (rascunho.id,))
    fila._conn.commit()
    ledger = LedgerIdempotencia(fila._conn)
    ledger.registrar(chave_da_acao(Acao("enviar", "Resumo Acme")), "incerto")
    conector = ConectorLocal()
    aprovacao = {"frase": "autorizo enviar Resumo Acme", "conector": conector}
    assert fila.aprovar_rascunho(rascunho.id, **aprovacao).motivo == "conflito_legado"
    assert not conector.chamadas
    novo = fila.criar_rascunho(**dados)
    assert fila.aprovar_rascunho(novo.id, **aprovacao).executou


def test_cli_lista_rascunhos_sem_expor_corpo(fila, capsys):
    from donna.cli import main

    rascunho = fila.criar_rascunho(
        destinatario="alex", rotulo="Resumo Acme", corpo="Corpo fictício reservado"
    )
    assert main(["queue", "rascunhos"]) == 0
    assert capsys.readouterr().out == f"{rascunho.id}  enviar  rascunho\n"


def test_rascunho_recupera_estado_se_lancamento_ja_foi_concluido(fila, monkeypatch):
    rascunho = fila.criar_rascunho(destinatario="alex", rotulo="Resumo Acme", corpo="Resumo.")
    conector = ConectorLocal()
    dados = {"frase": "autorizo enviar Resumo Acme", "conector": conector}
    with monkeypatch.context() as interrompido:
        def falhar_ao_gravar_estado(*args):
            raise OSError("Falha simulada de gravação.")

        interrompido.setattr(fila, "_decisao", falhar_ao_gravar_estado)
        with pytest.raises(OSError):
            fila.aprovar_rascunho(rascunho.id, **dados)

    assert fila.obter_rascunho(rascunho.id).status == "rascunho"
    assert fila.aprovar_rascunho(rascunho.id, **dados).motivo == "ja_satisfeito"
    assert fila.obter_rascunho(rascunho.id).status == "aprovada"
    assert len(conector.chamadas) == 1
