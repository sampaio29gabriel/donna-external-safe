"""Recibo com escopo, fonte, data, versão e sha256.

O texto exibido é o que o código apurou nas fixtures. O modelo não é a prova.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

ASSINATURA_PADRAO = "— Coordenação"


@dataclass(frozen=True)
class Recibo:
    corpo: str
    escopo: str
    fonte: str
    data: str
    checked_at: str
    head: str
    sha256: str
    texto: str


def assinar(texto: str, assinatura: str) -> str:
    corpo = texto.rstrip()
    linhas = [linha.strip() for linha in corpo.splitlines() if linha.strip()]
    if linhas and linhas[-1] == assinatura:
        return corpo + "\n"
    return corpo + "\n\n" + assinatura + "\n"


def _canonico(dados: dict) -> str:
    return json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def montar_recibo(
    *,
    corpo: str,
    escopo: str,
    fonte: str,
    data_fonte: str | None,
    agora: datetime,
    head: str,
    assinatura: str = ASSINATURA_PADRAO,
) -> Recibo:
    if agora.tzinfo is None:
        raise ValueError("checked_at precisa de fuso")
    data = data_fonte.strip() if data_fonte and str(data_fonte).strip() else "desconhecido"
    corpo_limpo = corpo.strip()
    checked_at = agora.isoformat(timespec="seconds")
    payload = {
        "checked_at": checked_at,
        "head": head,
        "escopo": escopo,
        "fonte": fonte,
        "data": data,
        "corpo": corpo_limpo,
    }
    digest = hashlib.sha256(_canonico(payload).encode("utf-8")).hexdigest()
    bloco = (
        f"{corpo_limpo}\n\n"
        f"Escopo: {escopo}\n"
        f"Fonte: {fonte}\n"
        f"Data: {data}\n"
        f"checked_at: {checked_at}\n"
        f"head: {head}\n"
        f"sha256: {digest}\n"
    )
    return Recibo(
        corpo=corpo_limpo,
        escopo=escopo,
        fonte=fonte,
        data=data,
        checked_at=checked_at,
        head=head,
        sha256=digest,
        texto=assinar(bloco, assinatura),
    )
