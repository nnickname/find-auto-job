"""
Scraper para OCC Mundial (México).
https://www.occ.com.mx/empleos/de-{keyword}/
Selectores verificados contra HTML real (marzo 2026).
"""
import logging
from dataclasses import dataclass, field
from typing import List
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from src.base_scraper import BaseScraper, JobOffer

logger = logging.getLogger(__name__)


@dataclass
class OCCConfig(BaseConfig):
    portal_name: str = "OCC Mundial"
    base_url: str = "https://www.occ.com.mx"
    country: str = "mx"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "data", "software"
    ])


class OCCScraper(BaseScraper):
    """Scraper para OCC Mundial (México).

    Estructura HTML real (verificada marzo 2026):
    ─ Cada oferta: <div data-id="20997155" id="jobcard-20997155" data-offers-grid-offer-item-container>
      ├─ <div class="flex flex-col relative ...">
      │   ├─ <div> (fecha)
      │   │   └─ <span class="mr-2 text-sm font-light">Hace 4 días</span>
      │   ├─ <h2 class="text-grey-900 text-lg break-words inline-block ... ellipsis">
      │   │       Desarrollador Python
      │   │   </h2>
      │   ├─ <span class="mr-2 text-grey-900 font-base font-light mb-2 sm:mb-4">
      │   │       $ 40,000 - $ 44,000 Mensual
      │   │   </span>
      │   ├─ <div class="grid grid-cols-12">
      │   │   ├─ <div class="col-span-10">
      │   │   │   ├─ <span class="line-clamp-title">
      │   │   │   │   └─ <a class="it-blank text-grey-900 ..." href="/empleos/bolsa-de-trabajo-...">
      │   │   │   │       EMPRESA S.A. DE C.V.
      │   │   │   │   </a>
      │   │   │   └─ <div class="no-alter-loc-text mt-1">
      │   │   │       └─ <p class="text-grey-900 m-0 text-sm font-light">Ciudad de México</p>
    """

    def build_search_url(self, keyword: str, page: int) -> str:
        safe_kw = quote_plus(keyword).replace("+", "-")
        if page == 1:
            return f"{self.config.base_url}/empleos/de-{safe_kw}/"
        return f"{self.config.base_url}/empleos/de-{safe_kw}/?page={page}"

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        jobs: List[JobOffer] = []

        # Selector principal: div con atributo data-offers-grid-offer-item-container
        listings = soup.select("div[data-offers-grid-offer-item-container]")

        for item in listings:
            try:
                # ── Título ──
                title_tag = item.select_one("h2.ellipsis, h2.text-lg")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # ── URL ──
                # OCC no tiene un <a> directo en el título; el jobcard id sirve como referencia
                data_id = item.get("data-id", "")
                url = f"{self.config.base_url}/empleos/oferta-de-trabajo-{data_id}" if data_id else ""

                # ── Salario ──
                # <span class="mr-2 text-grey-900 font-base font-light mb-2 sm:mb-4">
                salary = ""
                salary_spans = item.select("span.font-light")
                for sp in salary_spans:
                    text = sp.get_text(strip=True)
                    if "$" in text or "Mensual" in text or "Anual" in text:
                        salary = text
                        break

                # ── Empresa ──
                company_tag = item.select_one("span.line-clamp-title a.it-blank")
                if not company_tag:
                    company_tag = item.select_one("span.line-clamp-title a")
                company = company_tag.get_text(strip=True) if company_tag else "N/D"

                # ── Ubicación ──
                loc_div = item.select_one("div.no-alter-loc-text p")
                location = loc_div.get_text(strip=True) if loc_div else "México"

                # ── Fecha como descripción ──
                date_tag = item.select_one("span.text-sm.font-light")
                description = date_tag.get_text(strip=True) if date_tag else ""

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=location,
                    url=url,
                    description=description,
                    salary=salary,
                ))
            except Exception as exc:
                logger.warning("[OCC] Error parseando oferta: %s", exc)
                continue

        return jobs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = OCCConfig(keywords=["python"])
    scraper = OCCScraper(config)
    new_jobs = scraper.run()
    print(f"Nuevas ofertas encontradas: {len(new_jobs)}")
