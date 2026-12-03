"""Servidor HTTP local que "hospeda" o portal fictício (sistema_ficticio/).
Na vida real o sistema já existe; aqui subimos um para treinar sem risco.

Serve os arquivos estáticos e uma API mínima:
    POST /api/propostas  {"cpf": ...}  -> 201 {"protocolo"} | 409 {"erro"}
O registro de CPFs fica no SERVIDOR (como num sistema real): reiniciar o
navegador não "esquece" as propostas já enviadas.
"""
import itertools
import json
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class _PortalHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, state: dict, **kwargs):
        self.state = state
        super().__init__(*args, **kwargs)

    def log_message(self, *args):  # não poluir o log do robô
        pass

    def _json(self, status: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/propostas":
            return self._json(404, {"erro": "rota não encontrada"})
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        cpf = re.sub(r"\D", "", str(payload.get("cpf", "")))
        with self.state["lock"]:
            if cpf in self.state["cpfs"]:
                return self._json(409, {"erro": "Associado já possui proposta em análise"})
            self.state["cpfs"].add(cpf)
            numero = next(self.state["seq"])
        self._json(201, {"protocolo": f"PRP-{numero:06d}"})


class PortalServer:
    def __init__(self, directory: Path, port: int):
        self.directory, self.port = directory, port
        self._httpd: ThreadingHTTPServer | None = None
        self.state = {"cpfs": set(), "seq": itertools.count(1001), "lock": threading.Lock()}

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        if self._httpd:
            return
        handler = partial(_PortalHandler, directory=str(self.directory), state=self.state)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", self.port), handler)
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
