"""Interface HTTP da demonstração, acessível apenas pelo loopback."""

from __future__ import annotations

import json
from sqlite3 import Error as ErroSQLite
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from donna.connectors.contrato import LeituraAcompanhada, selecionar
from donna.core.caminhos import HomeInvalida
from donna.core.llm import ProvedorNaoDisponivel
from donna.core.queue import FilaErro
from donna.demo import Demonstracao
from donna.gabinete import responder


_PAGINAS = {"/", "/hoje", "/projetos", "/acoes", "/conversar", "/sistema"}
_ATIVOS = {
    "/assets/app.css": ("app.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/assets/donna.png": ("donna.png", "image/png"),
}


class Aplicacao:
    def __init__(
        self, *, email: LeituraAcompanhada | None = None, agenda: LeituraAcompanhada | None = None
    ):
        self.demo = Demonstracao()
        self._transportes = {
            nome: adaptador
            for nome, adaptador in (("email", email), ("agenda", agenda)) if adaptador is not None
        }

    def integracoes(self) -> list[dict]:
        return [
            {
                "id": nome,
                "rotulo": selecionar(f"DONNA_{nome.upper()}", self._transportes.get(nome)).rotulo,
            }
            for nome in ("email", "agenda")
        ]

    def responder_pedido(self, pergunta: str) -> tuple[int, dict]:
        try:
            return 200, {"texto": responder(pergunta, **self._transportes)}
        except (ErroSQLite, FilaErro, HomeInvalida, OSError, ProvedorNaoDisponivel, ValueError):
            return 503, {"erro": "A consulta local não pôde ser concluída."}

    def get(self, caminho: str) -> tuple[int, dict]:
        if caminho == "/health":
            return 200, {"status": "ok"}
        if caminho == "/api/v2/today":
            return self.responder_pedido("o que tenho hoje?")
        if caminho == "/api/v2/system/status":
            return 200, {"modo": "demonstracao", "integrations": self.integracoes()}
        if caminho == "/api/v2/system/runtimes":
            return 200, {"runtimes": [{"id": "local", "rotulo": "disponivel"}]}
        if caminho == "/api/v2/system/integrations":
            return 200, {"integrations": self.integracoes()}
        if caminho == "/api/v2/projects":
            return 200, {"projects": self.demo.projetos()}
        if caminho == "/api/v2/runs":
            return 200, {"runs": self.demo.runs()}
        if caminho == "/api/v2/events":
            return 200, {"events": self.demo.eventos()}
        if caminho == "/api/v2/actions":
            return 200, {"actions": self.demo.acoes()}
        partes = caminho.removeprefix("/api/v2/").split("/")
        if partes[0] == "runs" and len(partes) == 2:
            run = self.demo.run(partes[1])
            if run is not None:
                return 200, run
        if partes[0] == "projects" and len(partes) in {2, 3}:
            projeto = self.demo.projeto(*partes[1:])
            if projeto is not None:
                return 200, projeto
        return 404, {"erro": "Rota desconhecida."}

    def post(self, caminho: str, dados: dict) -> tuple[int, dict]:
        if caminho == "/api/v2/command":
            pergunta = dados.get("pergunta")
            if not isinstance(pergunta, str) or not 0 < len(pergunta.strip()) <= 2000:
                return 400, {"erro": "Informe uma pergunta de até 2000 caracteres."}
            return self.responder_pedido(pergunta.strip())
        if caminho == "/api/v2/demo/runs":
            return 201, self.demo.criar_run()
        partes = caminho.removeprefix("/api/v2/").split("/")
        if len(partes) == 3 and partes[0] == "runs" and partes[2] == "cancel":
            resultado = self.demo.cancelar(partes[1])
            if resultado is not None:
                return (200 if resultado["alterada"] else 409), resultado
        decisoes = {"approve": "approved", "reject": "rejected"}
        if len(partes) == 3 and partes[0] == "actions" and partes[2] in decisoes:
            resultado = self.demo.decidir(partes[1], decisoes[partes[2]])
            if resultado is not None:
                if resultado["action"]["status"] == "cancelled":
                    return 409, resultado | {"erro": "A execução foi cancelada."}
                return 200, resultado
        return 404, {"erro": "Rota desconhecida."}


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, app: Aplicacao, **kwargs):
        self.app = app
        super().__init__(*args, **kwargs)

    def log_message(self, formato, *args):
        # A demonstração não põe conteúdo de pedidos em logs de acesso.
        return

    def _origem_local(self) -> bool:
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1:
            return False
        host = hosts[0].lower()
        origem = self.headers.get("Origin")
        return host.split(":", 1)[0] in {"127.0.0.1", "localhost"} and (
            origem is None or origem == f"http://{host}"
        )

    def _json(self, status: int, valor: dict) -> None:
        dados = json.dumps(valor, ensure_ascii=False).encode("utf-8")
        self._enviar(status, dados, "application/json; charset=utf-8")

    def _enviar(self, status: int, dados: bytes, tipo: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self) -> None:
        if not self._origem_local():
            self._json(403, {"erro": "Use a origem local da demonstração."})
            return
        caminho = urlsplit(self.path).path
        ativo = _ATIVOS.get(caminho)
        if caminho in _PAGINAS:
            ativo = ("index.html", "text/html; charset=utf-8")
        if ativo is not None:
            arquivo, tipo = ativo
            dados = (Path(__file__).parent / "web" / arquivo).read_bytes()
            self._enviar(200, dados, tipo)
        else:
            self._json(*self.app.get(caminho))

    def do_POST(self) -> None:
        if not self._origem_local():
            self._json(403, {"erro": "Use a origem local da demonstração."})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"erro": "Envie application/json."})
            return
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if not 0 < tamanho <= 8192:
                raise ValueError("Tamanho inválido.")
            dados = json.loads(self.rfile.read(tamanho))
            if not isinstance(dados, dict):
                raise ValueError("Esperava um objeto.")
        except (ValueError, UnicodeError):
            self._json(400, {"erro": "Objeto JSON inválido."})
            return
        self._json(*self.app.post(urlsplit(self.path).path, dados))


def criar_servidor(
    host: str = "127.0.0.1", porta: int = 8765, *, app: Aplicacao | None = None
) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise ValueError("A demonstração só aceita bind em 127.0.0.1.")
    aplicacao = app if app is not None else Aplicacao()

    def atender(*args, **kwargs):
        return Handler(*args, app=aplicacao, **kwargs)

    return ThreadingHTTPServer((host, porta), atender)
