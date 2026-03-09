"""
Envía notificaciones de ofertas de empleo por Telegram.
"""
import logging
import requests
from config.settings import TELEGRAM_TOKEN, CHAT_ID, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Envía mensajes formateados a un chat de Telegram."""

    API_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, token: str = TELEGRAM_TOKEN, chat_id: str = CHAT_ID):
        self.token = token
        self.chat_id = chat_id
        self.enabled = bool(token and chat_id)
        if not self.enabled:
            logger.warning(
                "Telegram no configurado. Definí TELEGRAM_TOKEN y TELEGRAM_CHAT_ID en .env"
            )

    def send(self, message: str) -> bool:
        """Envía un mensaje al chat configurado. Devuelve True si fue exitoso."""
        if not self.enabled:
            logger.info("[Telegram deshabilitado] %s", message[:100])
            return False
        try:
            response = requests.post(
                self.API_URL.format(token=self.token),
                json={
                    "chat_id": self.chat_id,
                    "text": message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return True
        except requests.RequestException as exc:
            logger.error("Error enviando a Telegram: %s", exc)
            return False

    def notify_new_job(self, portal: str, title: str, company: str,
                       location: str, url: str, salary: str = ""):
        """Envía una notificación formateada de una oferta nueva."""
        salary_line = f"\n💰 <b>Salario:</b> {salary}" if salary else ""
        msg = (
            f"🆕 <b>Nueva oferta en {portal}</b>\n\n"
            f"📌 <b>{title}</b>\n"
            f"🏢 {company}\n"
            f"📍 {location}"
            f"{salary_line}\n\n"
            f"🔗 <a href=\"{url}\">Ver oferta</a>"
        )
        return self.send(msg)
