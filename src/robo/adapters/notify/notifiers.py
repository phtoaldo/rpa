import smtplib
from email.message import EmailMessage

from loguru import logger

from robo.core.interfaces import Notifier


class LogNotifier(Notifier):
    """Padrão em dev: só registra no log. (Em produção: e-mail, Teams, Slack...)"""

    def send(self, subject: str, body: str) -> None:
        logger.warning(f"[ALERTA] {subject}\n{body}")


class EmailNotifier(Notifier):
    def __init__(self, host: str, port: int, user: str, password: str, to: str):
        self.host, self.port, self.user, self.password, self.to = host, port, user, password, to

    def send(self, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, self.user, self.to
        msg.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=30) as smtp:
            smtp.starttls()
            smtp.login(self.user, self.password)
            smtp.send_message(msg)
        logger.info(f"Alerta enviado por e-mail para {self.to}")
