"""Evidências de erro: print de tela (+ HTML na web) com nome rastreável.

Em auditoria (comum em instituição financeira) e em suporte, "deu erro" não basta:
precisa provar o que o robô viu no momento da falha.
"""
import re
from datetime import datetime
from pathlib import Path


class EvidenceManager:
    def __init__(self, base_dir: Path, run_id: str):
        self.dir = base_dir / run_id

    def prefix_for(self, item_id: str, attempt: int) -> Path:
        """Caminho base (sem extensão) onde o processo deve salvar a evidência."""
        self.dir.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^\w\-]", "_", item_id)
        stamp = datetime.now().strftime("%H%M%S")
        return self.dir / f"{safe_id}_t{attempt}_{stamp}"


def capture_web_evidence(browser, prefix: Path) -> list[Path]:
    """Print + HTML da página. O HTML ajuda a ver por que um seletor não casou."""
    files = [browser.screenshot(prefix)]
    html = prefix.with_suffix(".html")
    html.write_text(browser.page_source(), encoding="utf-8")
    files.append(html)
    return files


def capture_screen_evidence(prefix: Path) -> list[Path]:
    """Print da tela inteira (desktop)."""
    import pyautogui  # import tardio: só carrega se for usado
    path = prefix.with_suffix(".png")
    pyautogui.screenshot(str(path))
    return [path]
