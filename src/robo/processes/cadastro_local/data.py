"""Dispatcher: gera a planilha de entrada com dados FICTÍCIOS (incluindo casos ruins)."""
import random
from pathlib import Path

from openpyxl import Workbook

from robo.utils.cpf import generate_cpf

NOMES = ["Ana Souza", "Bruno Lima", "Carla Dias", "Diego Rocha", "Elisa Prado",
         "Fábio Nunes", "Gabriela Melo", "Heitor Alves", "Íris Costa", "João Pires"]


def generate_input(path: Path, seed: int = 42) -> Path:
    rng = random.Random(seed)  # semente fixa: mesmos dados em toda execução
    cpfs = [generate_cpf(rng) for _ in range(10)]
    while not cpfs[3].startswith("0"):
        cpfs[3] = generate_cpf(rng)
    rows = []
    for i, (nome, cpf) in enumerate(zip(NOMES, cpfs), start=1):
        renda = rng.choice([2500, 3800, 5200, 7400, 12000])
        valor = renda * rng.choice([2, 4, 6, 8])
        rows.append([f"P{i:03}", cpf, nome, valor, renda])

    rows[2][1] = rows[2][1][:-1] + str((int(rows[2][1][-1]) + 1) % 10)  # CPF inválido
    rows[3][1] = int(rows[3][1])          # CPF como número: perde o zero à esquerda
    rows[4][3] = rows[4][4] * 15          # valor acima da política
    rows[5][1] = rows[0][1]               # CPF duplicado -> o PORTAL recusa
    rows[6][3] = "R$ 9.500,00"            # valor como texto formatado

    wb = Workbook()
    ws = wb.active
    ws.append(["id_proposta", "cpf", "nome", "valor", "renda"])
    for r in rows:
        ws.append(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
