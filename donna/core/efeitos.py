"""Único caminho de efeito externo.

O conector só é chamado se o portão devolver ALLOW e o ledger aceitar.
"""

from __future__ import annotations

import hashlib

from donna.core.ledger import LedgerIdempotencia, ResultadoExecucao
from donna.core.policy import Acao, Grant, decidir


def chave_da_acao(acao: Acao) -> str:
    bruto = f"{acao.verbo}\n{acao.rotulo}".encode("utf-8")
    return hashlib.sha256(bruto).hexdigest()


def aplicar_efeito(
    *,
    risco: str,
    autonomia: str,
    acao: Acao,
    conector,
    ledger: LedgerIdempotencia,
    frase: str | None = None,
    grant: Grant | None = None,
    capacidade: str | None = None,
    provedor_saudavel: bool | None = None,
    leitura_verificada: bool | None = None,
    referencia: str | None = None,
    consultar_legado: bool = False,
) -> ResultadoExecucao:
    decisao = decidir(
        risco=risco,
        autonomia=autonomia,
        acao=acao,
        frase=frase,
        grant=grant,
        capacidade=capacidade,
        provedor_saudavel=provedor_saudavel,
        leitura_verificada=leitura_verificada,
    )

    def _chamar() -> object:
        return conector.executar(acao)

    chave_antiga = chave_da_acao(acao)
    chave = hashlib.sha256(referencia.encode("utf-8")).hexdigest() if referencia else chave_antiga
    return ledger.executar(
        decisao,
        chave,
        _chamar,
        verbo=acao.verbo,
        chave_legada=chave_antiga if consultar_legado and chave != chave_antiga else None,
    )
