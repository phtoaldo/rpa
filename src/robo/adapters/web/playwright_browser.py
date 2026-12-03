"""Adapter Playwright (API síncrona).

Diferenças práticas em relação ao Selenium:
- Auto-wait: fill/click já esperam o elemento estar visível, habilitado e estável.
- Locators são "preguiçosos": resolvidos no momento da ação (menos stale element).
- Tracing: grava um "filme" da execução para depurar (playwright show-trace).
- Não precisa de driver separado (playwright install chromium).
"""
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from robo.core.exceptions import SystemException
from robo.core.interfaces import WebBrowser
from robo.core.retry import retry_system


class PlaywrightBrowser(WebBrowser):
    def __init__(self, headless: bool, timeout_s: float, trace_path: Path | None = None):
        self.headless = headless
        self.timeout_ms = timeout_s * 1000
        self.trace_path = trace_path
        self._pw = self._browser = self._context = self._page = None

    @property
    def page(self):
        if self._page is None:
            raise SystemException("Navegador não iniciado")
        return self._page

    def start(self) -> None:
        try:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=self.headless)
            self._context = self._browser.new_context(viewport={"width": 1366, "height": 900})
            self._context.set_default_timeout(self.timeout_ms)
            if self.trace_path:
                self._context.tracing.start(screenshots=True, snapshots=True)
            self._page = self._context.new_page()
        except PlaywrightError as e:
            self.close()
            raise SystemException(f"Falha ao abrir navegador: {e.message}") from e

    def _run(self, action: str, fn):
        """Traduz erros do Playwright para SystemException."""
        try:
            return fn()
        except PlaywrightTimeout as e:
            raise SystemException(f"Timeout: {action}") from e
        except PlaywrightError as e:
            raise SystemException(f"Falha: {action}: {e.message.splitlines()[0]}") from e

    def open(self, url: str) -> None:
        self._run(f"abrir {url}", lambda: self.page.goto(url))

    @retry_system()
    def fill(self, selector: str, value: object) -> None:
        self._run(f"preencher '{selector}'", lambda: self.page.locator(selector).fill(str(value)))

    @retry_system()
    def click(self, selector: str) -> None:
        self._run(f"clicar '{selector}'", lambda: self.page.locator(selector).click())

    def get_text(self, selector: str) -> str:
        return self._run(f"ler '{selector}'", lambda: self.page.locator(selector).inner_text())

    def is_visible(self, selector: str) -> bool:
        return self.page.locator(selector).first.is_visible()

    def wait_visible(self, selector: str, timeout_s: float | None = None) -> None:
        timeout = timeout_s * 1000 if timeout_s else self.timeout_ms
        self._run(f"esperar '{selector}'",
                  lambda: self.page.locator(selector).first.wait_for(state="visible", timeout=timeout))

    def wait_any(self, selectors: list[str], timeout_s: float | None = None) -> str:
        # Um seletor CSS com vírgula casa com QUALQUER um deles. Cuidado: .first pega o
        # primeiro na ordem do HTML, que pode estar OCULTO. Por isso filtramos os visíveis
        # antes do .first (esse bug foi achado olhando a evidência de erro!).
        timeout = (timeout_s or self.timeout_ms / 1000) * 1000
        combined = self.page.locator(", ".join(selectors)).filter(visible=True).first
        self._run(f"esperar algum de {selectors}",
                  lambda: combined.wait_for(state="visible", timeout=timeout))
        for s in selectors:
            if self.is_visible(s):
                return s
        raise SystemException(f"Nenhum de {selectors} visível")

    def screenshot(self, path: Path) -> Path:
        path = path.with_suffix(".png")
        self.page.screenshot(path=str(path), full_page=True)
        return path

    def page_source(self) -> str:
        return self.page.content()

    def close(self) -> None:
        try:
            if self._context and self.trace_path:
                self.trace_path.parent.mkdir(parents=True, exist_ok=True)
                self._context.tracing.stop(path=str(self.trace_path))
            if self._browser:
                self._browser.close()
        finally:
            if self._pw:
                self._pw.stop()
            self._pw = self._browser = self._context = self._page = None
