"""
Scraper para Computrabajo (AR, MX, CO, CL, PE, EC).
Dominio real: https://{cc}.computrabajo.com/trabajo-de-{keyword}
Selectores verificados contra HTML real (marzo 2026).
"""
import logging
import re
from dataclasses import dataclass, field
from typing import List
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from src.base_scraper import BaseScraper, JobOffer

logger = logging.getLogger(__name__)

# Computrabajo redirige www.computrabajo.com.ar → ar.computrabajo.com
COUNTRY_SUBDOMAINS = {
    "ar": "ar",
    "mx": "mx",
    "co": "co",
    "cl": "cl",
    "pe": "pe",
    "ec": "ec",
}


@dataclass
class ComputrabajoConfig(BaseConfig):
    portal_name: str = "Computrabajo"
    base_url: str = "https://ar.computrabajo.com"
    country: str = "ar"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "data", "software"
    ])

    def __post_init__(self):
        subdomain = COUNTRY_SUBDOMAINS.get(self.country.lower(), "ar")
        self.base_url = f"https://{subdomain}.computrabajo.com"


class ComputrabajoScraper(BaseScraper):
    """Scraper para Computrabajo LATAM.

    Estructura HTML real (verificada marzo 2026):
    ─ Cada oferta es un <article class="box_offer" data-id="..." data-offers-grid-offer-item-container>
      ├─ <h2 class="fs18 fwB prB">
      │   └─ <a class="js-o-link fc_base" href="/ofertas-de-trabajo/oferta-de-trabajo-de-...">Título</a>
      ├─ <p class="dFlex vm_fx fs16 fc_base mt5">
      │   └─ <a class="fc_base t_ellipsis" href="...empresas/...">Nombre empresa</a>
      ├─ <p class="fs16 fc_base mt5">
      │   └─ <span class="mr10">Ubicación, Provincia</span>
      ├─ <div class="fs13 mt15">
      │   ├─ <span class="dIB mr10"><span class="icon i_salary"></span> $ 4.444.444,00 (Mensual)</span>
      │   └─ <span class="dIB mr10"><span class="icon i_home"></span> Remoto</span>
      └─ <p class="fs13 fc_aux mt15">Hace X horas</p>
    """

    def build_search_url(self, keyword: str, page: int) -> str:
        safe_kw = quote_plus(keyword)
        if page == 1:
            return f"{self.config.base_url}/trabajo-de-{safe_kw}"
        return f"{self.config.base_url}/trabajo-de-{safe_kw}?p={page}"

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        jobs: List[JobOffer] = []

        # Selector principal: <article class="box_offer" data-offers-grid-offer-item-container>
        listings = soup.select("article[data-offers-grid-offer-item-container]")
        if not listings:
            listings = soup.select("article.box_offer")

        for item in listings:
            try:
                # ── Título y URL ──
                title_tag = item.select_one("h2 a.js-o-link")
                if not title_tag:
                    title_tag = item.select_one("h2 a")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)
                url = title_tag.get("href", "")
                if url and not url.startswith("http"):
                    url = urljoin(self.config.base_url, url)
                # Limpiar hash de tracking: anchor (#lc=...) y hex al final del path
                if "#" in url:
                    url = url.split("#")[0]
                # Computrabajo agrega un hash hex de 32 chars al final del path
                # Ej: ...en-monserrat-07D9D2375A1D139E61373E686DCF3405
                # Lo removemos para deduplicar correctamente
                url = re.sub(r'-[A-F0-9]{32}$', '', url)

                # ── Empresa ──
                # La empresa está en <p class="dFlex..."><a class="fc_base t_ellipsis">
                company_tag = item.select_one("p.dFlex a.fc_base")
                if not company_tag:
                    company_tag = item.select_one("a[offer-grid-article-company-url]")
                company = company_tag.get_text(strip=True) if company_tag else "N/D"

                # ── Ubicación ──
                # <p class="fs16 fc_base mt5"><span class="mr10">Monserrat, Capital Federal</span></p>
                loc_p = item.select("p.fs16.fc_base")
                location = self.config.country.upper()
                for p in loc_p:
                    span = p.select_one("span.mr10")
                    if span:
                        location = span.get_text(strip=True)
                        break

                # ── Salario ──
                # <span class="icon i_salary"></span> seguido de texto en el parent span
                salary = ""
                salary_icon = item.select_one("span.i_salary")
                if salary_icon and salary_icon.parent:
                    salary = salary_icon.parent.get_text(strip=True)

                # ── Modalidad (remoto/presencial) como parte de la descripción ──
                description = ""
                modality_icon = item.select_one("span.i_home, span.i_home_office")
                if modality_icon and modality_icon.parent:
                    description = modality_icon.parent.get_text(strip=True)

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
                logger.warning("[Computrabajo] Error parseando oferta: %s", exc)
                continue

        return jobs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = ComputrabajoConfig(country="ar", keywords=["python"])
    scraper = ComputrabajoScraper(config)
    new_jobs = scraper.run()
    print(f"Nuevas ofertas encontradas: {len(new_jobs)}")
