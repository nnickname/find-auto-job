"""
Helper para scraping de SPAs usando Playwright (headless Chromium).
Usado por Bumeran y Trabajando.com que requieren JavaScript para renderizar ofertas.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.sync_api import sync_playwright
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    pass


def is_playwright_available() -> bool:
    return _PLAYWRIGHT_AVAILABLE


def fetch_rendered_html(url: str, wait_selector: str = "body",
                        timeout: int = 15000) -> Optional[str]:
    """Carga una URL con Chromium headless y devuelve el HTML renderizado.

    Args:
        url: URL a cargar.
        wait_selector: Selector CSS a esperar antes de extraer HTML.
        timeout: Timeout en ms para esperar el selector.

    Returns:
        HTML renderizado como string, o None si falla.
    """
    if not _PLAYWRIGHT_AVAILABLE:
        logger.warning("Playwright no está instalado. pip install playwright && python -m playwright install chromium")
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                locale="es-419",
            )
            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            try:
                page.wait_for_selector(wait_selector, timeout=timeout)
            except Exception:
                logger.debug("Selector '%s' no encontrado, usando HTML actual", wait_selector)
            html = page.content()
            browser.close()
            return html
    except Exception as exc:
        logger.error("Error en Playwright cargando %s: %s", url, exc)
        return None
