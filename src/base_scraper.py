"""
Clase base abstracta para todos los scrapers.
Cada portal LATAM debe heredar de BaseScraper e implementar los métodos abstractos.
"""
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from config.settings import USER_AGENT, REQUEST_TIMEOUT
from src.db_manager import DatabaseManager
from src.telegram_notifier import TelegramNotifier
from src.job_matcher import score_job

logger = logging.getLogger(__name__)


@dataclass
class JobOffer:
    """Representa una oferta de empleo estandarizada."""
    portal: str
    title: str
    company: str
    location: str
    url: str
    description: str = ""
    salary: str = ""


class BaseScraper(ABC):
    """
    Cada scraper de portal LATAM hereda de esta clase e implementa:
      - build_search_url(keyword, page)
      - parse_job_listings(soup) -> List[JobOffer]
    """

    def __init__(self, config: BaseConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "es-419,es;q=0.9,en;q=0.8",
        })
        self.db = DatabaseManager()
        self.notifier = TelegramNotifier()

    # ── Métodos abstractos ────────────────────────────────
    @abstractmethod
    def build_search_url(self, keyword: str, page: int) -> str:
        """Construye la URL de búsqueda para un keyword y página."""

    @abstractmethod
    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        """Extrae las ofertas de empleo del HTML parseado."""

    # ── Métodos concretos ─────────────────────────────────
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """Descarga y parsea una página. Devuelve None si falla."""
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")
        except requests.RequestException as exc:
            logger.error("[%s] Error descargando %s: %s",
                         self.config.portal_name, url, exc)
            return None

    def run(self) -> List[JobOffer]:
        """Ejecuta el scraping completo: todas las keywords × páginas."""
        all_new_jobs: List[JobOffer] = []
        portal = self.config.portal_name

        logger.info("═" * 50)
        logger.info("Iniciando scraping de %s", portal)
        logger.info("═" * 50)

        for keyword in self.config.keywords:
            for page in range(1, self.config.pages_to_scrape + 1):
                url = self.build_search_url(keyword, page)
                logger.info("[%s] keyword='%s' página=%d → %s",
                            portal, keyword, page, url)

                soup = self.fetch_page(url)
                if soup is None:
                    continue

                jobs = self.parse_job_listings(soup)
                logger.info("[%s] %d ofertas encontradas", portal, len(jobs))

                for job in jobs:
                    result = score_job(
                        title=job.title, company=job.company,
                        description=job.description, location=job.location,
                        salary=job.salary,
                    )
                    is_new = self.db.save_job(
                        portal=job.portal,
                        title=job.title,
                        company=job.company,
                        location=job.location,
                        url=job.url,
                        description=job.description,
                        salary=job.salary,
                        score=result["score"],
                    )
                    if is_new:
                        all_new_jobs.append(job)
                        self.notifier.notify_new_job(
                            portal=job.portal,
                            title=job.title,
                            company=job.company,
                            location=job.location,
                            url=job.url,
                            salary=job.salary,
                        )

                time.sleep(self.config.delay_between_requests)

        logger.info("[%s] Total nuevas ofertas: %d", portal, len(all_new_jobs))
        return all_new_jobs
