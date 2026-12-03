"""Retentativa fina (de UMA ação: um clique, um preenchimento).

Há dois níveis de retry no framework:
1. Este decorator: repete uma ação curta que falhou por instabilidade momentânea
   (elemento ainda carregando, stale element...). Barato e rápido.
2. O framework (core/framework.py): se o ITEM inteiro falhar com SystemException,
   fecha e reabre as aplicações e coloca o item de novo na fila.

Só se retenta SystemException. BusinessException nunca: o resultado seria o mesmo.
"""
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from robo.core.exceptions import SystemException


def _log_retry(state) -> None:
    logger.warning(
        f"Tentativa {state.attempt_number} de {state.fn.__name__} falhou "
        f"({state.outcome.exception()}); tentando de novo..."
    )


def retry_system(attempts: int = 3, wait_s: float = 0.5):
    return retry(
        retry=retry_if_exception_type(SystemException),
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=wait_s, max=5),  # 0.5s, 1s, 2s... (backoff)
        before_sleep=_log_retry,
        reraise=True,  # na última falha, sobe a exceção original (não um RetryError)
    )
