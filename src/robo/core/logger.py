"""Logging estruturado com loguru.

- Console colorido para quem acompanha.
- Arquivo .log por execução (legível por humanos).
- robo.jsonl (JSON por linha) para ferramentas de monitoramento (Grafana/ELK/Splunk...).
- Todo registro carrega run_id e item_id -> rastreabilidade/auditoria.
- LGPD: CPFs são mascarados antes de qualquer registro ser gravado.
"""
import re
import sys
from pathlib import Path

from loguru import logger

_CPF_RE = re.compile(r"(?<!\d)(\d{3})\.?(\d{3})\.?(\d{3})-?(\d{2})(?!\d)")


def mask_sensitive(text: str) -> str:
    """'123.456.789-09' / '12345678909' -> '***.456.789-**'"""
    return _CPF_RE.sub(lambda m: f"***.{m.group(2)}.{m.group(3)}-**", text)


def _patcher(record) -> None:
    record["message"] = mask_sensitive(record["message"])


def setup_logging(logs_dir: Path, run_id: str, process_name: str, level: str = "INFO") -> Path:
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.configure(
        extra={"run_id": run_id, "process": process_name, "item_id": "-"},
        patcher=_patcher,
    )
    # diagnose=False: o traceback NÃO mostra valores de variáveis (poderiam conter
    # CPF, saldo, senha...). Em dev, pode ligar para depurar.
    logger.add(
        sys.stderr,
        level=level,
        diagnose=False,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{extra[item_id]}</cyan> | {message}",
    )
    run_log = logs_dir / f"{process_name}_{run_id}.log"
    logger.add(
        run_log,
        level="DEBUG",
        diagnose=False,
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {extra[run_id]} | "
        "{extra[item_id]} | {name}:{function}:{line} | {message}",
    )
    logger.add(logs_dir / "robo.jsonl", level="INFO", serialize=True, encoding="utf-8", diagnose=False,
               rotation="10 MB", retention=10)
    return run_log
