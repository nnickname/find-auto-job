"""
Scraper para GetOnBoard (CL, CO, MX, AR, PE, remoto).
https://www.getonbrd.com/empleos?query={keyword}&country_id={country}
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

# IDs de país para GetOnBoard
COUNTRY_IDS = {
    "cl": "1",
    "co": "4",
    "mx": "3",
    "ar": "2",
    "pe": "5",
    "remote": "",
}


@dataclass
class GetOnBoardConfig(BaseConfig):
    portal_name: str = "GetOnBoard"
    base_url: str = "https://www.getonbrd.com"
    country: str = "remote"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "data", "software"
    ])


class GetOnBoardScraper(BaseScraper):
    """Scraper para GetOnBoard.

    Estructura HTML real (verificada marzo 2026):
    ─ Contenedor: <div class="gb-results-list">
      ─ Cada oferta: <a class="... gb-results-list__item ..." href="https://www.getonbrd.com/empleos/...">
        ├─ <div class="gb-results-list__main">
        │   ├─ <div class="gb-results-list__avatar bg-white br">
        │   │   └─ <img class="gb-results-list__img b-lazy" data-src="...">
        │   └─ <div class="gb-results-list__info">
        │       ├─ <h4 class="gb-results-list__title">
        │       │   ├─ <strong>Título del empleo</strong>
        │       │   └─ <span class="opacity-half">Full time</span>
        │       └─ <div class="size0">
        │           ├─ <strong>Nombre Empresa</strong>
        │           └─ <span class="ml-3"><span class="location">
        │               └─ <span class="js-locations-tooltip">Santiago (Híbrido)</span>
        └─ <div class="gb-results-list__secondary">
            └─ <div class="opacity-half size0">Feb 26</div>  (fecha)
    """

    def build_search_url(self, keyword: str, page: int) -> str:
        safe_kw = quote_plus(keyword)
        country_id = COUNTRY_IDS.get(self.config.country.lower(), "")
        params = f"query={safe_kw}"
        if country_id:
            params += f"&country_id={country_id}"
        if page > 1:
            params += f"&page={page}"
        return f"{self.config.base_url}/empleos?{params}"

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        jobs: List[JobOffer] = []

        # Cada oferta es un <a class="...gb-results-list__item...">
        listings = soup.select("a.gb-results-list__item")

        for item in listings:
            try:
                # ── URL (el <a> mismo) ──
                url = item.get("href", "")
                if url and not url.startswith("http"):
                    url = urljoin(self.config.base_url, url)

                # ── Título ──
                title_tag = item.select_one("h4.gb-results-list__title strong")
                if not title_tag:
                    title_tag = item.select_one("h4.gb-results-list__title")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # ── Empresa ──
                # <div class="size0"><strong>Nombre Empresa</strong>
                info_div = item.select_one("div.gb-results-list__info div.size0")
                company = "N/D"
                if info_div:
                    company_tag = info_div.select_one("strong")
                    if company_tag:
                        company = company_tag.get_text(strip=True)

                # ── Ubicación ──
                location_tag = item.select_one("span.location")
                if location_tag:
                    # Limpiar tooltips internos
                    tooltip = location_tag.select_one("div.location-tooltip-content")
                    if tooltip:
                        tooltip.decompose()
                    location = location_tag.get_text(strip=True)
                else:
                    location = "Remoto"

                # ── Modalidad (del título del tooltip) ──
                description = item.get("title", "")

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=location,
                    url=url,
                    description=description,
                    salary="",  # GetOnBoard no muestra salario en el listado
                ))
            except Exception as exc:
                logger.warning("[GetOnBoard] Error parseando oferta: %s", exc)
                continue

        return jobs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = GetOnBoardConfig(country="remote", keywords=["python"])
    scraper = GetOnBoardScraper(config)
    new_jobs = scraper.run()
    print(f"Nuevas ofertas encontradas: {len(new_jobs)}")
