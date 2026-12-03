"""Classe base de todo processo (padrão Template Method).

O framework controla O FLUXO (quando iniciar, pegar item, tratar erro, reiniciar).
O processo só implementa O QUE é específico dele. Assim cada robô novo herda
toda a robustez de graça — e cada processo tem uma só responsabilidade (SRP).

Ciclo de vida chamado pelo framework:
    setup()                 1x no início (ex.: subir serviço auxiliar)
    dispatch() -> Path      1x: gera/obtém a planilha de entrada (Dispatcher)
    init_applications()     abre sistemas e faz login (repete após SystemException)
    process_item(item)      para cada item da fila (Performer)
    close_applications()    fecha sistemas (também entre retentativas)
    teardown()              1x no fim, sempre
"""
from abc import ABC, abstractmethod
from pathlib import Path

from robo.config import Settings
from robo.core.models import TransactionItem


class BaseProcess(ABC):
    name: str = "processo"
    id_column: str | None = None   # coluna da planilha usada como id do item
    use_checkpoint: bool = True    # pular itens já finalizados numa execução anterior

    def __init__(self, settings: Settings):
        self.settings = settings

    def setup(self) -> None:
        pass

    @abstractmethod
    def dispatch(self) -> Path: ...

    @abstractmethod
    def init_applications(self) -> None: ...

    @abstractmethod
    def process_item(self, item: TransactionItem) -> None:
        """Processa um item. Preenche item.output com o resultado.
        Deve levantar BusinessException / SystemException conforme o caso."""

    @abstractmethod
    def close_applications(self) -> None: ...

    def capture_evidence(self, prefix: Path) -> list[Path]:
        """Salva print/HTML do estado atual. Nunca deve levantar exceção."""
        return []

    def teardown(self) -> None:
        pass
