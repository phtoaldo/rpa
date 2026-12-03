"""Adapter PyAutoGUI: automação "como um humano" — teclado, mouse e imagem.

Use quando NÃO há como acessar os controles (Citrix/RDP, app que só desenha
pixels, jogos, alguns sistemas legados). Desvantagens: depende de foco da
janela, resolução, tema e de ninguém mexer no mouse durante a execução.

Boas práticas aplicadas:
- FAILSAFE: levar o mouse ao canto superior esquerdo aborta o robô.
- Texto via área de transferência: pyautogui.write NÃO digita acentos (ç, ã...).
- Atalhos de teclado em vez de coordenadas fixas sempre que possível.
- Esperar a janela aparecer em vez de sleep fixo.
"""
import subprocess
import time
from pathlib import Path

import pyautogui
import pygetwindow as gw
import pyperclip

from robo.core.exceptions import SystemException
from robo.core.interfaces import DesktopEditor

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.15  # pausa entre cada comando: dá tempo da UI reagir

_MAIN_TITLES = ("Sem título - Bloco de Notas", "Untitled - Notepad")
_SAVE_TITLES = ("Salvar como", "Save As")


def wait_window(titles: tuple[str, ...], timeout_s: float):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        for w in gw.getAllWindows():
            if w.title in titles:
                return w
        time.sleep(0.2)
    raise SystemException(f"Janela {titles} não apareceu em {timeout_s}s")


def activate(win) -> None:
    try:
        win.activate()
    except gw.PyGetWindowException:
        pass  # bug conhecido do pygetwindow: às vezes acusa erro mas ativa
    time.sleep(0.3)


def click_image(image_path: Path, confidence: float = 0.9, timeout_s: float = 10) -> None:
    """Exemplo de clique por reconhecimento de imagem (requer opencv-python).
    confidence < 1 tolera pequenas diferenças de renderização.
    Guarde os recortes (.png) versionados junto do robô, tirados na resolução da VM."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            pos = pyautogui.locateCenterOnScreen(str(image_path), confidence=confidence)
        except pyautogui.ImageNotFoundException:
            pos = None
        if pos:
            pyautogui.click(pos)
            return
        time.sleep(0.5)
    raise SystemException(f"Imagem {image_path.name} não encontrada na tela")


class PyAutoGuiEditor(DesktopEditor):
    def __init__(self, timeout_s: float):
        self.timeout_s = timeout_s
        self.proc: subprocess.Popen | None = None
        self.win = None

    def start(self) -> None:
        self.proc = subprocess.Popen(["notepad.exe"])
        self.win = wait_window(_MAIN_TITLES, self.timeout_s)
        activate(self.win)

    def set_text(self, text: str) -> None:
        activate(self.win)
        # Documento novo (o anterior já foi salvo, então não pergunta nada).
        # Assim o Ctrl+S do save_as sempre abre o "Salvar como".
        pyautogui.hotkey("ctrl", "n")
        wait_window(_MAIN_TITLES, self.timeout_s)
        pyautogui.hotkey("ctrl", "a")
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")

    def save_as(self, path: Path) -> None:
        activate(self.win)
        # Ctrl+S em documento sem nome abre "Salvar como". NÃO usamos Ctrl+Shift+S:
        # nos testes o Windows engoliu a combinação (Ctrl+Shift troca o layout do
        # teclado em muitas máquinas). Atalho de teclado depende da config da máquina!
        pyautogui.hotkey("ctrl", "s")
        dlg = wait_window(_SAVE_TITLES, self.timeout_s)
        activate(dlg)
        pyperclip.copy(str(path))
        pyautogui.hotkey("ctrl", "a")
        pyautogui.hotkey("ctrl", "v")
        pyautogui.press("enter")
        deadline = time.monotonic() + self.timeout_s
        while any(w.title in _SAVE_TITLES for w in gw.getAllWindows()):
            if time.monotonic() > deadline:
                raise SystemException("Diálogo 'Salvar como' não fechou")
            time.sleep(0.2)
        # Depois de salvo, o título muda para "<arquivo> - Bloco de Notas". Cuidado: com
        # "ocultar extensões" ligado no Windows, o título vem SEM o .txt. Por isso
        # comparamos pelo começo do nome (stem). Quem valida de verdade é o processo.
        deadline = time.monotonic() + self.timeout_s
        while not any(t.startswith(path.stem) for t in gw.getAllTitles()):
            if time.monotonic() > deadline:
                raise SystemException(f"Título não mudou para {path.stem} após salvar")
            time.sleep(0.2)

    def close(self) -> None:
        if self.proc is None:
            return
        try:
            if self.win:
                activate(self.win)
                pyautogui.hotkey("alt", "f4")
            self.proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            self.proc.kill()  # nunca deixar processo órfão na máquina do robô
        finally:
            self.proc = self.win = None
