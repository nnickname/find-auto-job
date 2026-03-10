"""
🔍 Auto Find Job — LATAM Job Scraper
Punto de entrada principal.
Ejecuta todos los scrapers configurados y notifica por Telegram.
"""
import argparse
import logging
import sys
import time

from config.settings import LOG_LEVEL, SCRAPE_INTERVAL_MINUTES
from src.computrabajo_scraper import ComputrabajoScraper, ComputrabajoConfig
from src.bumeran_scraper import BumeranScraper, BumeranConfig
from src.getonboard_scraper import GetOnBoardScraper, GetOnBoardConfig
from src.occ_scraper import OCCScraper, OCCConfig
from src.trabajando_scraper import TrabajandoScraper, TrabajandoConfig
from src.linkedin_scraper import LinkedInScraper, LinkedInConfig
from src.linkedin_posts_scraper import LinkedInPostsScraper, LinkedInPostsConfig
from src.report import print_ranked_report
from src.job_matcher import score_job
from src.db_manager import DatabaseManager

# ── Logging ───────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("auto-find-job")


# ── Scrapers disponibles ──────────────────────────────────
AVAILABLE_SCRAPERS = {
    "computrabajo": {
        "class": ComputrabajoScraper,
        "config_class": ComputrabajoConfig,
        "countries": ["ar", "mx", "co", "cl", "pe", "ec"],
    },
    "bumeran": {
        "class": BumeranScraper,
        "config_class": BumeranConfig,
        "countries": ["ar", "mx", "pe", "ec", "pa", "ve"],
    },
    "getonboard": {
        "class": GetOnBoardScraper,
        "config_class": GetOnBoardConfig,
        "countries": ["cl", "co", "mx", "ar", "pe", "remote"],
    },
    "occ": {
        "class": OCCScraper,
        "config_class": OCCConfig,
        "countries": ["mx"],
    },
    "trabajando": {
        "class": TrabajandoScraper,
        "config_class": TrabajandoConfig,
        "countries": ["cl", "pe", "co"],
    },
    "linkedin": {
        "class": LinkedInScraper,
        "config_class": LinkedInConfig,
        "countries": ["ar", "mx", "co", "cl", "pe", "ec", "remote"],
    },
    "linkedin-posts": {
        "class": LinkedInPostsScraper,
        "config_class": LinkedInPostsConfig,
        "countries": ["ar", "mx", "co", "cl", "pe", "ec", "remote"],
    },
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="🔍 Auto Find Job — Scraper de empleos LATAM con notificaciones Telegram"
    )
    parser.add_argument(
        "--portals",
        nargs="*",
        default=list(AVAILABLE_SCRAPERS.keys()),
        choices=list(AVAILABLE_SCRAPERS.keys()),
        help="Portales a scrapear (default: todos)",
    )
    parser.add_argument(
        "--country",
        default="ar",
        help="País (ar, mx, co, cl, pe, ec, remote). Default: ar",
    )
    parser.add_argument(
        "--keywords",
        nargs="*",
        default=None,
        help="Keywords de búsqueda separadas por espacio o coma (default: las del config)",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=3,
        help="Páginas a scrapear por keyword (default: 3)",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Ejecutar en loop continuo cada SCRAPE_INTERVAL_MINUTES",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Mostrar reporte rankeado de ofertas según tu CV",
    )
    parser.add_argument(
        "--rescore",
        action="store_true",
        help="Re-calcular scores de ofertas existentes en la DB",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=0,
        help="Score mínimo para el reporte (default: 0)",
    )
    parser.add_argument(
        "--date",
        default="",
        help="Filtrar por fecha de scraping (YYYY-MM-DD). Default: todas",
    )
    parser.add_argument(
        "--today",
        action="store_true",
        help="Solo posts publicados HOY (solo aplica a linkedin-posts)",
    )
    return parser


def run_once(portals, country, keywords, pages, today_only=False):
    """Ejecuta una ronda de scraping en los portales indicados."""
    # Limpiar DB antes de scrapear: posts viejos fuera de la ventana de interés
    db = DatabaseManager()
    deleted = db.cleanup_old_jobs(keep_days_posts=3, keep_days_boards=7)
    if deleted["posts"] or deleted["boards"]:
        logger.info(
            "🧹 Limpieza automática: %d LinkedIn Posts viejos + %d ofertas de job boards eliminadas",
            deleted["posts"], deleted["boards"],
        )

    total_new = 0

    for portal_name in portals:
        info = AVAILABLE_SCRAPERS[portal_name]

        # Si el país no es compatible, usar el primer país soportado del portal
        effective_country = country
        if country not in info["countries"] and country != "remote":
            effective_country = info["countries"][0]
            logger.info(
                "%s no opera en %s, usando %s en su lugar",
                portal_name, country, effective_country,
            )

        # Construir config
        config_kwargs = {"country": effective_country, "pages_to_scrape": pages}
        if keywords:
            config_kwargs["keywords"] = keywords
        # linkedin-posts soporta filtrado por fecha de publicación
        if portal_name == "linkedin-posts" and today_only:
            config_kwargs["today_only"] = True

        config = info["config_class"](**config_kwargs)
        scraper = info["class"](config)

        try:
            new_jobs = scraper.run()
            total_new += len(new_jobs)
        except Exception as exc:
            logger.error("Error en %s: %s", portal_name, exc)

    logger.info("═" * 50)
    logger.info("TOTAL NUEVAS OFERTAS: %d", total_new)
    logger.info("═" * 50)
    return total_new


def main():
    parser = build_parser()
    args = parser.parse_args()

    logger.info("🚀 Auto Find Job — LATAM")

    # Modo reporte: mostrar ranking sin scrapear
    if args.report:
        from datetime import date as dt_date
        report_date = args.date or dt_date.today().isoformat()
        print_ranked_report(
            min_score=args.min_score,
            scraped_date=report_date,
            limit=50,
        )
        return

    # Re-calcular scores
    if args.rescore:
        db = DatabaseManager()
        updated = db.update_scores(score_job)
        logger.info("Scores actualizados: %d ofertas", updated)
        return

    logger.info("Portales: %s", ", ".join(args.portals))
    logger.info("País: %s", args.country)
    logger.info("Keywords: %s", args.keywords or "default")

    # Normalizar keywords: split por coma si se pasaron así
    keywords = args.keywords
    if keywords:
        expanded = []
        for kw in keywords:
            expanded.extend(k.strip() for k in kw.split(",") if k.strip())
        keywords = expanded

    if args.loop:
        logger.info("Modo loop activado (cada %d min)", SCRAPE_INTERVAL_MINUTES)
        while True:
            run_once(args.portals, args.country, keywords, args.pages,
                     today_only=args.today)
            logger.info("Esperando %d minutos...", SCRAPE_INTERVAL_MINUTES)
            time.sleep(SCRAPE_INTERVAL_MINUTES * 60)
    else:
        run_once(args.portals, args.country, keywords, args.pages,
                 today_only=args.today)


if __name__ == "__main__":
    main()
