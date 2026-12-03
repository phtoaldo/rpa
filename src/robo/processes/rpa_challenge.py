"""Processo 1: RPA Challenge (rpachallenge.com).

Lê a planilha oficial do desafio e preenche o formulário 10 vezes; os campos
mudam de posição a cada rodada. Roda com --engine selenium ou playwright
SEM mudar nada aqui: o processo só conhece a interface WebBrowser.
"""
import urllib.request
from pathlib import Path

from loguru import logger

from robo.core.evidence import capture_web_evidence
from robo.core.exceptions import SystemException
from robo.core.interfaces import WebBrowser
from robo.core.models import TransactionItem
from robo.core.process import BaseProcess
from robo.pages.rpa_challenge_page import RpaChallengePage


class RpaChallengeProcess(BaseProcess):
    name = "rpa_challenge"
    use_checkpoint = False  # o desafio precisa das 10 linhas na mesma sessão

    def __init__(self, settings, browser: WebBrowser):
        super().__init__(settings)
        self.browser = browser
        self.page = RpaChallengePage(browser)

    def dispatch(self) -> Path:
        path = self.settings.data_dir / "input" / "challenge.xlsx"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            logger.info("Baixando planilha do desafio...")
            try:
                # Alguns sites recusam (403) o User-Agent padrão do Python
                req = urllib.request.Request(RpaChallengePage.EXCEL_URL,
                                             headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    path.write_bytes(r.read())
            except OSError as e:
                raise SystemException(f"Falha ao baixar a planilha: {e}") from e
        return path

    def init_applications(self) -> None:
        self.browser.start()
        self.page.open_and_start()

    def process_item(self, item: TransactionItem) -> None:
        self.page.submit_record(item.data)
        if result := self.page.result_text():
            item.output["resultado"] = result
            logger.info(f"Resultado do desafio: {result}")

    def close_applications(self) -> None:
        self.browser.close()

    def capture_evidence(self, prefix: Path) -> list[Path]:
        return capture_web_evidence(self.browser, prefix)
