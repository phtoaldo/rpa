"""Relatório de execução em Excel: é o que a área de negócio abre de manhã."""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from robo.core.interfaces import Reporter
from robo.core.models import Status, TransactionItem

_FILL = {
    Status.SUCCESS: PatternFill("solid", fgColor="C6EFCE"),
    Status.BUSINESS_EXCEPTION: PatternFill("solid", fgColor="FFEB9C"),
    Status.SYSTEM_EXCEPTION: PatternFill("solid", fgColor="FFC7CE"),
}


class ExcelReporter(Reporter):
    def __init__(self, reports_dir: Path, process_name: str, run_id: str):
        self.path = reports_dir / f"relatorio_{process_name}_{run_id}.xlsx"
        self.items: list[TransactionItem] = []

    def add(self, item: TransactionItem) -> None:
        self.items.append(item)

    def save(self) -> Path:
        wb = Workbook()
        ws = wb.active
        ws.title = "Itens"
        ws.append(["id", "status", "tentativas", "duracao_s", "mensagem", "saida"])
        for c in ws[1]:
            c.font = Font(bold=True)
        for it in self.items:
            ws.append([it.id, it.status.value, it.attempts, round(it.duration_s, 2),
                       it.message, json.dumps(it.output, ensure_ascii=False) if it.output else ""])
            ws.cell(ws.max_row, 2).fill = _FILL.get(it.status, PatternFill())
        for col, width in zip("ABCDEF", (16, 16, 11, 11, 60, 40)):
            ws.column_dimensions[col].width = width

        res = wb.create_sheet("Resumo")
        total = len(self.items)
        ok = sum(i.status == Status.SUCCESS for i in self.items)
        res.append(["Total de itens", total])
        for s in (Status.SUCCESS, Status.BUSINESS_EXCEPTION, Status.SYSTEM_EXCEPTION):
            res.append([s.value, sum(i.status == s for i in self.items)])
        res.append(["Taxa de sucesso", f"{(ok / total * 100) if total else 0:.1f}%"])
        media = sum(i.duration_s for i in self.items) / total if total else 0
        res.append(["Tempo médio por item (s)", round(media, 2)])
        res.column_dimensions["A"].width = 28

        self.path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(self.path)
        return self.path
