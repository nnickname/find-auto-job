"""
Scraper de publicaciones (posts) de LinkedIn sobre empleos.

Estrategia de dos fases:
  1. Descubrimiento: Yahoo Search con `site:linkedin.com/posts {keyword} hiring`
     → devuelve URLs de posts sin anti-bot.
  2. Enriquecimiento: fetch de cada post → og:description contiene el texto
     completo del anuncio, accesible sin autenticación.

Sin Playwright. Sólo requests + BeautifulSoup.
Verificado marzo 2026.
"""
import logging
import re
import time
import urllib.parse
from dataclasses import dataclass, field
from datetime import date as dt_date, datetime, timedelta, timezone
from typing import List, Optional, Set, Tuple

from bs4 import BeautifulSoup

from config.base_config import BaseConfig
from src.base_scraper import BaseScraper, JobOffer
from src.job_matcher import score_job

logger = logging.getLogger(__name__)


@dataclass
class LinkedInPostsConfig(BaseConfig):
    portal_name: str = "LinkedIn Posts"
    base_url: str = "https://search.yahoo.com"
    country: str = "ar"
    keywords: List[str] = field(default_factory=lambda: [
        # Core stack – términos que aparecen en el título del post
        "flutter developer",
        "react developer",
        "nextjs developer",
        "fullstack react node",
        "fullstack typescript",
        "mobile developer flutter",
        # Vocabulario LATAM en español
        "desarrollador flutter",
        "desarrollador react",
        "desarrollador fullstack",
        "desarrollador mobile remoto",
        "programador fullstack typescript",
    ])
    pages_to_scrape: int = 2          # páginas de Yahoo por query
    delay_between_requests: float = 2.0
    fetch_post_details: bool = True   # False → sólo URL + snippet, sin fetch
    today_only: bool = False          # True → sólo posts publicados hoy


# ---------------------------------------------------------------------------
# Query templates: cubren el vocabulario real de reclutadores LATAM
#
# Inglés: hiring / we're hiring / open role / looking for / we need
# Español LATAM: buscamos / estamos buscando / se busca / necesitamos /
#                vacante / posición / oportunidad laboral / sumate
# ---------------------------------------------------------------------------
_QUERY_TEMPLATES: List[Tuple[str, str]] = [
    # (template, etiqueta)  — {kw} se reemplaza por cada keyword

    # ── Inglés ──
    ("site:linkedin.com/posts hiring {kw} remote",           "en-hiring-remote"),
    ("site:linkedin.com/posts \"we're hiring\" {kw}",         "en-were-hiring"),
    ("site:linkedin.com/posts \"open role\" {kw}",            "en-open-role"),
    ("site:linkedin.com/posts \"looking for\" {kw} latam",   "en-looking-latam"),
    ("site:linkedin.com/posts \"we need\" {kw} remote",      "en-we-need"),

    # ── Español LATAM ──
    ("site:linkedin.com/posts \"buscamos\" {kw} remoto",      "es-buscamos"),
    ("site:linkedin.com/posts \"estamos buscando\" {kw}",     "es-estamos-buscando"),
    ("site:linkedin.com/posts \"se busca\" {kw}",             "es-se-busca"),
    ("site:linkedin.com/posts \"necesitamos\" {kw} remoto",   "es-necesitamos"),
    ("site:linkedin.com/posts \"vacante\" {kw}",              "es-vacante"),
    ("site:linkedin.com/posts \"posición\" {kw} remoto",      "es-posicion"),
    ("site:linkedin.com/posts \"oportunidad\" {kw} latam",    "es-oportunidad"),
    ("site:linkedin.com/posts \"sumate\" {kw}",               "es-sumate"),
    ("site:linkedin.com/posts contratando {kw} remoto",       "es-contratando"),
]


class LinkedInPostsScraper(BaseScraper):
    """Scraper de publicaciones de LinkedIn que anuncian posiciones abiertas.

    Flujo:
    ──────
    Para cada keyword × plantilla × página:
      1. GET https://search.yahoo.com/search?p=site:linkedin.com/posts hiring {kw}
      2. Extraer URLs linkedin.com/posts/* del HTML de Yahoo
      3. Por cada URL nueva:
           GET linkedin.com/posts/{slug}  →  <meta property="og:description">
           Armar JobOffer y guardar en DB
    """

    def __init__(self, config: LinkedInPostsConfig):
        super().__init__(config)
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-AR,es;q=0.9,en-US;q=0.8,en;q=0.7",
        })

    # ── Build URL (satisface la interfaz abstracta) ───────────────────────────
    def build_search_url(self, keyword: str, page: int) -> str:
        q = _QUERY_TEMPLATES[0][0].format(kw=keyword)
        b = (page - 1) * 10 + 1
        return f"{self.config.base_url}/search?p={urllib.parse.quote_plus(q)}&b={b}"

    # ── Yahoo discovery ───────────────────────────────────────────────────────
    def _yahoo_search(self, query: str, page: int) -> List[str]:
        """Ejecuta una búsqueda Yahoo y devuelve URLs de posts de LinkedIn."""
        b = (page - 1) * 10 + 1
        params: dict = {"p": query, "b": b}
        if self.config.today_only:
            params["age"] = "1d"   # Yahoo: filtrar últimas 24 horas
        try:
            resp = self.session.get(
                f"{self.config.base_url}/search",
                params=params,
                timeout=15,
            )
            resp.raise_for_status()
        except Exception as exc:
            logger.warning("[LinkedIn Posts] Error en Yahoo search '%s': %s", query, exc)
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        post_urls: List[str] = []

        for a in soup.find_all("a", href=True):
            href: str = a["href"]
            # Yahoo envuelve las URLs reales en /RU=<encoded>/
            if "/RU=" in href:
                match = re.search(r"/RU=([^/]+)", href)
                if match:
                    actual = urllib.parse.unquote(match.group(1))
                    if "linkedin.com/posts/" in actual:
                        post_urls.append(actual.split("?")[0])

        return post_urls

    # ── Post detail fetch ─────────────────────────────────────────────
    @staticmethod
    def _decode_post_date(url: str) -> str:
        """Decodifica la fecha de publicación desde el Activity Snowflake ID.

        LinkedIn codifica el timestamp en los primeros 41 bits del ID de actividad
        (mismo principio que Twitter Snowflake).
        Formato URL: .../posts/{slug}-activity-{id}-{key}
        Fórmula:  unix_ms = activity_id >> 22  → date
        Verificado: activity-7436858824453521408 → ~2026-03-10 ✓
        """
        m = re.search(r"(?:-|/)activity-(\d{15,})", url)
        if not m:
            return ""
        try:
            activity_id = int(m.group(1))
            unix_ms = activity_id >> 22
            return datetime.fromtimestamp(unix_ms / 1000, tz=timezone.utc).date().isoformat()
        except Exception:
            return ""

    def _fetch_post_details(self, url: str) -> Optional[dict]:
        """Descarga un post de LinkedIn y extrae metadatos OG.

        Devuelve dict{title, description, company} o None si falla.
        Los posts son accesibles sin login; og:description tiene el texto completo.
        """
        try:
            resp = self.session.get(url, timeout=20)
            if resp.status_code != 200:
                logger.debug("[LinkedIn Posts] %s → HTTP %d", url, resp.status_code)
                return None
        except Exception as exc:
            logger.debug("[LinkedIn Posts] Error fetching %s: %s", url, exc)
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Descripción completa del post (generalmente el anuncio de trabajo)
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        description = (og_desc.get("content", "") if og_desc else "").strip()

        # Título: og:title o <title>
        og_title = soup.find("meta", attrs={"property": "og:title"})
        if og_title and og_title.get("content"):
            title = og_title["content"].strip()
        elif soup.title and soup.title.string:
            title = soup.title.string.strip()
        else:
            title = ""

        # Empresa/autor: extraído del slug de la URL
        # Formato: linkedin.com/posts/{author-slug}_{hashtags}-activity-{id}-{key}
        company = ""
        slug_match = re.search(r"/posts/([^/?#]+)", url)
        if slug_match:
            raw = slug_match.group(1)
            # Quitar sufijo de actividad: todo desde el primer segmento con "activity"
            author_part = re.split(r"_[a-z]+-activity", raw)[0]
            company = author_part.replace("-", " ").replace("_", " ").title()

        return {"title": title, "description": description, "company": company}

    # ── Parse (interfaz abstracta; no se usa directamente) ───────────────────
    def parse_job_listings(self, soup: BeautifulSoup) -> List[JobOffer]:
        """No utilizado; run() gestiona el flujo completo."""
        return []

    # ── Main run loop ─────────────────────────────────────────────────────────
    def run(self) -> List[JobOffer]:
        """Descubrimiento Yahoo + enriquecimiento por post + guardado en DB."""
        all_new_jobs: List[JobOffer] = []
        seen_urls: Set[str] = set()
        portal = self.config.portal_name

        logger.info("═" * 50)
        logger.info("Iniciando scraping de %s", portal)
        logger.info("═" * 50)

        for keyword in self.config.keywords:
            for template, label in _QUERY_TEMPLATES:
                query = template.format(kw=keyword)

                for page in range(1, self.config.pages_to_scrape + 1):
                    logger.info("[%s] [%s] keyword='%s' página=%d", portal, label, keyword, page)

                    post_urls = self._yahoo_search(query, page)
                    logger.info("[%s] %d posts descubiertos", portal, len(post_urls))

                    for post_url in post_urls:
                        if post_url in seen_urls:
                            continue
                        seen_urls.add(post_url)

                        # ── Decodificar fecha desde el Snowflake ID (antes del fetch) ──
                        posted_date = self._decode_post_date(post_url)

                        if self.config.today_only and posted_date:
                            # Aceptar posts de hoy O de ayer (cubre diferencia UTC vs local)
                            today_str = dt_date.today().isoformat()
                            yesterday_str = (dt_date.today() - timedelta(days=1)).isoformat()
                            if posted_date not in (today_str, yesterday_str):
                                logger.debug("[%s] Saltando post de %s (no es reciente): %s",
                                             portal, posted_date, post_url)
                                continue

                        if posted_date:
                            logger.debug("[%s] Post del %s: %s", portal, posted_date, post_url)

                        # ── Enriquecimiento ──
                        title = ""
                        description = ""
                        company = ""
                        location = ""

                        if self.config.fetch_post_details:
                            details = self._fetch_post_details(post_url)
                            time.sleep(1)  # delay cortés entre fetches de posts
                            if details:
                                title = details["title"]
                                description = details["description"]
                                company = details["company"]
                                # Intentar extraer ubicación del texto del post
                                loc_match = re.search(
                                    r"(?:location|ubicaci[oó]n|lugar)[:\s]+([^\n\r.]{3,60})",
                                    description, re.IGNORECASE,
                                )
                                location = loc_match.group(1).strip() if loc_match else ""

                        if not title:
                            title = f"LinkedIn Post – {keyword}"

                        job = JobOffer(
                            portal=portal,
                            title=title,
                            company=company,
                            location=location,
                            url=post_url,
                            description=description,
                            salary="",
                        )

                        result = score_job(
                            title=job.title,
                            company=job.company,
                            description=job.description,
                            location=job.location,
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
                            posted_date=posted_date,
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
    config = LinkedInPostsConfig(
        country="ar",
        keywords=["flutter developer", "fullstack react node", "desarrollador fullstack"],
        pages_to_scrape=1,
        fetch_post_details=True,
    )
    scraper = LinkedInPostsScraper(config)
    new_jobs = scraper.run()
    for j in new_jobs:
        print(f"  [{j.portal}] {j.title} / {j.company} / {j.location}")
    print(f"\nTotal nuevos: {len(new_jobs)}")
