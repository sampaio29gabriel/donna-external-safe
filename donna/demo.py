"""Estado sintético de uma sessão da demonstração."""

from datetime import datetime, timezone
from threading import RLock


ETAPAS = ("created", "planning", "queued", "running", "awaiting_approval")
ENCERRADAS = {"completed", "failed", "cancelled"}


class Demonstracao:
    def __init__(self):
        self._trava = RLock()
        self._projeto = {"id": "acme", "nome": "Acme Ltda"}
        self._acoes = {
            "resumo-acme": {
                "id": "resumo-acme",
                "projeto": "acme",
                "titulo": "Revisar resumo da Acme Ltda",
                "status": "pending",
            }
        }
        self._decisoes: list[dict] = []
        self._runs: dict[str, dict] = {}
        self._eventos: list[dict] = []

    def projetos(self) -> list[dict]:
        return [dict(self._projeto)]

    def acoes(self) -> list[dict]:
        with self._trava:
            return [dict(acao) for acao in self._acoes.values()]

    def projeto(self, projeto_id: str, secao: str = "") -> dict | None:
        if projeto_id != self._projeto["id"]:
            return None
        if secao == "":
            return dict(self._projeto)
        if secao == "actions":
            return {"actions": self.acoes()}
        with self._trava:
            if secao == "decisions":
                return {secao: [dict(decisao) for decisao in self._decisoes]}
            if secao == "activity":
                return {secao: [dict(item) for item in (*self._decisoes, *self._eventos)]}
        return None

    def decidir(self, identificador: str, decisao: str) -> dict | None:
        with self._trava:
            acao = self._acoes.get(identificador)
            if acao is None:
                return None
            mudou = acao["status"] == "pending"
            if mudou:
                acao["status"] = decisao
                self._decisoes.append({"acao": identificador, "status": decisao})
                if "run" in acao:
                    estado = "completed" if decisao == "approved" else "failed"
                    self._transicao(self._runs[acao["run"]], estado)
            return {"action": dict(acao), "alterada": mudou}


    def _transicao(self, run: dict, estado: str) -> None:
        anterior = run["status"]
        if anterior is None:
            permitidos = {"created"}
        elif anterior in ENCERRADAS:
            permitidos = set()
        elif anterior == "awaiting_approval":
            permitidos = ENCERRADAS
        else:
            permitidos = {"cancelled", ETAPAS[ETAPAS.index(anterior) + 1]}
        if estado not in permitidos:
            raise ValueError("Transição fora da sequência.")
        run["status"] = estado
        self._eventos.append({
            "id": len(self._eventos) + 1,
            "run": run["id"],
            "status": estado,
            "quando": datetime.now(timezone.utc).isoformat(),
        })

    def criar_run(self) -> dict:
        with self._trava:
            identificador = f"run-{len(self._runs) + 1}"
            acao_id = f"aprovar-{identificador}"
            run = {"id": identificador, "projeto": "acme", "action": acao_id, "status": None}
            self._runs[identificador] = run
            for etapa in ETAPAS:
                self._transicao(run, etapa)
            self._acoes[acao_id] = {
                "id": acao_id,
                "projeto": "acme",
                "run": identificador,
                "titulo": "Aprovar execução demonstrativa",
                "status": "pending",
            }
            return dict(run)

    def runs(self) -> list[dict]:
        with self._trava:
            return [dict(run) for run in self._runs.values()]

    def run(self, identificador: str) -> dict | None:
        with self._trava:
            run = self._runs.get(identificador)
            return dict(run) if run is not None else None

    def cancelar(self, identificador: str) -> dict | None:
        with self._trava:
            run = self._runs.get(identificador)
            if run is None:
                return None
            mudou = run["status"] not in ENCERRADAS
            if mudou:
                self._transicao(run, "cancelled")
                self._acoes[run["action"]]["status"] = "cancelled"
            return {"run": dict(run), "alterada": mudou}

    def eventos(self) -> list[dict]:
        with self._trava:
            return [dict(evento) for evento in self._eventos]
