"""Máquina de estados do robô (inspirada no REFramework do UiPath).

    INIT ──falha──> END (FATAL)
     │
     ▼
    GET TRANSACTION ──fila vazia──> END
     │       ▲
     ▼       │
    PROCESS ─┘   sucesso / BusinessException -> próximo item
                 SystemException -> evidência, reinicia apps, item volta à fila
                 N SystemExceptions seguidas -> aborta (disjuntor)
"""
import time
import traceback

from loguru import logger

from robo.config import Settings
from robo.core.evidence import EvidenceManager
from robo.core.exceptions import BusinessException, FatalException
from robo.core.interfaces import Notifier, Reporter, TransactionQueue
from robo.core.models import ExitCode, Status, TransactionItem
from robo.core.process import BaseProcess


class Robot:
    def __init__(
        self,
        process: BaseProcess,
        queue_factory,                # callable(input_path) -> TransactionQueue
        reporter: Reporter,
        notifier: Notifier,
        evidence: EvidenceManager,
        settings: Settings,
    ):
        self.process = process
        self.queue_factory = queue_factory
        self.reporter = reporter
        self.notifier = notifier
        self.evidence = evidence
        self.settings = settings
        self.counts = {s: 0 for s in Status}
        self._consecutive_system_errors = 0

    # ------------------------------------------------------------------ fluxo
    def run(self) -> ExitCode:
        start = time.perf_counter()
        logger.info(f"=== Início da execução: {self.process.name} ===")
        fatal: str | None = None
        try:
            self.process.setup()
            queue: TransactionQueue = self.queue_factory(self.process.dispatch())
            item = queue.get_next()
            if item is None:
                logger.info("Fila vazia: nada a processar (aplicações não serão abertas)")
            else:
                self._init_applications()
            while item is not None:
                self._process(item, queue)                          # PROCESS
                item = queue.get_next()                             # GET TRANSACTION
        except FatalException as e:
            fatal = str(e)
            logger.critical(f"Execução abortada: {e}")
        except Exception as e:  # noqa: BLE001 — último recurso: nada derruba o robô sem relatório
            fatal = f"Erro inesperado: {e!r}"
            logger.opt(exception=True).critical(fatal)
        finally:                                                    # END
            self._safe(self.process.close_applications, "fechar aplicações")
            self._safe(self.process.teardown, "teardown")
            report = self._safe(self.reporter.save, "salvar relatório")
            exit_code = self._finish(fatal, time.perf_counter() - start, report)
        return exit_code

    # ------------------------------------------------------------ inicializar
    def _init_applications(self) -> None:
        tries = self.settings.max_retries_item + 1
        for attempt in range(1, tries + 1):
            try:
                logger.info("Iniciando aplicações...")
                self.process.init_applications()
                return
            except FatalException:
                raise
            except Exception as e:  # noqa: BLE001
                logger.error(f"Falha ao iniciar aplicações ({attempt}/{tries}): {e}")
                self._safe(self.process.close_applications, "fechar aplicações")
                if attempt == tries:
                    raise FatalException(f"Não foi possível iniciar as aplicações: {e}") from e
                time.sleep(2 * attempt)

    # -------------------------------------------------------------- processar
    def _process(self, item: TransactionItem, queue: TransactionQueue) -> None:
        item.attempts += 1
        t0 = time.perf_counter()
        with logger.contextualize(item_id=item.id):
            logger.info(f"Processando (tentativa {item.attempts})")
            try:
                self.process.process_item(item)
                item.status, item.message = Status.SUCCESS, "OK"
                self._consecutive_system_errors = 0
                logger.success(f"Sucesso {item.output or ''}")
            except BusinessException as e:
                # Regra de negócio: o sistema respondeu, então não conta para o disjuntor.
                item.status, item.message = Status.BUSINESS_EXCEPTION, str(e)
                self._consecutive_system_errors = 0
                logger.warning(f"Exceção de negócio: {e}")
            except FatalException:
                raise
            except Exception as e:  # noqa: BLE001 — SystemException e qualquer inesperada
                item.duration_s += time.perf_counter() - t0
                if self._handle_system_error(item, e, queue):
                    return  # voltou para a fila; ainda não é status final
            item.duration_s += time.perf_counter() - t0
            self._finalize(item, queue)

    def _finalize(self, item: TransactionItem, queue: TransactionQueue) -> None:
        queue.mark_done(item)
        self.reporter.add(item)
        self.counts[item.status] += 1

    def _handle_system_error(self, item: TransactionItem, error: Exception,
                             queue: TransactionQueue) -> bool:
        """Retorna True se o item foi recolocado na fila."""
        self._consecutive_system_errors += 1
        logger.error(f"Exceção de sistema: {error!r}")
        logger.debug(traceback.format_exc())
        prefix = self.evidence.prefix_for(item.id, item.attempts)
        files = self._safe(lambda: self.process.capture_evidence(prefix), "capturar evidência") or []
        for f in files:
            logger.info(f"Evidência salva: {f}")

        if self._consecutive_system_errors >= self.settings.max_consecutive_system_errors:
            item.status, item.message = Status.SYSTEM_EXCEPTION, str(error)
            self._finalize(item, queue)
            raise FatalException(
                f"{self._consecutive_system_errors} erros de sistema seguidos — "
                "sistema provavelmente indisponível"
            )

        # Estado desconhecido após erro técnico: fecha tudo e reabre do zero.
        self._safe(self.process.close_applications, "fechar aplicações")
        try:
            self._init_applications()
        except FatalException:
            item.status, item.message = Status.SYSTEM_EXCEPTION, str(error)
            self._finalize(item, queue)
            raise

        if item.attempts <= self.settings.max_retries_item:
            logger.info(f"Item volta para a fila (tentativa {item.attempts} de "
                        f"{self.settings.max_retries_item + 1})")
            queue.requeue(item)
            return True
        item.status, item.message = Status.SYSTEM_EXCEPTION, str(error)
        return False

    # ----------------------------------------------------------------- final
    def _finish(self, fatal: str | None, elapsed: float, report) -> ExitCode:
        total = sum(self.counts.values())
        resumo = (
            f"Processo: {self.process.name}\n"
            f"Itens finalizados: {total}\n"
            f"  Sucesso: {self.counts[Status.SUCCESS]}\n"
            f"  Erro de negócio: {self.counts[Status.BUSINESS_EXCEPTION]}\n"
            f"  Erro de sistema: {self.counts[Status.SYSTEM_EXCEPTION]}\n"
            f"Tempo total: {elapsed:.1f}s\n"
            f"Relatório: {report}"
        )
        if fatal:
            code = ExitCode.FATAL
            resumo = f"ABORTADO: {fatal}\n{resumo}"
        elif self.counts[Status.SYSTEM_EXCEPTION]:
            code = ExitCode.SYSTEM_EXCEPTIONS
        elif self.counts[Status.BUSINESS_EXCEPTION]:
            code = ExitCode.BUSINESS_EXCEPTIONS
        else:
            code = ExitCode.OK
        logger.info("=== Fim da execução ===\n" + resumo)
        if code in (ExitCode.FATAL, ExitCode.SYSTEM_EXCEPTIONS):
            self._safe(lambda: self.notifier.send(
                f"[ROBÔ {self.process.name}] {code.name}", resumo), "notificar")
        logger.info(f"Código de saída: {int(code)} ({code.name})")
        return code

    @staticmethod
    def _safe(fn, what: str):
        """Executa limpeza/relatório sem deixar uma falha esconder a falha original."""
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            logger.error(f"Falha ao {what}: {e!r}")
            return None
