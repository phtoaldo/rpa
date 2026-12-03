"""Adapter pywinauto: automação desktop pela ÁRVORE DE CONTROLES do Windows.

Por que preferir pywinauto a PyAutoGUI quando possível:
- Acha o controle pelo que ele É (classe, id), não por onde está na tela.
- Funciona com resolução/posição/tema diferentes.
- set_edit_text escreve via API do Windows: não depende de foco nem de teclado.

Backends:
- "win32": apps Win32 clássicos (Bloco de Notas do Win10, muitos sistemas legados).
- "uia":   apps modernos (WPF, UWP, Electron, Notepad do Win11).
Use o Inspect.exe (Windows SDK) ou Accessibility Insights para descobrir os controles.
"""
from pathlib import Path

from pywinauto import Application
from pywinauto.findwindows import ElementNotFoundError
from pywinauto.timings import TimeoutError as PwaTimeout

from robo.core.exceptions import SystemException
from robo.core.interfaces import DesktopEditor

# IDs de controle do diálogo "Salvar como" padrão do Windows. São iguais em
# qualquer idioma — por isso são melhores que procurar pelo texto "Salvar".
_FILENAME_EDIT_ID = 1001
_IDOK = 1  # id do botão padrão (Salvar/OK) em qualquer diálogo Win32

# Id do item de menu "Arquivo > Salvar Como..." do Bloco de Notas. Descoberto com:
#   [(i.text(), i.item_id()) for i in main.menu().item(0).sub_menu().items()]
_MENU_SAVE_AS = 4
_WM_COMMAND = 0x0111


class PywinautoEditor(DesktopEditor):
    def __init__(self, timeout_s: float):
        self.timeout_s = timeout_s
        self.app: Application | None = None
        self.main = None

    def _guard(self, action: str, fn):
        try:
            return fn()
        except (ElementNotFoundError, PwaTimeout, RuntimeError) as e:
            raise SystemException(f"Falha ao {action}: {e!r}") from e

    def start(self) -> None:
        def _start():
            self.app = Application(backend="win32").start("notepad.exe", timeout=self.timeout_s)
            self.main = self.app.window(class_name="Notepad")
            self.main.wait("ready", timeout=self.timeout_s)
        self._guard("abrir o Bloco de Notas", _start)

    def set_text(self, text: str) -> None:
        self._guard("escrever texto",
                    lambda: self.main.child_window(class_name="Edit").set_edit_text(text))

    def save_as(self, path: Path) -> None:
        def _save():
            # NÃO usamos type_keys("^+s"): falhou de verdade nos testes. Teclado exige a
            # janela em primeiro plano e depende da config da máquina (Ctrl+Shift costuma
            # trocar o layout do teclado no Windows). Mandar o comando de menu por
            # mensagem funciona sem foco, minimizado e em qualquer idioma.
            # post (assíncrono), não send: send travaria esperando o diálogo modal fechar.
            self.main.post_message(_WM_COMMAND, _MENU_SAVE_AS, 0)
            dlg = self.app.window(class_name="#32770")
            dlg.wait("ready", timeout=self.timeout_s)
            dlg.child_window(control_id=_FILENAME_EDIT_ID, class_name="Edit").set_edit_text(str(path))
            # Clicar no botão logo que o diálogo abre falhava de vez em quando (ele ainda
            # está inicializando e ignora o clique). WM_COMMAND/IDOK é o jeito "oficial"
            # de confirmar um diálogo e entra na fila de mensagens dele: sempre funciona.
            dlg.post_message(_WM_COMMAND, _IDOK, 0)
            dlg.wait_not("exists", timeout=self.timeout_s)
        self._guard(f"salvar {path.name}", _save)

    def close(self) -> None:
        if self.app is None:
            return
        try:
            self.main.close()
            self.app.wait_for_process_exit(timeout=5)
        except Exception:  # noqa: BLE001 — se não fechou "por bem", fecha "por mal"
            self.app.kill()
        finally:
            self.app = self.main = None
