"""Testa a máquina de estados com um processo FALSO (sem navegador).
Isso só é possível porque o framework depende de abstrações (DIP)."""
from pathlib import Path

import pytest
from openpyxl import Workbook

from robo.adapters.queue.excel_queue import ExcelQueue
from robo.adapters.reporting.excel_reporter import ExcelReporter
from robo.core.evidence import EvidenceManager
from robo.core.exceptions import BusinessException, FatalException, SystemException
from robo.core.framework import Robot
from robo.core.interfaces import Notifier
from robo.core.models import ExitCode, Status
from robo.core.process import BaseProcess


class FakeNotifier(Notifier):
    def __init__(self):
        self.sent = []

    def send(self, subject, body):
        self.sent.append(subject)


class FakeProcess(BaseProcess):
    """comportamento[id] = lista de resultados por tentativa: 'ok', 'biz', 'sys', 'fatal'."""
    name = "fake"
    id_column = "id"

    def __init__(self, settings, comportamento, init_falha=False):
        super().__init__(settings)
        self.comportamento = comportamento
        self.init_falha = init_falha
        self.inits = self.closes = 0

    def dispatch(self) -> Path:
        path = self.settings.base_dir / "in.xlsx"
        wb = Workbook()
        wb.active.append(["id"])
        for i in self.comportamento:
            wb.active.append([i])
        wb.save(path)
        return path

    def init_applications(self):
        self.inits += 1
        if self.init_falha:
            raise SystemException("app não abriu")

    def process_item(self, item):
        acao = self.comportamento[item.id][item.attempts - 1]
        if acao == "biz":
            raise BusinessException("regra")
        if acao == "sys":
            raise SystemException("timeout")
        if acao == "fatal":
            raise FatalException("senha errada")
        item.output["ok"] = True

    def close_applications(self):
        self.closes += 1


def _robot(settings, process):
    reporter = ExcelReporter(settings.reports_dir, "fake", "t")
    notifier = FakeNotifier()
    robot = Robot(process, lambda p: ExcelQueue(p, "id"), reporter, notifier,
                  EvidenceManager(settings.evidences_dir, "t"), settings)
    return robot, reporter, notifier


def _status(reporter):
    return {i.id: (i.status, i.attempts) for i in reporter.items}


@pytest.fixture(autouse=True)
def _sem_espera(monkeypatch):
    monkeypatch.setattr("robo.core.framework.time.sleep", lambda s: None)


def test_tudo_ok(settings):
    robot, rep, notif = _robot(settings, FakeProcess(settings, {"A": ["ok"], "B": ["ok"]}))
    assert robot.run() == ExitCode.OK
    assert _status(rep) == {"A": (Status.SUCCESS, 1), "B": (Status.SUCCESS, 1)}
    assert rep.path.exists() and not notif.sent


def test_erro_de_negocio_nao_retenta(settings):
    robot, rep, _ = _robot(settings, FakeProcess(settings, {"A": ["biz"], "B": ["ok"]}))
    assert robot.run() == ExitCode.BUSINESS_EXCEPTIONS
    assert _status(rep)["A"] == (Status.BUSINESS_EXCEPTION, 1)


def test_erro_de_sistema_retenta_e_reinicia_apps(settings):
    proc = FakeProcess(settings, {"A": ["sys", "ok"], "B": ["ok"]})
    robot, rep, _ = _robot(settings, proc)
    assert robot.run() == ExitCode.OK
    assert _status(rep)["A"] == (Status.SUCCESS, 2)
    assert proc.inits == 2  # inicial + reinício após o erro


def test_erro_de_sistema_esgota_tentativas(settings):
    proc = FakeProcess(settings, {"A": ["sys", "ok", "sys", "ok", "sys"], "B": ["ok"],
                                  "C": ["ok"], "D": ["ok"]})
    # A falha, B ok, C ok, A falha, D ok, A falha (3ª tentativa) -> desiste
    proc.comportamento["A"] = ["sys", "sys", "sys"]
    robot, rep, notif = _robot(settings, proc)
    assert robot.run() == ExitCode.SYSTEM_EXCEPTIONS
    assert _status(rep)["A"] == (Status.SYSTEM_EXCEPTION, 3)
    assert notif.sent  # alerta enviado


def test_disjuntor_aborta_com_erros_seguidos(settings):
    proc = FakeProcess(settings, {"A": ["sys"] * 3, "B": ["sys"] * 3, "C": ["sys"] * 3})
    robot, rep, notif = _robot(settings, proc)
    assert robot.run() == ExitCode.FATAL
    assert notif.sent


def test_fatal_aborta_imediatamente(settings):
    robot, rep, _ = _robot(settings, FakeProcess(settings, {"A": ["fatal"], "B": ["ok"]}))
    assert robot.run() == ExitCode.FATAL
    assert "B" not in _status(rep)


def test_falha_ao_iniciar_apps_e_fatal(settings):
    proc = FakeProcess(settings, {"A": ["ok"]}, init_falha=True)
    robot, rep, _ = _robot(settings, proc)
    assert robot.run() == ExitCode.FATAL
    assert proc.inits == settings.max_retries_item + 1
    assert rep.path.exists()  # relatório sai mesmo quando aborta


def test_fila_vazia_nao_abre_aplicacoes(settings):
    proc = FakeProcess(settings, {})
    robot, rep, _ = _robot(settings, proc)
    assert robot.run() == ExitCode.OK
    assert proc.inits == 0
