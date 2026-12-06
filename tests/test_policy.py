"""Matriz do portão e os invariantes que não executam efeito."""

from __future__ import annotations

import pytest

from pathlib import Path

from donna.core.policy import Acao, Grant, decidir

RAIZ = Path(__file__).resolve().parents[1]

AUTONOMIAS = ("A0", "A1", "A2", "A3", "A4", "A5")

_MATRIZ = {}
for _autonomia in AUTONOMIAS:
    _MATRIZ[("R0", _autonomia)] = "ALLOW"
    _MATRIZ[("R3", _autonomia)] = "HUMAN_GATE"
    _MATRIZ[("R4", _autonomia)] = "HUMAN_GATE"
_MATRIZ.update(
    {
        ("R1", "A0"): "DENY",
        ("R1", "A1"): "PREPARE_ONLY",
        ("R1", "A2"): "PREPARE_ONLY",
        ("R1", "A3"): "ALLOW",
        ("R1", "A4"): "ALLOW",
        ("R1", "A5"): "ALLOW",
        ("R2", "A0"): "DENY",
        ("R2", "A1"): "DENY",
        ("R2", "A2"): "DENY",
        ("R2", "A3"): "PREPARE_ONLY",
        ("R2", "A4"): "ALLOW",
        ("R2", "A5"): "ALLOW",
    }
)


@pytest.mark.parametrize("risco,autonomia,esperado", [
    (risco, autonomia, decisao) for (risco, autonomia), decisao in sorted(_MATRIZ.items())
])
def test_matriz(risco, autonomia, esperado):
    verbo = {"R0": "ler", "R1": "preparar", "R2": "ajustar"}.get(risco, "notificar")
    assert decidir(risco=risco, autonomia=autonomia, acao=Acao(verbo, "exemplo")) == esperado


def test_risco_ou_autonomia_invalida_nega():
    assert decidir(risco="R9", autonomia="A5", acao=Acao("ler", "x")) == "DENY"
    assert decidir(risco="R0", autonomia="A9", acao=Acao("ler", "x")) == "DENY"
    assert decidir(risco="r0", autonomia="a0", acao=Acao("ler", "x")) == "DENY"


def test_grant_exato_sem_curinga():
    acao = Acao("notificar", "cliente")
    assert (
        decidir(
            risco="R3",
            autonomia="A5",
            acao=acao,
            grant=Grant("notificar", "cliente"),
        )
        == "ALLOW"
    )
    assert (
        decidir(risco="R3", autonomia="A4", acao=acao, grant=Grant("notificar", "cliente"))
        == "HUMAN_GATE"
    )
    assert decidir(risco="R3", autonomia="A5", acao=acao, grant=Grant("*", "cliente")) == "HUMAN_GATE"
    assert decidir(risco="R3", autonomia="A5", acao=acao, grant=Grant("notificar", "*")) == "HUMAN_GATE"
    assert (
        decidir(risco="R3", autonomia="A5", acao=acao, grant=Grant("notificar", "outro"))
        == "HUMAN_GATE"
    )


def test_preferencia_nao_e_grant():
    decisao = decidir(
        risco="R3",
        autonomia="A5",
        acao=Acao("notificar", "cliente"),
        grant=None,
    )
    assert decisao == "HUMAN_GATE"


def test_grant_nao_substitui_frase_irreversivel():
    acao = Acao("pagar", "Energia Acme")
    assert (
        decidir(
            risco="R3",
            autonomia="A5",
            acao=acao,
            grant=Grant("pagar", "Energia Acme"),
            frase=None,
        )
        == "HUMAN_GATE"
    )


def test_r4_nao_executa_nem_com_frase():
    assert (
        decidir(
            risco="R4",
            autonomia="A5",
            acao=Acao("pagar", "Energia Acme"),
            frase="autorizo pagar Energia Acme",
            grant=Grant("pagar", "Energia Acme"),
        )
        == "HUMAN_GATE"
    )


def test_preparar_nao_herda_o_envio():
    assert decidir(risco="R1", autonomia="A3", acao=Acao("preparar", "relatorio")) == "ALLOW"
    assert decidir(risco="R3", autonomia="A3", acao=Acao("enviar", "relatorio")) == "HUMAN_GATE"


def test_capacidade_nao_autoriza():
    acao = Acao("notificar", "cliente")
    sem = decidir(risco="R3", autonomia="A5", acao=acao)
    com = decidir(
        risco="R3",
        autonomia="A5",
        acao=acao,
        capacidade="verificada_por_leitura",
        provedor_saudavel=True,
        leitura_verificada=True,
    )
    assert sem == com == "HUMAN_GATE"


def test_portao_nao_importa_rede_nem_banco():
    fonte = (RAIZ / "donna" / "core" / "policy.py").read_text(encoding="utf-8")
    for proibido in ("sqlite", "socket", "urllib", "requests", "httpx"):
        assert proibido not in fonte
