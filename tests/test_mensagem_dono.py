from donna.cli import main
from donna.core.policy import Acao


def test_mensagem_dono_fica_rascunho_sem_opt_in(fila):
    chamadas = []

    class Espiao:
        def executar(self, acao):
            chamadas.append(acao)

    assert main(["mensagem-dono", "--rotulo", "Resumo Acme", "--texto", "Resumo sintético."]) == 0
    rascunho, = fila.listar_rascunhos()
    autorizar = "autorizo enviar Resumo Acme"
    assert fila.aprovar_rascunho(rascunho.id, frase=autorizar, conector=Espiao()).motivo == "sem_opt_in"
    assert chamadas == []
    (fila.home / "mensagem-dono.opt-in").write_text("on\n", encoding="utf-8")
    assert not fila.aprovar_rascunho(rascunho.id, frase="autorizo enviar Resumo", conector=Espiao()).executou
    assert chamadas == []
    assert fila.aprovar_rascunho(rascunho.id, frase=autorizar, conector=Espiao()).executou
    assert chamadas == [Acao("enviar", "Resumo Acme")]
