"""
Scraper para Trabajando.com (CL, PE, CO).
Trabajando usa Nuxt 3 / SPA: las ofertas no están en el HTML estático.
Estrategia dual:
  1. Llamar a la API REST POST api.trabajando.com/oferta/busqueda (JSON).
  2. Fallback: parsear los links de ofertas del HTML renderizado.

API descubierta en el JS del sitio:
  rutaApiBase: "https://api.trabajando.com"
  Endpoint: POST /oferta/busqueda
  Body: {"palabraClave":"...", "pagina":1, "registrosPorPagina":15}

URL de oferta: /trabajo-empleo/{keyword}/trabajo/{id}-{slug}

Verificado contra contenido real (marzo 2026).
"""
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from config.settings import REQUEST_TIMEOUT
from src.base_scraper import BaseScraper, JobOffer
from src.job_matcher import score_job
from src.playwright_helper import is_playwright_available, fetch_rendered_html

logger = logging.getLogger(__name__)

COUNTRY_TLDS = {
    "cl": "cl",
    "pe": "pe",
    "co": "com.co",
}

API_BASE = "https://api.trabajando.com"


@dataclass
class TrabajandoConfig(BaseConfig):
    portal_name: str = "Trabajando.com"
    base_url: str = "https://www.trabajando.cl"
    country: str = "cl"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "data", "software"
    ])

    def __post_init__(self):
        tld = COUNTRY_TLDS.get(self.country.lower(), "cl")
        self.base_url = f"https://www.trabajando.{tld}"


class TrabajandoScraper(BaseScraper):
    """Scraper para Trabajando.com LATAM.

    Trabajando es una SPA (Nuxt 3) que carga ofertas vía API POST.
    El HTML estático tiene __NUXT_DATA__ con ofertas vacías ("estado":"CARGANDO").

    Estrategia:
      1. Intentar la API JSON directamente.
      2. Fallback: parsear links a /trabajo/ del HTML disponible.
    """

    def build_search_url(self, keyword: str, page: int) -> str:
        safe_kw = quote_plus(keyword)
        if page == 1:
            return f"{self.config.base_url}/trabajo-empleo/{safe_kw}"
        return f"{self.config.base_url}/trabajo-empleo/{safe_kw}?page={page}"

    def _fetch_api(self, keyword: str, page: int) -> Optional[List[JobOffer]]:
        """Intenta obtener ofertas desde la API REST de Trabajando."""
        url = f"{API_BASE}/oferta/busqueda"
        payload = {
            "palabraClave": keyword,
            "pagina": page,
            "registrosPorPagina": 15,
        }
        try:
            resp = self.session.post(
                url,
                json=payload,
                timeout=REQUEST_TIMEOUT,
                headers={
                    "Content-Type": "application/json",
                    "Origin": self.config.base_url,
                    "Referer": f"{self.config.base_url}/",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, json.JSONDecodeError) as exc:
            logger.debug("[Trabajando] API no disponible: %s", exc)
            return None

        ofertas = data.get("ofertas") or data.get("resultados") or []
        if not ofertas:
            return None

        jobs: List[JobOffer] = []
        for oferta in ofertas:
            try:
                id_oferta = oferta.get("idOferta") or oferta.get("id", "")
                title = oferta.get("nombreCargo", "") or oferta.get("titulo", "")
                company = (
                    oferta.get("nombreEmpresaFantasia", "")
                    or oferta.get("nombreEmpresa", "")
                    or "N/D"
                )

                # Ubicación
                ubicacion = oferta.get("ubicacion", {})
                if isinstance(ubicacion, dict):
                    parts = [
                        ubicacion.get("nombreComuna", ""),
                        ubicacion.get("nombreRegion", ""),
                    ]
                    location = ", ".join(p for p in parts if p)
                elif isinstance(ubicacion, str):
                    location = ubicacion
                else:
                    location = self.config.country.upper()

                # URL
                slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
                job_url = (
                    f"{self.config.base_url}/trabajo-empleo/"
                    f"{quote_plus(keyword)}/trabajo/{id_oferta}-{slug}"
                )

                salary = ""
                if oferta.get("mostrarSueldo") and oferta.get("sueldo"):
                    moneda = oferta.get("nombreMoneda", "$")
                    salary = f"{moneda} {oferta['sueldo']}"

                description = oferta.get("descripcionOferta", "")[:200]

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=location or self.config.country.upper(),
                    url=job_url,
                    description=description,
                    salary=salary,
                ))
            except Exception as exc:
                logger.warning("[Trabajando] Error parseando oferta API: %s", exc)
                continue

        return jobs if jobs else None

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        """Parsea ofertas del HTML renderizado por Playwright.

        Estructura real (Trabajando.com Nuxt 3 renderizado, marzo 2026):
        ─ <div class="center text-break">
            ├─ <h2>Título del cargo</h2>
            ├─ <span class="type d-block fs-6">Nombre Empresa</span>
            ├─ <span class="location d-block fs-6">Comuna, Región</span>
            ├─ <p class="description mt-2 fs-6">...extracto...</p>
            ├─ <span class="date fechaOfertaFichaEmpresa d-none">Hace X días</span>
            └─ <ul class="badges">Modalidad, etc.</ul>
          El link está en <h2><a href="/trabajo-empleo/{kw}/trabajo/{id}-{slug}">
        """
        jobs: List[JobOffer] = []
        seen_urls = set()

        # Buscar los contenedores de oferta con selectores semánticos
        cards = soup.select("div.center.text-break")

        for card in cards:
            try:
                # Título y URL desde <h2> > <a>
                title_link = card.select_one("h2 a[href*='/trabajo/']")
                if not title_link:
                    continue

                href = title_link.get("href", "")
                if not href or not re.search(r'/trabajo/\d+-', href):
                    continue

                full_url = href if href.startswith("http") else urljoin(
                    self.config.base_url, href
                )
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title = title_link.get_text(strip=True)

                # Empresa: <span class="type">
                company_tag = card.select_one("span.type")
                company = company_tag.get_text(strip=True) if company_tag else "N/D"

                # Ubicación: <span class="location">
                location_tag = card.select_one("span.location")
                location = location_tag.get_text(strip=True) if location_tag else self.config.country.upper()

                # Descripción: <p class="description">
                desc_tag = card.select_one("p.description")
                description = desc_tag.get_text(strip=True)[:200] if desc_tag else ""

                # Modalidad: <ul class="badges">
                badges_tag = card.select_one("ul.badges")
                if badges_tag:
                    badges = badges_tag.get_text(separator=", ", strip=True)
                    if badges and description:
                        description = f"{description} [{badges}]"
                    elif badges:
                        description = badges

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=location,
                    url=full_url,
                    description=description,
                    salary="",
                ))
            except Exception as exc:
                logger.warning("[Trabajando] Error parseando oferta: %s", exc)
                continue

        # Fallback: si no hay cards semánticas, parsear por links
        if not jobs:
            all_links = soup.select("a[href*='/trabajo/']")
            for link in all_links:
                try:
                    href = link.get("href", "")
                    if not re.search(r'/trabajo/\d+-', href):
                        continue
                    full_url = href if href.startswith("http") else urljoin(
                        self.config.base_url, href
                    )
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)
                    title = link.get_text(strip=True) or href.rsplit("/", 1)[-1].replace("-", " ").title()
                    jobs.append(JobOffer(
                        portal=self.config.portal_name,
                        title=title,
                        company="N/D",
                        location=self.config.country.upper(),
                        url=full_url,
                        description="",
                        salary="",
                    ))
                except Exception:
                    continue

        if not jobs:
            logger.warning("[Trabajando] No se encontraron ofertas.")

        return jobs

    def run(self) -> List[JobOffer]:
        """Override: intenta API primero, fallback a HTML parsing."""
        all_new_jobs: List[JobOffer] = []
        portal = self.config.portal_name

        logger.info("═" * 50)
        logger.info("Iniciando scraping de %s", portal)
        logger.info("═" * 50)

        for keyword in self.config.keywords:
            for page in range(1, self.config.pages_to_scrape + 1):
                logger.info("[%s] keyword='%s' página=%d", portal, keyword, page)

                # Intentar API primero
                jobs = self._fetch_api(keyword, page)
                source = "API"

                if jobs is None:
                    url = self.build_search_url(keyword, page)

                    # Intentar Playwright (renderiza JS)
                    if is_playwright_available():
                        logger.info("[%s] API no disponible, probando Playwright: %s",
                                    portal, url)
                        html = fetch_rendered_html(
                            url,
                            wait_selector="a[href*='/trabajo/']",
                            timeout=10000,
                        )
                        if html:
                            soup = BeautifulSoup(html, "html.parser")
                            jobs = self.parse_job_listings(soup)
                            source = "Playwright"

                    # Fallback final: requests + HTML estático
                    if jobs is None:
                        logger.info("[%s] Probando HTML estático: %s", portal, url)
                        soup = self.fetch_page(url)
                        if soup is None:
                            continue
                        jobs = self.parse_job_listings(soup)
                        source = "HTML"

                logger.info("[%s] %d ofertas encontradas (vía %s)",
                            portal, len(jobs), source)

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


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = TrabajandoConfig(country="cl", keywords=["python"])
    scraper = TrabajandoScraper(config)
    new_jobs = scraper.run()
    print(f"Nuevas ofertas encontradas: {len(new_jobs)}")
