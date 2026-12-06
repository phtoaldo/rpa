"""Page Objects do portal fictício da cooperativa (sistema_ficticio/).

Seletores por data-testid: atributo criado só para automação/teste, que o time
de front não muda por motivo visual. Se puder pedir algo ao time do sistema, peça isso.
"""
from robo.core.exceptions import BusinessException, FatalException, SystemException
from robo.core.interfaces import WebBrowser


def tid(name: str) -> str:
    return f'[data-testid="{name}"]'


class LoginPage:
    def __init__(self, browser: WebBrowser, base_url: str):
        self.browser, self.url = browser, f"{base_url}/index.html"

    def login(self, user: str, password: str) -> None:
        self.browser.open(self.url)
        self.browser.fill(tid("usuario"), user)
        self.browser.fill(tid("senha"), password)
        self.browser.click(tid("entrar"))
        found = self.browser.wait_any([tid("form-proposta"), tid("erro-login")])
        if found == tid("erro-login"):
            # Fatal, NÃO System: tentar de novo com senha errada BLOQUEIA o usuário.
            raise FatalException(f"Login recusado: {self.browser.get_text(tid('erro-login'))}")


class PropostaPage:
    def __init__(self, browser: WebBrowser, base_url: str, instabilidade: float):
        self.browser = browser
        self.url = f"{base_url}/proposta.html?instabilidade={instabilidade}"

    def open(self) -> None:
        """Cada item começa de um estado CONHECIDO: abre a tela do zero."""
        self.browser.open(self.url)
        self.browser.wait_visible(tid("form-proposta"))

    def fill(self, cpf: str, nome: str, valor: float, renda: float) -> None:
        self.browser.fill(tid("cpf"), cpf)
        self.browser.fill(tid("nome"), nome)
        self.browser.fill(tid("valor"), f"{valor:.2f}")
        self.browser.fill(tid("renda"), f"{renda:.2f}")

    def submit(self, timeout_s: float) -> str:
        """Envia e devolve o protocolo. Tela pode terminar de 3 jeitos."""
        self.browser.click(tid("btn-enviar"))
        found = self.browser.wait_any(
            [tid("protocolo"), tid("erro-negocio"), tid("erro-sistema")], timeout_s)
        text = self.browser.get_text(found)
        if found == tid("erro-negocio"):
            raise BusinessException(f"Portal recusou: {text}")
        if found == tid("erro-sistema"):
            raise SystemException(f"Portal com erro: {text}")
        return text
