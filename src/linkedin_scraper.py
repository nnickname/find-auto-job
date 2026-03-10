"""
Scraper para LinkedIn Jobs (Guest API pública, sin autenticación).
Usa el endpoint público de LinkedIn que devuelve HTML con las ofertas.
Endpoint: linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search
10 resultados por página.

Verificado contra HTML real (marzo 2026).
"""
import logging
import re
import time
from dataclasses import dataclass, field
from typing import List
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from src.base_scraper import BaseScraper, JobOffer
from src.job_matcher import score_job

logger = logging.getLogger(__name__)

# LinkedIn usa nombres de ubicación, no códigos de país
LOCATION_MAP = {
    "ar": "Argentina",
    "mx": "Mexico",
    "co": "Colombia",
    "cl": "Chile",
    "pe": "Peru",
    "ec": "Ecuador",
    "remote": "Remote",
}


@dataclass
class LinkedInConfig(BaseConfig):
    portal_name: str = "LinkedIn"
    base_url: str = "https://www.linkedin.com"
    country: str = "ar"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "fullstack", "software"
    ])
    pages_to_scrape: int = 3
    delay_between_requests: float = 3.0  # Ser respetuoso con LinkedIn


class LinkedInScraper(BaseScraper):
    """Scraper para LinkedIn Jobs usando la API guest pública.

    Estructura HTML real (verificada marzo 2026):
    ─ <li>
      └─ <div class="base-search-card job-search-card" data-entity-urn="urn:li:jobPosting:{id}">
          ├─ <a class="base-card__full-link" href="https://{cc}.linkedin.com/jobs/view/{slug}-{id}">
          │   └─ <span class="sr-only">Título del puesto</span>
          ├─ <div class="base-search-card__info">
          │   ├─ <h3 class="base-search-card__title">Título del puesto</h3>
          │   ├─ <h4 class="base-search-card__subtitle">
          │   │   └─ <a class="hidden-nested-link">Nombre Empresa</a>
          │   └─ <div class="base-search-card__metadata">
          │       ├─ <span class="job-search-card__location">Ciudad y alrededores</span>
          │       ├─ <span class="job-search-card__salary-info">Rango salarial</span>  (opcional)
          │       └─ <time class="job-search-card__listdate" datetime="2026-03-03">Hace X días</time>
    """

    def __init__(self, config: LinkedInConfig):
        super().__init__(config)
        # LinkedIn necesita headers realistas
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9",
            "Accept-Language": "es-419,es;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
        })

    def build_search_url(self, keyword: str, page: int) -> str:
        """Construye la URL del endpoint guest de LinkedIn.

        Params:
          keywords: término de búsqueda
          location: nombre del país/ciudad
          start: offset (0, 10, 20, ...)
        """
        safe_kw = quote_plus(keyword)
        location = LOCATION_MAP.get(self.config.country.lower(), "Argentina")
        start = (page - 1) * 10
        return (
            f"{self.config.base_url}/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={safe_kw}&location={location}&start={start}"
        )

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        """Parsea las ofertas del HTML de la API guest."""
        jobs: List[JobOffer] = []
        seen_urls = set()

        cards = soup.select("div.base-search-card")

        for card in cards:
            try:
                # ── URL ──
                link = card.select_one("a.base-card__full-link")
                if not link:
                    continue
                raw_url = link.get("href", "").strip()
                if not raw_url:
                    continue

                # Limpiar tracking params de la URL
                clean_url = raw_url.split("?")[0]
                if clean_url in seen_urls:
                    continue
                seen_urls.add(clean_url)

                # ── Título ──
                title_tag = card.select_one("h3.base-search-card__title")
                title = title_tag.get_text(strip=True) if title_tag else ""
                if not title:
                    continue

                # ── Empresa ──
                company_tag = card.select_one("h4.base-search-card__subtitle a")
                if not company_tag:
                    company_tag = card.select_one("h4.base-search-card__subtitle")
                company = company_tag.get_text(strip=True) if company_tag else "N/D"

                # ── Ubicación ──
                location_tag = card.select_one("span.job-search-card__location")
                location = location_tag.get_text(strip=True) if location_tag else ""

                # ── Salario (opcional, raro en LATAM) ──
                salary_tag = card.select_one("span.job-search-card__salary-info")
                salary = salary_tag.get_text(strip=True) if salary_tag else ""

                # ── Fecha ──
                date_tag = card.select_one("time.job-search-card__listdate")
                posted = ""
                if date_tag:
                    posted = date_tag.get("datetime", "") or date_tag.get_text(strip=True)

                # Descripción: usar la fecha de publicación como info extra
                description = f"Publicado: {posted}" if posted else ""

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=location,
                    url=clean_url,
                    description=description,
                    salary=salary,
                ))
            except Exception as exc:
                logger.warning("[LinkedIn] Error parseando oferta: %s", exc)
                continue

        return jobs

    def run(self) -> List[JobOffer]:
        """Override: usa la API guest de LinkedIn con delays respetuosos."""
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

                # Delay más largo para LinkedIn
                time.sleep(self.config.delay_between_requests)

        logger.info("[%s] Total nuevas ofertas: %d", portal, len(all_new_jobs))
        return all_new_jobs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = LinkedInConfig(country="ar", keywords=["python"], pages_to_scrape=1)
    scraper = LinkedInScraper(config)
    new_jobs = scraper.run()
    for j in new_jobs:
        print(f"  {j.title} / {j.company} / {j.location}")
    print(f"\nTotal: {len(new_jobs)}")
