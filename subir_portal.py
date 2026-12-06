"""Sobe o portal fictício sozinho, para abrir no navegador e estudar os seletores (F12).

    python subir_portal.py
"""
from pathlib import Path

from robo.processes.cadastro_local.portal_server import PortalServer

server = PortalServer(Path(__file__).parent / "sistema_ficticio", 8765)
server.start()
print(f"Portal no ar: {server.base_url}/index.html  (usuário: operador / senha: senha123)")
try:
    input("Aperte Enter para desligar...\n")
finally:
    server.stop()
