"""Contratos (abstrações) do framework.

Princípio da Inversão de Dependência (o "D" do SOLID): o framework e os processos
dependem DESTAS abstrações, não de Selenium/Playwright/pywinauto diretamente.
Trocar Selenium por Playwright = trocar o adapter, sem mexer na regra de negócio.

Interface Segregation (o "I"): interfaces pequenas e específicas — quem só precisa
notificar não depende de uma interface gigante.
"""
from abc import ABC, abstractmethod
from pathlib import Path

from robo.core.models import TransactionItem


class WebBrowser(ABC):
    """Navegador web. Seletores são sempre CSS (funcionam igual nas duas libs)."""

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def open(self, url: str) -> None: ...

    @abstractmethod
    def fill(self, selector: str, value: object) -> None: ...

    @abstractmethod
    def click(self, selector: str) -> None: ...

    @abstractmethod
    def get_text(self, selector: str) -> str: ...

    @abstractmethod
    def is_visible(self, selector: str) -> bool: ...

    @abstractmethod
    def wait_visible(self, selector: str, timeout_s: float | None = None) -> None: ...

    @abstractmethod
    def wait_any(self, selectors: list[str], timeout_s: float | None = None) -> str:
        """Espera o PRIMEIRO seletor visível entre vários e retorna qual foi.
        Essencial para telas que podem terminar em sucesso OU erro."""

    @abstractmethod
    def screenshot(self, path: Path) -> Path: ...

    @abstractmethod
    def page_source(self) -> str: ...

    @abstractmethod
    def close(self) -> None: ...


class DesktopEditor(ABC):
    """Editor de texto desktop (Bloco de Notas no exemplo)."""

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def set_text(self, text: str) -> None: ...

    @abstractmethod
    def save_as(self, path: Path) -> None: ...

    @abstractmethod
    def close(self) -> None: ...


class TransactionQueue(ABC):
    @abstractmethod
    def get_next(self) -> TransactionItem | None: ...

    @abstractmethod
    def requeue(self, item: TransactionItem) -> None:
        """Devolve o item para o fim da fila (nova tentativa)."""

    @abstractmethod
    def mark_done(self, item: TransactionItem) -> None:
        """Item chegou a um status final."""


class Reporter(ABC):
    @abstractmethod
    def add(self, item: TransactionItem) -> None: ...

    @abstractmethod
    def save(self) -> Path: ...


class Notifier(ABC):
    @abstractmethod
    def send(self, subject: str, body: str) -> None: ...
