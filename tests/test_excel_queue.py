from openpyxl import Workbook

from robo.adapters.queue.excel_queue import ExcelQueue
from robo.core.models import Status


def _planilha(path):
    wb = Workbook()
    ws = wb.active
    ws.append(["id ", "nome"])          # cabeçalho com espaço sobrando
    ws.append(["A", "Ana"])
    ws.append([None, None])             # linha vazia é ignorada
    ws.append(["B", "Bruno"])
    ws.append(["C", "Carla"])
    wb.save(path)
    return path


def test_le_itens_e_ignora_linha_vazia(tmp_path):
    q = ExcelQueue(_planilha(tmp_path / "in.xlsx"), id_column="id")
    ids = [q.get_next().id for _ in range(3)]
    assert ids == ["A", "B", "C"]
    assert q.get_next() is None


def test_requeue_vai_para_o_fim(tmp_path):
    q = ExcelQueue(_planilha(tmp_path / "in.xlsx"), id_column="id")
    a = q.get_next()
    q.requeue(a)
    assert [q.get_next().id for _ in range(3)] == ["B", "C", "A"]


def test_checkpoint_pula_finalizados_mas_nao_erros_de_sistema(tmp_path):
    xlsx, ck = _planilha(tmp_path / "in.xlsx"), tmp_path / "ck.jsonl"
    q = ExcelQueue(xlsx, "id", ck)
    a, b = q.get_next(), q.get_next()
    a.status, b.status = Status.SUCCESS, Status.SYSTEM_EXCEPTION
    q.mark_done(a)
    q.mark_done(b)

    q2 = ExcelQueue(xlsx, "id", ck)              # "reiniciou a máquina"
    assert [q2.get_next().id, q2.get_next().id] == ["B", "C"]

    q3 = ExcelQueue(xlsx, "id", ck, reset_checkpoint=True)
    assert q3.get_next().id == "A"
