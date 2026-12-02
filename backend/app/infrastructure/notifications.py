import smtplib
from email.message import EmailMessage

from app.config import Settings


class SmtpNotificationSender:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, recipient: str, subject: str, text: str) -> None:
        if not all([self.settings.smtp_host, self.settings.smtp_from_email]):
            raise RuntimeError("SMTP notification delivery is not configured.")
        message = EmailMessage()
        message["From"] = self.settings.smtp_from_email
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(text)
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as client:
            client.starttls()
            if self.settings.smtp_username and self.settings.smtp_password:
                client.login(self.settings.smtp_username, self.settings.smtp_password)
            client.send_message(message)
