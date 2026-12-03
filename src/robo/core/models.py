from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Any


class Status(StrEnum):
    PENDING = "PENDENTE"
    SUCCESS = "SUCESSO"
    BUSINESS_EXCEPTION = "ERRO_NEGOCIO"
    SYSTEM_EXCEPTION = "ERRO_SISTEMA"


class ExitCode(IntEnum):
    """Código de saída lido pelo agendador/orquestrador para saber como foi a execução."""
    OK = 0
    BUSINESS_EXCEPTIONS = 1   # rodou bem, mas há itens para a área de negócio olhar
    SYSTEM_EXCEPTIONS = 2     # itens falharam por erro técnico mesmo após retentativas
    FATAL = 3                 # execução abortada


@dataclass
class TransactionItem:
    """Um item de trabalho da fila (uma linha da planilha, uma proposta, um boleto...)."""
    id: str
    data: dict[str, Any]
    status: Status = Status.PENDING
    attempts: int = 0
    message: str = ""
    output: dict[str, Any] = field(default_factory=dict)  # resultado (ex.: nº de protocolo)
    duration_s: float = 0.0
