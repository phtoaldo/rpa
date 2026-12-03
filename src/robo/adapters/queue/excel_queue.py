"""Fila de itens a partir de uma planilha Excel, com checkpoint.

Checkpoint = arquivo com os ids já finalizados. Se o robô cair no meio
(queda de energia, VM reiniciada), a próxima execução continua de onde parou
em vez de reprocessar tudo (idempotência: não duplicar cadastros/pagamentos!).
"""
import json
from collections import deque
from pathlib import Path

from loguru import logger
from openpyxl import load_workbook

from robo.core.interfaces import TransactionQueue
from robo.core.models import Status, TransactionItem


def read_excel_rows(path: Path, sheet: str | None = None) -> list[dict]:
    wb = load_workbook(path, read_only=True, data_only=True)  # data_only: valor, não fórmula
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    # strip(): cabeçalhos com espaço sobrando são comuns (ex.: "Last Name ")
    header = [str(h).strip() if h is not None else "" for h in next(rows)]
    data = []
    for row in rows:
        if row is None or all(v is None for v in row):
            continue  # ignora linhas vazias
        data.append({h: ("" if v is None else v) for h, v in zip(header, row) if h})
    wb.close()
    return data


class ExcelQueue(TransactionQueue):
    def __init__(self, path: Path, id_column: str | None = None,
                 checkpoint_path: Path | None = None, reset_checkpoint: bool = False):
        self.checkpoint_path = checkpoint_path
        if checkpoint_path and reset_checkpoint and checkpoint_path.exists():
            checkpoint_path.unlink()
        done = self._load_checkpoint()

        self._items: deque[TransactionItem] = deque()
        for i, row in enumerate(read_excel_rows(path), start=2):  # linha 1 = cabeçalho
            item_id = str(row[id_column]) if id_column else f"linha_{i}"
            if item_id in done:
                continue
            self._items.append(TransactionItem(id=item_id, data=row))
        logger.info(f"Fila carregada de {path.name}: {len(self._items)} itens "
                    f"({len(done)} já finalizados em execução anterior)")

    def _load_checkpoint(self) -> set[str]:
        if not self.checkpoint_path or not self.checkpoint_path.exists():
            return set()
        with self.checkpoint_path.open(encoding="utf-8") as f:
            return {json.loads(line)["id"] for line in f if line.strip()}

    def get_next(self) -> TransactionItem | None:
        return self._items.popleft() if self._items else None

    def requeue(self, item: TransactionItem) -> None:
        self._items.append(item)  # vai para o FIM: dá tempo do sistema se recuperar

    def mark_done(self, item: TransactionItem) -> None:
        # Erro de sistema NÃO entra no checkpoint: na próxima execução tenta de novo.
        if not self.checkpoint_path or item.status == Status.SYSTEM_EXCEPTION:
            return
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        with self.checkpoint_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": item.id, "status": item.status}) + "\n")
