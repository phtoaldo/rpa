"""Ponto de entrada do robô.

Exemplos:
    python main.py rpa_challenge --engine selenium
    python main.py cadastro_local --headless
    python main.py desktop_notepad --engine pyautogui
"""
import argparse
import sys
import uuid
from datetime import datetime

from robo.config import Settings
from robo.core.logger import setup_logging
from robo.factories import DESKTOP_ENGINES, PROCESSES, WEB_ENGINES, build_robot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Robôs RPA de referência")
    parser.add_argument("processo", choices=PROCESSES)
    parser.add_argument("--engine", choices=WEB_ENGINES + DESKTOP_ENGINES,
                        help="lib de automação (padrão: playwright na web, pywinauto no desktop)")
    parser.add_argument("--headless", action="store_true", help="navegador sem janela")
    parser.add_argument("--reset-checkpoint", action="store_true",
                        help="reprocessa itens já finalizados em execuções anteriores")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    settings = Settings()
    if args.headless:
        settings = settings.model_copy(update={"headless": True})

    # run_id: identifica ESTA execução em logs, relatório e evidências
    run_id = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}"
    setup_logging(settings.logs_dir, run_id, args.processo, args.log_level)

    robot = build_robot(args.processo, args.engine, settings, run_id, args.reset_checkpoint)
    return int(robot.run())


if __name__ == "__main__":
    sys.exit(main())
