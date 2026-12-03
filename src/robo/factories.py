"""Composition Root: o ÚNICO lugar que conhece as classes concretas.

Aqui "injetamos as dependências": o processo recebe um WebBrowser pronto,
sem saber se é Selenium ou Playwright. Para adicionar um processo novo, registre
em PROCESSES; para uma lib nova, crie um adapter e registre em build_browser/build_editor.
(Open/Closed: estende sem modificar o framework.)
"""
from robo.adapters.notify.notifiers import EmailNotifier, LogNotifier
from robo.adapters.queue.excel_queue import ExcelQueue
from robo.adapters.reporting.excel_reporter import ExcelReporter
from robo.config import Settings
from robo.core.evidence import EvidenceManager
from robo.core.framework import Robot
from robo.core.interfaces import DesktopEditor, Notifier, WebBrowser
from robo.core.process import BaseProcess

WEB_ENGINES = ("playwright", "selenium")
DESKTOP_ENGINES = ("pywinauto", "pyautogui")


def build_browser(engine: str, settings: Settings, run_id: str) -> WebBrowser:
    # imports dentro da função: só carrega a lib que for usada
    if engine == "playwright":
        from robo.adapters.web.playwright_browser import PlaywrightBrowser
        trace = settings.evidences_dir / run_id / "trace.zip" if settings.playwright_trace else None
        return PlaywrightBrowser(settings.headless, settings.timeout_s, trace)
    if engine == "selenium":
        from robo.adapters.web.selenium_browser import SeleniumBrowser
        return SeleniumBrowser(settings.headless, settings.timeout_s)
    raise ValueError(f"Engine web desconhecida: {engine}")


def build_editor(engine: str, settings: Settings) -> DesktopEditor:
    if engine == "pywinauto":
        from robo.adapters.desktop.pywinauto_editor import PywinautoEditor
        return PywinautoEditor(settings.timeout_s)
    if engine == "pyautogui":
        from robo.adapters.desktop.pyautogui_editor import PyAutoGuiEditor
        return PyAutoGuiEditor(settings.timeout_s)
    raise ValueError(f"Engine desktop desconhecida: {engine}")


def build_process(name: str, engine: str | None, settings: Settings, run_id: str) -> BaseProcess:
    if name == "rpa_challenge":
        from robo.processes.rpa_challenge import RpaChallengeProcess
        return RpaChallengeProcess(settings, build_browser(engine or "playwright", settings, run_id))
    if name == "cadastro_local":
        from robo.processes.cadastro_local.process import CadastroLocalProcess
        return CadastroLocalProcess(settings, build_browser(engine or "playwright", settings, run_id))
    if name == "desktop_notepad":
        from robo.processes.desktop_notepad import DesktopNotepadProcess
        return DesktopNotepadProcess(settings, build_editor(engine or "pywinauto", settings))
    raise ValueError(f"Processo desconhecido: {name}")


PROCESSES = ("rpa_challenge", "cadastro_local", "desktop_notepad")


def build_notifier(settings: Settings) -> Notifier:
    if settings.smtp_host and settings.notify_to:
        return EmailNotifier(settings.smtp_host, settings.smtp_port, settings.smtp_user,
                             settings.smtp_password.get_secret_value(), settings.notify_to)
    return LogNotifier()


def build_robot(name: str, engine: str | None, settings: Settings, run_id: str,
                reset_checkpoint: bool = False) -> Robot:
    process = build_process(name, engine, settings, run_id)
    checkpoint = (settings.data_dir / "checkpoints" / f"{name}.jsonl"
                  if process.use_checkpoint else None)
    return Robot(
        process=process,
        queue_factory=lambda path: ExcelQueue(path, process.id_column, checkpoint, reset_checkpoint),
        reporter=ExcelReporter(settings.reports_dir, name, run_id),
        notifier=build_notifier(settings),
        evidence=EvidenceManager(settings.evidences_dir, run_id),
        settings=settings,
    )
