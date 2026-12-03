"""Processo 2: cadastro de propostas de crédito no portal fictício.

Mostra o dia a dia de RPA em banco/cooperativa:
- login com credencial vinda do .env (senha errada = Fatal, para não bloquear o usuário);
- validação de regra ANTES de ir ao sistema (BusinessException);
- sistema instável que às vezes dá 503 ou trava (SystemException -> retry);
- recusa do próprio sistema (CPF com proposta em análise -> BusinessException);
- protocolo capturado e devolvido no relatório.
"""
from pathlib import Path

from robo.core.evidence import capture_web_evidence
from robo.core.interfaces import WebBrowser
from robo.core.models import TransactionItem
from robo.core.process import BaseProcess
from robo.pages.portal_pages import LoginPage, PropostaPage
from robo.processes.cadastro_local.data import generate_input
from robo.processes.cadastro_local.portal_server import PortalServer
from robo.processes.cadastro_local.rules import to_float, validar_proposta
from robo.utils.cpf import format_cpf, normalize_cpf

PORTAL_DIR = Path(__file__).resolve().parents[4] / "sistema_ficticio"


class CadastroLocalProcess(BaseProcess):
    name = "cadastro_local"
    id_column = "id_proposta"  # id do item NÃO é o CPF: relatório/log sem dado pessoal

    def __init__(self, settings, browser: WebBrowser):
        super().__init__(settings)
        self.browser = browser
        self.server = PortalServer(PORTAL_DIR, settings.portal_port)

    def setup(self) -> None:
        self.server.start()

    def dispatch(self) -> Path:
        path = self.settings.data_dir / "input" / "propostas.xlsx"
        return path if path.exists() else generate_input(path)

    def init_applications(self) -> None:
        self.browser.start()
        LoginPage(self.browser, self.server.base_url).login(
            self.settings.portal_user, self.settings.portal_password.get_secret_value())

    def process_item(self, item: TransactionItem) -> None:
        d = item.data
        cpf = normalize_cpf(d["cpf"])
        valor, renda = to_float(d["valor"]), to_float(d["renda"])
        validar_proposta(cpf, valor, renda)  # levanta BusinessException

        page = PropostaPage(self.browser, self.server.base_url, self.settings.portal_instabilidade)
        page.open()
        page.fill(format_cpf(cpf), str(d["nome"]).strip(), valor, renda)
        item.output["protocolo"] = page.submit(timeout_s=self.settings.timeout_s)

    def close_applications(self) -> None:
        self.browser.close()

    def capture_evidence(self, prefix: Path) -> list[Path]:
        return capture_web_evidence(self.browser, prefix)

    def teardown(self) -> None:
        self.server.stop()
