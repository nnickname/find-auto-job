"""
Scraper para Bumeran (AR, MX, PE, EC).
Bumeran es una SPA que carga datos vía JavaScript.
Usa scraping de la página renderizada via fetch con headers de navegador,
parseando los links visibles en el contenido simplificado.
Fallback: intenta parsear las URLs de empleo del HTML SPA shell.
Verificado contra contenido real (marzo 2026).
"""
import logging
import re
import time
from dataclasses import dataclass, field
from typing import List
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from src.base_scraper import BaseScraper, JobOffer
from src.job_matcher import score_job
from src.playwright_helper import is_playwright_available, fetch_rendered_html

logger = logging.getLogger(__name__)

COUNTRY_TLDS = {
    "ar": "com.ar",
    "mx": "com.mx",
    "pe": "com.pe",
    "ec": "com.ec",
    "pa": "com.pa",
    "ve": "com.ve",
}


@dataclass
class BumeranConfig(BaseConfig):
    portal_name: str = "Bumeran"
    base_url: str = "https://www.bumeran.com.ar"
    country: str = "ar"
    keywords: List[str] = field(default_factory=lambda: [
        "python", "developer", "backend", "data", "software"
    ])

    def __post_init__(self):
        tld = COUNTRY_TLDS.get(self.country.lower(), "com.ar")
        self.base_url = f"https://www.bumeran.{tld}"


class BumeranScraper(BaseScraper):
    """Scraper para Bumeran LATAM.

    Bumeran es una SPA (Single Page Application) que carga ofertas vía JS.
    El HTML estático NO contiene las ofertas.
    Estrategia: buscar links a /empleos/ en el HTML disponible y extraer
    título y empresa del slug de la URL.

    Formato URL real: /empleos/{titulo-slug}-{empresa-slug}-{id}.html
    Ejemplo: /empleos/desarrollador-python-grupo-altatex-1118170791.html
    """

    def build_search_url(self, keyword: str, page: int) -> str:
        safe_kw = quote_plus(keyword)
        if page == 1:
            return f"{self.config.base_url}/empleos-busqueda-{safe_kw}.html"
        return f"{self.config.base_url}/empleos-busqueda-{safe_kw}.html?page={page}"

    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        """Parsea ofertas del HTML renderizado por Playwright.

        Estructura real (Bumeran SPA renderizada, marzo 2026):
        ─ <a class="sc-gUlUPW etpqRl" href="/empleos/{slug}-{id}.html">
            └─ <div class="sc-dDDicx ihvXQl sc-iEPtyo gmUJRx">  (parent)
                Texto separado internamente: "Fecha /// Título /// Empresa /// Descripción"
        """
        jobs: List[JobOffer] = []

        all_links = soup.select("a[href*='/empleos/']")
        seen_urls = set()

        for link in all_links:
            try:
                href = link.get("href", "")
                if not href or "busqueda" in href:
                    continue
                if not re.search(r'-\d+\.html$', href):
                    continue

                full_url = href if href.startswith("http") else urljoin(self.config.base_url, href)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                # El parent div tiene el contenido separable por separador interno
                parent = link.parent
                if parent:
                    # get_text con separator para split limpio
                    parts = [p.strip() for p in parent.get_text(separator=" /// ", strip=True).split(" /// ") if p.strip()]
                else:
                    parts = []

                # Estructura típica: [fecha, título, empresa, descripción...]
                # La fecha empieza con "Publicado" o "Actualizado"
                title = ""
                company = "N/D"
                description = ""

                non_date_parts = []
                for part in parts:
                    if part.startswith(("Publicado", "Actualizado")):
                        continue
                    non_date_parts.append(part)

                if len(non_date_parts) >= 1:
                    title = non_date_parts[0]
                if len(non_date_parts) >= 2:
                    company = non_date_parts[1]
                if len(non_date_parts) >= 3:
                    description = non_date_parts[2][:200]

                # Fallback al slug si no se encontró título
                if not title:
                    slug = href.rsplit("/", 1)[-1].replace(".html", "")
                    slug = re.sub(r'-\d+$', '', slug)
                    title = slug.replace("-", " ").title()

                jobs.append(JobOffer(
                    portal=self.config.portal_name,
                    title=title,
                    company=company,
                    location=self.config.country.upper(),
                    url=full_url,
                    description=description,
                    salary="",
                ))
            except Exception as exc:
                logger.warning("[Bumeran] Error parseando oferta: %s", exc)
                continue

        if not jobs:
            logger.warning(
                "[Bumeran] No se encontraron ofertas en HTML estático."
            )

        return jobs

    def run(self) -> List[JobOffer]:
        """Override: usa Playwright para renderizar la SPA, fallback a HTML estático."""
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

                soup = None

                # Intentar Playwright primero (necesario para SPA)
                if is_playwright_available():
                    logger.info("[%s] Usando Playwright para renderizar SPA", portal)
                    html = fetch_rendered_html(
                        url,
                        wait_selector="a[href*='/empleos/']",
                        timeout=10000,
                    )
                    if html:
                        soup = BeautifulSoup(html, "html.parser")

                # Fallback a requests (probablemente no encuentra ofertas)
                if soup is None:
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


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = BumeranConfig(country="ar", keywords=["python"])
    scraper = BumeranScraper(config)
    new_jobs = scraper.run()
    print(f"Nuevas ofertas encontradas: {len(new_jobs)}")
