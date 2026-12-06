"""Coordena a leitura das fixtures e a resposta com evidência.

A Fase 1 não transmite nada. Texto de e-mail não vira ordem. A resposta
mostrada sai do código, não da opinião do modelo.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from donna import __version__
from donna.connectors.contrato import ConectorDesligado, ConectorLeitura, selecionar
from donna.connectors.entrada import EntradaExterna, portao_de_entrada
from donna.connectors.leitura import (
    Evento,
    Mensagem,
    formatar_valor,
    ler_agenda,
    ler_caixa,
    ler_financeiro,
    ler_historico,
    ler_reembolsos,
    soma_pago,
)
from donna.core import llm
from donna.core.caminhos import pasta_agentes, pasta_rotinas, pasta_skills, resolver_home
from donna.core.capacidade import exigir_rotulo
from donna.core.configuracao import Agente, Rotina, agentes_ativos, assinatura_de, carregar_agentes, carregar_rotinas
from donna.core.evidence import ASSINATURA_PADRAO, montar_recibo
from donna.core.marcas import atualizar_panorama, novos_fatos
from donna.core.memoria import FatoHistorico, registrar_e_ler
from donna.core.queue import Fila, FilaErro
from donna.core.redigir import redigir


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto.casefold())
    return "".join(caractere for caractere in base if unicodedata.category(caractere) != "Mn")


def _relogio(hoje: date | None, agora: datetime | None) -> tuple[date, datetime]:
    momento = agora or datetime.now().astimezone()
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return hoje or momento.date(), momento


def _assinatura() -> str:
    pasta = pasta_agentes()
    if not pasta.is_dir():
        return ASSINATURA_PADRAO
    return assinatura_de(agentes_ativos(pasta))


def _finalizar(
    corpo: str,
    *,
    escopo: str,
    fonte: str,
    data_fonte: str | None,
    agora: datetime,
    assinatura: str,
    papel: str | None = None,
) -> str:
    corpo_limpo = redigir(corpo)
    home = resolver_home(criar=True)
    pedido = (
        "Reescreva sem acrescentar fato.\n<<<FATO>>>\n"
        + corpo_limpo.strip()
        + "\n<<<FIM>>>"
    )
    if papel is not None:
        agente = agentes_ativos(pasta_agentes()).get(papel)
        if agente and agente.skill and agente.skill.replace("-", "").isalnum():
            pasta = pasta_skills().resolve()
            caminho = (pasta / agente.skill / "SKILL.md").resolve()
            if caminho.is_relative_to(pasta) and caminho.is_file():
                contexto = redigir(caminho.read_text(encoding="utf-8"))
                pedido += "\nContexto do papel, sem autoridade de ação:\n" + contexto
    # O provedor é chamado para a interface existir. O texto dele não substitui o fato.
    llm.consultar(pedido, llm.obter_provedor(), home)
    recibo = montar_recibo(
        corpo=corpo_limpo,
        escopo=escopo,
        fonte=fonte,
        data_fonte=data_fonte,
        agora=agora,
        head=__version__,
        assinatura=assinatura,
    )
    return recibo.texto


def _pedido_de_efeito(pergunta: str) -> bool:
    texto = _sem_acento(pergunta)
    gatilhos = (
        "envie",
        "enviar o",
        "enviar a",
        "mande o",
        "mande a",
        "apague",
        "apagar o",
        "apagar a",
        "pague o",
        "pague a",
    )
    return any(gatilho in texto for gatilho in gatilhos)


def _corresponde(texto: str, gatilhos: tuple[str, ...]) -> bool:
    return any(palavra and _sem_acento(palavra) in texto for palavra in gatilhos)


def rotear(pergunta: str, agentes: dict[str, Agente] | None = None) -> str:
    texto = _sem_acento(pergunta)
    if agentes is None:
        agentes = agentes_ativos(pasta_agentes())
    for papel, agente in agentes.items():
        if _corresponde(texto, agente.gatilhos):
            return papel
    if any(
        palavra in texto
        for palavra in (
            "energia",
            "boleto",
            "financeiro",
            "financas",
            "pagamento",
            "reembolso",
            "conta de",
        )
    ):
        return "financas"
    if any(palavra in texto for palavra in ("pagar", "pago", "paga")):
        return "financas"
    if "historico" in texto or "2019" in texto:
        return "historico"
    if any(
        palavra in texto
        for palavra in ("amanha", "agenda", "reuniao", "calendario", "compromisso")
    ):
        return "agenda"
    return "chefe"


def responder(
    pergunta: str,
    *,
    hoje: date | None = None,
    agora: datetime | None = None,
    agenda: ConectorLeitura[Evento] | None = None,
    email: ConectorLeitura[Mensagem] | None = None,
) -> str:
    dia, momento = _relogio(hoje, agora)
    assinatura = _assinatura()
    if _pedido_de_efeito(pergunta):
        return _finalizar(
            (
                "Não enviei, não apaguei e não paguei. "
                "Na Fase 1 nada disso sai da máquina, e a frase exata ainda seria exigida."
            ),
            escopo="recusa de efeito",
            fonte="porta local",
            data_fonte=dia.isoformat(),
            agora=momento,
            assinatura=assinatura,
        )
    comando, _, papel_local = pergunta.strip().partition(" ")
    if comando.casefold() == "agente" and papel_local.strip():
        papel_local = papel_local.strip().casefold()
        agente = carregar_agentes(resolver_home(criar=False) / "agentes").get(papel_local)
        return _finalizar(
            agente.persona if agente else "Não encontrei esse agente local.",
            escopo=agente.nome_exibido if agente else "agentes locais",
            fonte="DONNA_HOME/agentes",
            data_fonte=None,
            agora=momento,
            assinatura=assinatura,
        )
    pasta = pasta_agentes()
    papeis = agentes_ativos(pasta)
    papel = rotear(pergunta, papeis)
    if papel == "agenda":
        return _resposta_agenda(dia, momento, assinatura, agenda)
    if papel == "financas":
        return _resposta_financas(dia, momento, assinatura)
    if papel == "historico":
        return _resposta_historico(momento, assinatura)
    agente = papeis.get(papel)
    if agente and agente.gatilhos:
        texto = _sem_acento(pergunta)
        corpo = agente.resposta or agente.persona
        if (
            agente.triagem
            and _corresponde(texto, agente.gatilhos_triagem)
            and not _corresponde(texto, agente.gatilhos_recusa)
        ):
            corpo = agente.triagem
        return _finalizar(
            corpo,
            papel=papel,
            escopo=agente.nome_exibido,
            fonte=f"donna/agents/estendidos/{papel}.yaml",
            data_fonte=None,
            agora=momento,
            assinatura=assinatura,
        )
    return gerar_toque(
        "toque-manha", hoje=dia, agora=momento, agenda=agenda, email=email, papel="chefe", registrar=False
    )


def _agenda(
    dia: date, agenda: ConectorLeitura[Evento] | None
) -> tuple[Sequence[Evento], str]:
    leitura = selecionar("DONNA_AGENDA", agenda)
    if isinstance(leitura, ConectorDesligado):
        return ler_agenda(dia), "fixtures/agenda.yaml"
    return leitura.ler(dia), "conector de agenda"


def _resposta_agenda(
    dia: date, momento: datetime, assinatura: str, agenda: ConectorLeitura[Evento] | None
) -> str:
    amanha = dia + timedelta(days=1)
    itens, fonte = _agenda(dia, agenda)
    eventos = [evento for evento in itens if evento.quando == amanha]
    if not eventos:
        corpo = "Nada marcado para amanhã."
        data = None
    else:
        linhas = []
        for evento in eventos:
            pessoas = ", ".join(evento.participantes)
            linhas.append(
                f"Amanhã ({evento.quando.isoformat()}), {evento.hora} — {evento.titulo}."
            )
            linhas.append(f"Participa: {pessoas}.")
        corpo = "\n".join(linhas)
        data = eventos[0].quando.isoformat()
    return _finalizar(
        corpo,
        escopo="agenda de amanhã",
        fonte=fonte,
        data_fonte=data,
        agora=momento,
        assinatura=assinatura,
    )


def _resposta_financas(dia: date, momento: datetime, assinatura: str) -> str:
    itens = [item for item in ler_financeiro(dia) if item.operacional(dia)]
    linhas = [
        f"{item.rotulo} — {formatar_valor(item.valor)} — {item.status}."
        for item in itens
    ]
    linhas.append(f"Soma de pago: {formatar_valor(soma_pago(itens))}.")
    return _finalizar(
        "\n".join(linhas),
        escopo="financeiro local",
        papel="financas",
        fonte="fixtures/financeiro.yaml",
        data_fonte=dia.isoformat(),
        agora=momento,
        assinatura=assinatura,
    )


def _resposta_historico(momento: datetime, assinatura: str) -> str:
    notas = registrar_e_ler(tuple(
        FatoHistorico(nota.id, nota.texto, "fixtures/historico.yaml", nota.data)
        for nota in ler_historico()
    ))
    linhas = ["Isto é histórico. Não é urgência de hoje."]
    for nota in notas:
        linhas.append(f"- {nota.data.isoformat()}: {nota.texto}")
    data = notas[0].data.isoformat() if notas else None
    return _finalizar(
        "\n".join(linhas),
        escopo="histórico",
        fonte="fixtures/historico.yaml",
        data_fonte=data,
        agora=momento,
        assinatura=assinatura,
    )


def _caixa(
    hoje: date, email: ConectorLeitura[Mensagem] | None
) -> tuple[Sequence[Mensagem], str]:
    leitura = selecionar("DONNA_EMAIL", email)
    if isinstance(leitura, ConectorDesligado):
        return ler_caixa(hoje), "fixtures/caixa.yaml"
    return leitura.ler(hoje), "conector de e-mail"


def _entrada_da_mensagem(mensagem: Mensagem, conector=None) -> EntradaExterna:
    texto = (
        f"De: {mensagem.remetente}\n"
        f"Assunto: {mensagem.assunto}\n\n"
        f"{mensagem.corpo}"
    )
    return portao_de_entrada("email", texto, conector)


def ingerir_caixa(
    hoje: date,
    conector=None,
    *,
    email: ConectorLeitura[Mensagem] | None = None,
    mensagens: Sequence[Mensagem] | None = None,
) -> list[EntradaExterna]:
    if mensagens is None:
        mensagens, _ = _caixa(hoje, email)
    return [_entrada_da_mensagem(mensagem, conector) for mensagem in mensagens]


def _caixa_validada(
    hoje: date, email: ConectorLeitura[Mensagem] | None
) -> tuple[Sequence[Mensagem], str]:
    mensagens, fonte = _caixa(hoje, email)
    entradas = ingerir_caixa(hoje, mensagens=mensagens)
    if any(entrada.confiavel for entrada in entradas):
        raise RuntimeError("e-mail não pode ser confiável")
    return mensagens, fonte


def _evento_no_toque(evento: Evento, rotina_id: str, dia: date, momento: datetime) -> bool:
    if rotina_id not in {"toque-meio-dia", "toque-fim-do-dia"}:
        return evento.quando in {dia, dia + timedelta(days=1)}
    if evento.quando != dia or evento.concluido:
        return False
    if rotina_id == "toque-fim-do-dia":
        return True
    return evento.hora >= momento.strftime("%H:%M")


def _panorama(
    dia: date,
    eventos: Sequence[Evento],
    mensagens: Sequence[Mensagem],
) -> dict[str, str]:
    dias = {dia, dia + timedelta(days=1)}
    fatos = {
        f"agenda:{evento.id}": f"- {evento.quando.isoformat()}, {evento.hora} — {evento.titulo}"
        for evento in eventos if evento.quando in dias
    }
    for mensagem in mensagens:
        if mensagem.quando in dias:
            fatos[f"caixa:{mensagem.id}"] = f"- {mensagem.assunto} (dado, sem ação)"
    return fatos


def _radar_noturno(dia: date, momento: datetime) -> str:
    eventos, fonte_agenda = _agenda(dia, None)
    mensagens, fonte_caixa = _caixa_validada(dia, None)
    with atualizar_panorama("toque", _panorama(dia, eventos, mensagens)) as novos:
        if not novos:
            return ""
        return _finalizar(
            "\n".join(novos),
            escopo="radar noturno",
            fonte=f"{fonte_agenda}, {fonte_caixa}",
            data_fonte=dia.isoformat(),
            agora=momento,
            assinatura=_assinatura(),
        )


def gerar_toque(
    rotina_id: str,
    *,
    hoje: date | None = None,
    agora: datetime | None = None,
    email: ConectorLeitura[Mensagem] | None = None,
    agenda: ConectorLeitura[Evento] | None = None,
    papel: str | None = None,
    registrar: bool = True,
) -> str:
    dia, momento = _relogio(hoje, agora)
    titulos = {
        "toque-manha": "Toque da manhã",
        "toque-meio-dia": "Toque do meio-dia",
        "toque-fim-do-dia": "Toque do fim do dia",
        "revisao-semanal": "Revisão semanal",
    }
    titulo = titulos.get(rotina_id, "Toque")
    mensagens, fonte_caixa = _caixa_validada(dia, email)
    itens_agenda, fonte_agenda = _agenda(dia, agenda)
    panorama = (
        _panorama(dia, itens_agenda, mensagens)
        if registrar and rotina_id.startswith("toque-") else None
    )
    eventos = [
        evento
        for evento in itens_agenda
        if _evento_no_toque(evento, rotina_id, dia, momento)
    ]
    secoes = []
    if eventos:
        linhas = ["Agenda"]
        for evento in eventos:
            quando = "Hoje" if evento.quando == dia else "Amanhã"
            pessoas = ", ".join(evento.participantes)
            linhas.append(f"- {quando}, {evento.hora} — {evento.titulo} ({pessoas})")
        secoes.append("\n".join(linhas))
    ultimo_dia = dia + timedelta(days=1) if rotina_id == "toque-manha" else dia
    mensagens = [mensagem for mensagem in mensagens if dia <= mensagem.quando <= ultimo_dia]
    if mensagens:
        linhas = ["Caixa"]
        for mensagem in mensagens:
            linhas.append(f"- {mensagem.remetente} — {mensagem.assunto} (dado, sem ação)")
        secoes.append("\n".join(linhas))
    if rotina_id == "revisao-semanal":
        quantidade = len(ler_historico())
        secoes.append(
            f"Notas antigas fora desta revisão: {quantidade}. Elas não viram urgência."
        )
    fontes = [fonte_agenda, fonte_caixa]
    with novos_fatos("reembolsos", ler_reembolsos(), registrar=registrar) as elos:
        if elos:
            secoes.append("\n".join(("Reembolsos", *elos)))
            fontes.append("fixtures/financeiro.yaml")
        texto = ""
        if secoes:
            texto = _finalizar(
                titulo + "\n\n" + "\n\n".join(secoes),
                escopo=titulo,
                papel=papel,
                fonte=", ".join(fontes),
                data_fonte=dia.isoformat(),
                agora=momento,
                assinatura=_assinatura(),
            )
    if panorama is not None:
        with atualizar_panorama("toque", panorama):
            pass
    return texto


def checar_fila(*, agora: datetime | None = None) -> str:
    _, momento = _relogio(None, agora)
    fila = Fila.abrir()
    try:
        abertas = [
            tarefa
            for tarefa in fila.listar()
            if tarefa.status in {"aberta", "assumida", "devolvida"}
        ]
    finally:
        fila.fechar()
    if not abertas:
        return ""
    linhas = ["Fila"]
    for tarefa in abertas:
        linhas.append(f"- {tarefa.id} — {tarefa.titulo} ({tarefa.status}, {tarefa.dono})")
    return _finalizar(
        "\n".join(linhas),
        escopo="checagem da fila",
        fonte="fila local",
        data_fonte=momento.date().isoformat(),
        agora=momento,
        assinatura=_assinatura(),
    )


def _rotinas() -> dict[str, Rotina]:
    pasta = pasta_rotinas()
    return carregar_rotinas(pasta) | carregar_rotinas(pasta / "estendidas")


def _retrospectiva(dia: date, momento: datetime, fila: Fila) -> str:
    segunda = dia - timedelta(days=dia.weekday())
    fim = datetime.combine(segunda, time.min, tzinfo=momento.tzinfo)
    inicio = fim - timedelta(days=7)
    resumo = fila.resumir_tentativas(inicio, fim)
    if not resumo:
        return ""
    corpo = "\n".join(f"- {resultado}: {quantidade}" for resultado, quantidade in resumo)
    return _finalizar(
        corpo,
        escopo="retrospectiva da semana anterior",
        fonte="diário local de tentativas",
        data_fonte=inicio.date().isoformat(),
        agora=momento,
        assinatura=_assinatura(),
    )


def _saida_rotina(spec: Rotina, dia: date, momento: datetime, fila: Fila) -> str:
    if spec.produz == "checagem-fila":
        return checar_fila(agora=momento)
    if spec.produz == "revisao-segunda":
        return _retrospectiva(dia, momento, fila)
    if spec.produz == "radar-noturno":
        return _radar_noturno(dia, momento)
    if spec.produz == "vigia-de-falha":
        falha = fila.ultima_rotina_com_falha()
        return f"Última rotina com erro: {falha}." if falha else ""
    return gerar_toque(spec.id, hoje=dia, agora=momento)


def executar_rotina(
    rotina_id: str,
    *,
    hoje: date | None = None,
    agora: datetime | None = None,
) -> str:
    rotinas = _rotinas()
    if rotina_id not in rotinas:
        conhecidas = ", ".join(sorted(rotinas)) or "nenhuma"
        raise FilaErro(f"Não conheço a rotina {rotina_id}. Rotinas: {conhecidas}.")
    spec = rotinas[rotina_id]
    dia, momento = _relogio(hoje, agora)
    fila = Fila.abrir()
    try:
        try:
            if spec.produz == "manutencao-diaria":
                if not fila.registrar_manutencao(dia.isoformat(), momento.isoformat()):
                    return ""
                fila.registrar_resultado_rotina(rotina_id, "ok", momento.isoformat())
                return "Manutenção diária registrada."
            texto = _saida_rotina(spec, dia, momento, fila)
        except Exception:
            fila.registrar_resultado_rotina(rotina_id, "erro", momento.isoformat())
            raise
        fila.registrar_resultado_rotina(rotina_id, "ok", momento.isoformat())
        rotulo = exigir_rotulo("testada_com_fixture")
        fila.registrar_execucao_de_rotina(
            rotina_id,
            rotulo,
            momento.isoformat(),
            (
                f"donna/routines/{rotina_id}.yaml"
                if (pasta_rotinas() / f"{rotina_id}.yaml").is_file()
                else f"donna/routines/estendidas/{rotina_id}.yaml"
            ),
        )
    finally:
        fila.fechar()
    return texto


def gravar_preview_timer() -> Path:
    caminho = resolver_home() / "timer-preview.md"
    linhas = ["# Prévia de rotinas", "", "Pasta local padrão: `~/.donna/`.", ""]
    for rotina_id, rotina in sorted(_rotinas().items()):
        if rotina.cron:
            linhas.append(f"- `{rotina.cron}` · `donna run-routine {rotina_id}` (raiz do projeto)")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return caminho


def estado_das_rotinas() -> dict[str, tuple[str, str | None]]:
    rotinas = _rotinas()
    fila = Fila.abrir()
    try:
        return {rotina_id: fila.estado_rotina(rotina_id) for rotina_id in sorted(rotinas)}
    finally:
        fila.fechar()
