"""Processo 3: gera comprovantes .txt pelo Bloco de Notas (automação desktop).

Mesmo processo com --engine pywinauto (por controles) ou pyautogui (por teclado/tela).
Repare na VALIDAÇÃO no fim: robô robusto confere se o resultado realmente aconteceu
(o arquivo existe e tem o conteúdo certo) em vez de confiar que "clicou, então salvou".
"""
from pathlib import Path

from openpyxl import Workbook

from robo.core.evidence import capture_screen_evidence
from robo.core.exceptions import BusinessException, SystemException
from robo.core.interfaces import DesktopEditor
from robo.core.models import TransactionItem
from robo.core.process import BaseProcess
from robo.utils.moeda import formatar_brl

TEMPLATE = (
    "COOPERATIVA EXEMPLO - COMPROVANTE (FICTÍCIO)\r\n"
    "Comprovante: {id}\r\n"
    "Associado: {associado}\r\n"
    "Operação: {operacao}\r\n"
    "Valor: {valor}\r\n"
)


class DesktopNotepadProcess(BaseProcess):
    name = "desktop_notepad"
    id_column = "id"

    def __init__(self, settings, editor: DesktopEditor):
        super().__init__(settings)
        self.editor = editor
        self.out_dir = settings.output_dir / "comprovantes"

    def dispatch(self) -> Path:
        path = self.settings.data_dir / "input" / "comprovantes.xlsx"
        if not path.exists():
            wb = Workbook()
            ws = wb.active
            ws.append(["id", "associado", "operacao", "valor"])
            ws.append(["C001", "Ana Souza", "Depósito", 1500.00])
            ws.append(["C002", "Bruno Lima", "Pix recebido", 320.50])
            ws.append(["C003", "Carla Dias", "Estorno", 0])        # regra: valor > 0
            ws.append(["C004", "Diego Rocha", "Integralização de cotas", 100.00])
            path.parent.mkdir(parents=True, exist_ok=True)
            wb.save(path)
        return path

    def init_applications(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.editor.start()

    def process_item(self, item: TransactionItem) -> None:
        d = item.data
        if float(d["valor"] or 0) <= 0:
            raise BusinessException("Comprovante com valor zerado")
        text = TEMPLATE.format(id=item.id, associado=d["associado"], operacao=d["operacao"],
                               valor=formatar_brl(float(d["valor"])))
        target = self.out_dir / f"comprovante_{item.id}.txt"
        target.unlink(missing_ok=True)  # idempotente: evita o diálogo "substituir arquivo?"

        self.editor.set_text(text)
        self.editor.save_as(target)

        # Validação do resultado
        if not target.exists():
            raise SystemException(f"Arquivo não foi criado: {target}")
        saved = target.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
        if saved != text.replace("\r\n", "\n").strip():
            raise SystemException("Conteúdo salvo difere do esperado")
        item.output["arquivo"] = str(target)

    def close_applications(self) -> None:
        self.editor.close()

    def capture_evidence(self, prefix: Path) -> list[Path]:
        return capture_screen_evidence(prefix)
