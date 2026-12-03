"""Page Object da tela do RPA Challenge.

Page Object = uma classe por tela, com os seletores e ações daquela tela.
Se o site mudar, você conserta AQUI e todos os processos que usam a tela voltam a funcionar.

Atenção ao seletor: os inputs têm id ALEATÓRIO (muda a cada carregamento) e
mudam de posição a cada rodada. O atributo estável é ng-reflect-name.
Nunca use XPath absoluto (/html/body/div[2]/...) — quebra com qualquer mudança.
"""
from robo.core.interfaces import WebBrowser


class RpaChallengePage:
    URL = "https://rpachallenge.com/"
    EXCEL_URL = "https://rpachallenge.com/assets/downloadFiles/challenge.xlsx"

    START = "button.uiColorButton"
    SUBMIT = "input[type=submit]"
    RESULT = ".congratulations .message2"

    # coluna da planilha -> nome estável do campo
    FIELDS = {
        "First Name": "labelFirstName",
        "Last Name": "labelLastName",
        "Company Name": "labelCompanyName",
        "Role in Company": "labelRole",
        "Address": "labelAddress",
        "Email": "labelEmail",
        "Phone Number": "labelPhone",
    }

    def __init__(self, browser: WebBrowser):
        self.browser = browser

    def open_and_start(self) -> None:
        self.browser.open(self.URL)
        self.browser.click(self.START)

    def submit_record(self, record: dict) -> None:
        for column, name in self.FIELDS.items():
            self.browser.fill(f'input[ng-reflect-name="{name}"]', record[column])
        self.browser.click(self.SUBMIT)

    def result_text(self) -> str | None:
        if self.browser.is_visible(self.RESULT):
            return self.browser.get_text(self.RESULT)
        return None
