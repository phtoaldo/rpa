"""Configuração central do robô.

Tudo que muda entre ambientes (homologação x produção, máquina do dev x VM do robô)
vem de variáveis de ambiente / arquivo .env — nunca fixo no código.
"""
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ROBO_", env_file=".env", extra="ignore")

    base_dir: Path = Path.cwd()
    headless: bool = False
    timeout_s: float = 10.0
    max_retries_item: int = 2                 # novas tentativas por item em SystemException
    max_consecutive_system_errors: int = 3    # "disjuntor": aborta se o sistema está fora
    playwright_trace: bool = False

    portal_user: str = "operador"
    portal_password: SecretStr = SecretStr("senha123")  # SecretStr não aparece em logs/print
    portal_port: int = 8765
    portal_instabilidade: float = 0.25

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    notify_to: str = ""

    # Pastas derivadas da base -------------------------------------------------
    @property
    def logs_dir(self) -> Path:
        return self.base_dir / "logs"

    @property
    def reports_dir(self) -> Path:
        return self.base_dir / "reports"

    @property
    def evidences_dir(self) -> Path:
        return self.base_dir / "evidences"

    @property
    def data_dir(self) -> Path:
        return self.base_dir / "data"

    @property
    def output_dir(self) -> Path:
        return self.base_dir / "output"
