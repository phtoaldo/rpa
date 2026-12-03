"""Adapter Selenium.

Regras de ouro aplicadas aqui:
- NUNCA time.sleep para esperar tela: use WebDriverWait (espera explícita).
- Toda exceção da lib vira SystemException -> o resto do robô não conhece Selenium.
- Ações curtas (click/fill) têm retry fino para StaleElement/ElementClickIntercepted.
"""
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from robo.core.exceptions import SystemException
from robo.core.interfaces import WebBrowser
from robo.core.retry import retry_system


class SeleniumBrowser(WebBrowser):
    def __init__(self, headless: bool, timeout_s: float):
        self.headless = headless
        self.timeout_s = timeout_s
        self._driver: webdriver.Chrome | None = None

    @property
    def driver(self) -> webdriver.Chrome:
        if self._driver is None:
            raise SystemException("Navegador não iniciado")
        return self._driver

    def start(self) -> None:
        opts = webdriver.ChromeOptions()
        if self.headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1366,900")
        opts.add_argument("--disable-notifications")
        try:
            # Selenium Manager baixa o chromedriver certo automaticamente (Selenium 4.6+)
            self._driver = webdriver.Chrome(options=opts)
            self._driver.set_page_load_timeout(self.timeout_s * 3)
        except WebDriverException as e:
            raise SystemException(f"Falha ao abrir Chrome: {e.msg}") from e

    def _wait(self, condition, selector: str, timeout_s: float | None = None):
        try:
            return WebDriverWait(self.driver, timeout_s or self.timeout_s).until(
                condition((By.CSS_SELECTOR, selector)))
        except TimeoutException as e:
            raise SystemException(f"Timeout esperando '{selector}'") from e

    def open(self, url: str) -> None:
        """Abre a URL.

        Pegadinha real (achada pela evidência de erro + teste isolado): no Chrome
        atual, driver.get() para a MESMA URL que já está aberta deixa a página sem
        receber digitação — send_keys "funciona" mas o campo fica vazio, sem erro.
        Passar por about:blank antes resolve. Moral: valide o resultado das ações.
        """
        try:
            if self.driver.current_url == url:
                self.driver.get("about:blank")
            self.driver.get(url)
        except WebDriverException as e:
            raise SystemException(f"Falha ao abrir {url}: {e.msg}") from e

    @retry_system()
    def fill(self, selector: str, value: object) -> None:
        try:
            el = self._wait(EC.element_to_be_clickable, selector)
            el.clear()
            el.send_keys(str(value))
            # Confere o que ficou no campo: falha silenciosa vira erro explícito (e retentável).
            # Obs.: campos com máscara (ex.: CPF formatado pelo JS) podem exigir comparar só dígitos.
            if el.get_attribute("value") != str(value):
                raise SystemException(f"Campo '{selector}' não recebeu o valor digitado")
        except WebDriverException as e:
            raise SystemException(f"Falha ao preencher '{selector}': {e.msg}") from e

    @retry_system()
    def click(self, selector: str) -> None:
        try:
            self._wait(EC.element_to_be_clickable, selector).click()
        except WebDriverException as e:
            raise SystemException(f"Falha ao clicar '{selector}': {e.msg}") from e

    def get_text(self, selector: str) -> str:
        return self._wait(EC.visibility_of_element_located, selector).text

    def is_visible(self, selector: str) -> bool:
        try:
            return any(e.is_displayed() for e in self.driver.find_elements(By.CSS_SELECTOR, selector))
        except WebDriverException:
            return False  # elemento sumiu durante a checagem (stale)

    def wait_visible(self, selector: str, timeout_s: float | None = None) -> None:
        self._wait(EC.visibility_of_element_located, selector, timeout_s)

    def wait_any(self, selectors: list[str], timeout_s: float | None = None) -> str:
        deadline = time.monotonic() + (timeout_s or self.timeout_s)
        while time.monotonic() < deadline:
            for s in selectors:
                if self.is_visible(s):
                    return s
            time.sleep(0.2)  # polling curto: aqui o sleep é aceitável
        raise SystemException(f"Timeout: nenhum de {selectors} apareceu")

    def screenshot(self, path: Path) -> Path:
        path = path.with_suffix(".png")
        self.driver.save_screenshot(str(path))
        return path

    def page_source(self) -> str:
        return self.driver.page_source

    def close(self) -> None:
        if self._driver is not None:
            try:
                self._driver.quit()  # quit() encerra o chromedriver; close() só a aba
            finally:
                self._driver = None
