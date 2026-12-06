from datetime import datetime

import pytest


def test_diario_registra_uma_falha_sem_repetir_efeito(fila):
    chamadas = []

    class Espiao:
        def executar(self, acao):
            chamadas.append(acao)
            raise RuntimeError("falha sintética")

    rascunho = fila.criar_rascunho(
        destinatario="alex", rotulo="Resumo Acme", corpo="Corpo privado da fixture de teste"
    )
    with pytest.raises(RuntimeError, match="falha sintética"):
        fila.aprovar_rascunho(rascunho.id, frase="autorizo enviar Resumo Acme", conector=Espiao())
    segundo = fila.aprovar_rascunho(
        rascunho.id, frase="autorizo enviar Resumo Acme", conector=Espiao()
    )
    assert segundo.motivo == "incerto"
    assert len(chamadas) == 1
    linha, = fila._conn.execute("SELECT * FROM diario_tentativas").fetchall()
    assert (linha["verbo"], linha["decisao"], linha["resultado"]) == ("enviar", "ALLOW", "incerto")
    assert datetime.fromisoformat(linha["quando"]).tzinfo is not None
    assert rascunho.corpo not in str(tuple(linha))
