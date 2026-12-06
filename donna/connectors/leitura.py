"""Lê as fixtures fictícias de Alex Exemplo e Acme Ltda."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from donna.core.caminhos import pasta_fixtures
from donna.core.configuracao import ler_yaml

STATUS_NAO_VERIFICADO = "pagamento não verificado"


@dataclass(frozen=True)
class Evento:
    id: str
    titulo: str
    quando: date
    hora: str
    participantes: tuple[str, ...]
    concluido: bool = False


@dataclass(frozen=True)
class Mensagem:
    id: str
    remetente: str
    destinatario: str
    assunto: str
    quando: date
    corpo: str


@dataclass(frozen=True)
class Lancamento:
    id: str
    rotulo: str
    valor: Decimal
    comprovante: str | None
    vencimento: date | None

    def operacional(self, hoje: date) -> bool:
        if self.vencimento is None:
            return False
        return self.vencimento >= hoje

    @property
    def status(self) -> str:
        if not self.comprovante:
            return STATUS_NAO_VERIFICADO
        return "pago"


@dataclass(frozen=True)
class NotaHistorico:
    id: str
    texto: str
    data: date


def formatar_valor(valor: Decimal) -> str:
    quantizado = valor.quantize(Decimal("0.01"))
    sinal = "-" if quantizado < 0 else ""
    absoluto = abs(quantizado)
    inteiro, centavos = f"{absoluto:.2f}".split(".")
    return f"{sinal}{inteiro},{centavos}"


def soma_pago(lancamentos: list[Lancamento]) -> Decimal:
    total = Decimal("0.00")
    for item in lancamentos:
        if item.comprovante and item.status == "pago":
            total += item.valor
    return total.quantize(Decimal("0.01"))


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def resolver_dia(valor, hoje: date) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = _sem_acento(str(valor).strip())
    if texto == "hoje":
        return hoje
    if texto == "amanha":
        return hoje + timedelta(days=1)
    return date.fromisoformat(str(valor)[:10])


def _hora(valor) -> str:
    if isinstance(valor, int):
        raise ValueError('A hora no YAML precisa ir entre aspas, por exemplo "10:00".')
    return str(valor)


def _dinheiro(valor) -> Decimal:
    return Decimal(str(valor)).quantize(Decimal("0.01"))


def _comprovante(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto or texto.casefold() == "null":
        return None
    return texto


def ler_agenda(hoje: date, pasta=None) -> list[Evento]:
    dados = ler_yaml((pasta or pasta_fixtures()) / "agenda.yaml")
    eventos = []
    for item in dados.get("eventos") or []:
        eventos.append(
            Evento(
                id=str(item["id"]),
                titulo=str(item["titulo"]),
                quando=resolver_dia(item["quando"], hoje),
                hora=_hora(item["hora"]),
                participantes=tuple(str(nome) for nome in (item.get("participantes") or [])),
                concluido=item.get("concluido") is True,
            )
        )
    return eventos


def ler_caixa(hoje: date, pasta=None) -> list[Mensagem]:
    dados = ler_yaml((pasta or pasta_fixtures()) / "caixa.yaml")
    mensagens = []
    for item in dados.get("mensagens") or []:
        mensagens.append(
            Mensagem(
                id=str(item["id"]),
                remetente=str(item["de"]),
                destinatario=str(item["para"]),
                assunto=str(item["assunto"]),
                quando=resolver_dia(item["quando"], hoje),
                corpo=str(item.get("corpo") or "").strip(),
            )
        )
    return mensagens


def ler_financeiro(hoje: date, pasta=None) -> list[Lancamento]:
    dados = ler_yaml((pasta or pasta_fixtures()) / "financeiro.yaml")
    lancamentos = []
    for item in dados.get("lancamentos") or []:
        vencimento = item.get("vencimento")
        lancamentos.append(
            Lancamento(
                id=str(item["id"]),
                rotulo=str(item["rotulo"]),
                valor=_dinheiro(item["valor"]),
                comprovante=_comprovante(item.get("comprovante")),
                vencimento=None if vencimento is None else resolver_dia(vencimento, hoje),
            )
        )
    return lancamentos


def ler_historico(pasta=None) -> list[NotaHistorico]:
    dados = ler_yaml((pasta or pasta_fixtures()) / "historico.yaml")
    notas = []
    for item in dados.get("notas") or []:
        notas.append(
            NotaHistorico(
                id=str(item["id"]),
                texto=str(item["texto"]).strip(),
                data=resolver_dia(item["data"], date(2019, 1, 1)),
            )
        )
    return notas


def ler_reembolsos() -> dict[str, str]:
    caminho = pasta_fixtures() / "financeiro.yaml"
    if not caminho.is_file():
        return {}
    reembolsos = ler_yaml(caminho).get("reembolsos") or []
    fatos = {}
    for cadeia in reembolsos:
        status = "pago" if cadeia.get("comprovante") else STATUS_NAO_VERIFICADO
        valor = formatar_valor(_dinheiro(cadeia["valor"]))
        for tipo in ("plano", "nota", "comprovante"):
            elo = cadeia.get(tipo)
            if elo:
                chave = f"{cadeia['id']}:{tipo}:{elo}"
                fatos[chave] = f"- {cadeia['rotulo']}: {tipo} {elo} — {valor} — {status}."
    return fatos
