"""Linha de comando: ask, queue, approve, run-routine e init."""

from __future__ import annotations

import argparse
import sys
from datetime import date, time

from donna import __version__
from donna.connectors.arquivos import listar_arquivos
from donna.connectors.entrada import ingerir_fixture
from donna.connectors.offline import ConectorOffline
from donna.core.caminhos import HomeInvalida, resolver_home
from donna.core.llm import ProvedorNaoDisponivel
from donna.core.queue import DESTINATARIO_DONO, EntregaRecusada, Fila, FilaErro, Tarefa
from donna.gabinete import estado_das_rotinas, executar_rotina, gravar_preview_timer, responder


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="donna",
        description="Chefe de gabinete local. A Fase 1 usa só as fixtures e não envia nada.",
        epilog=(
            "exemplos:\n"
            '  donna ask "o que tenho amanhã?"\n'
            "  donna run-routine toque-manha\n"
            "  donna queue\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"donna {__version__}")
    sub = parser.add_subparsers(dest="comando", required=True)

    pedir = sub.add_parser("ask", help="Pergunta sobre as fixtures")
    pedir.add_argument("pergunta")
    pedir.set_defaults(func=_cmd_ask)

    fila = sub.add_parser("queue", help="Mostra ou muda a fila local")
    fila.add_argument(
        "acao",
        nargs="?",
        default="listar",
        choices=("listar", "rascunhos", "criar", "assumir", "devolver", "entregar"),
    )
    fila.add_argument("id", nargs="?")
    fila.add_argument("--titulo")
    fila.add_argument("--dono")
    fila.add_argument("--fonte", default="manual")
    fila.set_defaults(func=_cmd_queue)

    agenda = sub.add_parser("agenda", help="Prepara um rascunho local de evento")
    agenda.add_argument("--rotulo", required=True)
    agenda.add_argument("--dia", required=True, type=date.fromisoformat)
    agenda.add_argument("--hora", required=True, type=time.fromisoformat)
    agenda.set_defaults(func=_cmd_agenda)

    mensagem = sub.add_parser("mensagem-dono", help="Prepara um rascunho para o próprio dono")
    mensagem.add_argument("--rotulo", required=True)
    mensagem.add_argument("--texto", required=True)
    mensagem.set_defaults(func=_cmd_mensagem_dono)

    aprovar = sub.add_parser("approve", help="Aprova um rascunho se a frase exata estiver certa")
    aprovar.add_argument("id")
    aprovar.add_argument("--frase", default=None)
    aprovar.set_defaults(func=_cmd_approve)

    rotina = sub.add_parser("run-routine", help="Roda uma rotina local com as fixtures")
    rotina.add_argument("id", nargs="?")
    rotina.set_defaults(func=_cmd_run)

    entrada = sub.add_parser("ler-entrada", help="Classifica uma entrada sintética como dado")
    entrada.add_argument("origem", choices=("pagina", "ferramenta", "mensagem"))
    entrada.set_defaults(func=_cmd_entrada)

    arquivos = sub.add_parser("arquivos", help="Lista uma subpasta local quando habilitada")
    arquivos.add_argument("--pasta", default="arquivos")
    arquivos.set_defaults(func=_cmd_arquivos)

    mcp = sub.add_parser("mcp", help="Consulta o adaptador MCP em sessão interativa")
    mcp.add_argument("pedido")
    mcp.set_defaults(func=_cmd_mcp)

    timer = sub.add_parser("preview-timer", help="Grava a prévia local dos horários")
    timer.set_defaults(func=_cmd_preview_timer)

    servir = sub.add_parser("serve", help="Executa a demonstração no loopback")
    servir.add_argument("--host", default="127.0.0.1")
    servir.add_argument("--port", type=int, default=8765)
    servir.set_defaults(func=_cmd_serve)

    persona = sub.add_parser("persona", help="Mostra o nome da persona salvo nesta pasta")
    persona.set_defaults(func=_cmd_persona)

    iniciar = sub.add_parser("init", help="Cria a pasta local e configura a persona")
    iniciar.set_defaults(func=_cmd_init)
    return parser


def _escrever(texto: str) -> None:
    if not texto:
        return
    sys.stdout.write(texto if texto.endswith("\n") else texto + "\n")


def _cmd_ask(args: argparse.Namespace) -> int:
    try:
        texto = responder(args.pergunta)
    except (FileNotFoundError, HomeInvalida, FilaErro, ProvedorNaoDisponivel) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    _escrever(texto)
    return 0


def _cmd_queue(args: argparse.Namespace) -> int:
    try:
        fila = Fila.abrir()
    except HomeInvalida as erro:
        print(str(erro), file=sys.stderr)
        return 2
    try:
        if args.acao == "listar":
            tarefas = fila.listar()
            if not tarefas:
                print("Nenhuma tarefa na fila.")
                return 0
            for tarefa in tarefas:
                print(_linha_tarefa(tarefa))
            return 0
        if args.acao == "rascunhos":
            rascunhos = fila.listar_rascunhos()
            if not rascunhos:
                print("Nenhum rascunho na fila.")
            for rascunho in rascunhos:
                print(f"{rascunho.id}  {rascunho.verbo}  {rascunho.status}")
            return 0
        if args.acao == "criar":
            if not args.titulo or not args.dono:
                print("Informe --titulo e --dono.", file=sys.stderr)
                return 2
            tarefa = fila.criar(titulo=args.titulo, dono=args.dono, fonte=args.fonte)
            print(f"Tarefa criada: {tarefa.id}")
            return 0
        if not args.id:
            print("Informe o id da tarefa.", file=sys.stderr)
            return 2
        if args.acao == "assumir":
            fila.assumir(args.id)
            print(f"Tarefa {args.id} assumida.")
            return 0
        if args.acao == "devolver":
            fila.devolver(args.id)
            print(f"Tarefa {args.id} devolvida.")
            return 0
        texto = fila.entregar_local(args.id)
        _escrever(texto)
        return 0
    except (FilaErro, EntregaRecusada) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    finally:
        fila.fechar()


def _linha_tarefa(tarefa: Tarefa) -> str:
    return f"{tarefa.id}  {tarefa.titulo}  {tarefa.dono}  {tarefa.status}  {tarefa.fonte}"


def _cmd_agenda(args: argparse.Namespace) -> int:
    rotulo = args.rotulo.strip()
    if not rotulo:
        print("Informe o rótulo do rascunho.", file=sys.stderr)
        return 2
    return _criar_rascunho(
        "agenda", rotulo, f"{args.dia.isoformat()} {args.hora.isoformat()}", "agendar"
    )


def _cmd_mensagem_dono(args: argparse.Namespace) -> int:
    return _criar_rascunho(DESTINATARIO_DONO, args.rotulo, args.texto, "enviar")


def _criar_rascunho(destinatario: str, rotulo: str, corpo: str, verbo: str) -> int:
    if not rotulo.strip() or not corpo.strip():
        print("Informe o rótulo e o conteúdo do rascunho.", file=sys.stderr)
        return 2
    try:
        fila = Fila.abrir()
        try:
            rascunho = fila.criar_rascunho(
                destinatario=destinatario, rotulo=rotulo, corpo=corpo, verbo=verbo
            )
        finally:
            fila.fechar()
    except (HomeInvalida, FilaErro) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    print(f"Rascunho {rascunho.id}")
    return 0


def _cmd_approve(args: argparse.Namespace) -> int:
    try:
        fila = Fila.abrir()
    except HomeInvalida as erro:
        print(str(erro), file=sys.stderr)
        return 2
    try:
        resultado = fila.aprovar_rascunho(
            args.id,
            frase=args.frase,
            conector=ConectorOffline(),
        )
    except FilaErro as erro:
        print(str(erro), file=sys.stderr)
        return 2
    finally:
        fila.fechar()
    if not resultado.executou:
        print(
            f"Não enviei. O rascunho continua parado. Motivo: {resultado.motivo}.",
            file=sys.stderr,
        )
        return 2
    print(f"Rascunho {args.id} aprovado pelo portão local. Nada foi transmitido.")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        if not args.id:
            estado = estado_das_rotinas()
            if not estado:
                print("Nenhuma rotina registrada.")
                return 0
            for rotina_id, (rotulo, quando) in estado.items():
                extra = (
                    "ainda não executada nesta pasta"
                    if quando is None
                    else f"executada_em {quando}"
                )
                print(f"{rotina_id}  {rotulo}  {extra}")
            return 0
        texto = executar_rotina(args.id)
    except (FilaErro, FileNotFoundError, HomeInvalida, ProvedorNaoDisponivel) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    _escrever(texto)
    return 0


def _cmd_entrada(args: argparse.Namespace) -> int:
    try:
        entradas = ingerir_fixture(args.origem)
    except (OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    print(f"{len(entradas)} entrada(s) classificada(s) como dados.")
    return 0


def _cmd_arquivos(args: argparse.Namespace) -> int:
    try:
        _escrever("\n".join(listar_arquivos(args.pasta)))
        return 0
    except (HomeInvalida, OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2


def _cmd_mcp(args: argparse.Namespace) -> int:
    from donna.connectors.mcp import consultar

    entrada = consultar(args.pedido, interativa=sys.stdin.isatty())
    if entrada is None:
        print("MCP disponível. Nenhum transporte ativo na sessão.")
        return 0
    print("Resposta MCP classificada como dado.")
    return 0


def _cmd_preview_timer(_args: argparse.Namespace) -> int:
    try:
        caminho = gravar_preview_timer()
    except (HomeInvalida, OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    print(f"Prévia gravada em {caminho.name} na pasta local.")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from donna.api import criar_servidor

    try:
        with criar_servidor(args.host, args.port) as servidor:
            print(f"Demonstração em http://127.0.0.1:{servidor.server_port}", flush=True)
            servidor.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    return 0


def _cmd_persona(_args: argparse.Namespace) -> int:
    try:
        persona = resolver_home(criar=False) / "persona.txt"
        nome = persona.read_text(encoding="utf-8").strip() if persona.is_file() else ""
    except (HomeInvalida, OSError, UnicodeError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    print(nome or "Alex Exemplo")
    return 0


def _cmd_init(_args: argparse.Namespace) -> int:
    try:
        home = resolver_home(criar=True)
        fila = Fila.abrir(home)
        try:
            fila.regenerar_estado()
        finally:
            fila.fechar()
        persona = home / "persona.txt"
        if not persona.exists():
            try:
                nome = input("Nome da persona [Alex Exemplo]: ").strip()
            except EOFError:
                nome = ""
            try:
                with persona.open("x", encoding="utf-8") as arquivo:
                    arquivo.write((nome or "Alex Exemplo") + "\n")
            except FileExistsError:
                # Outra execução gravou a persona enquanto a pergunta estava aberta.
                pass
    except (HomeInvalida, OSError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    print(f"Pasta pronta em {home}")
    print("Nenhum dado das fixtures foi copiado. Elas continuam no repositório.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as saida:
        codigo = saida.code
        return int(codigo) if codigo else 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
