"""
Genera reportes rankeados de ofertas según el score del CV.
"""
import logging
from datetime import date
from src.db_manager import DatabaseManager
from src.job_matcher import score_label

logger = logging.getLogger(__name__)


def print_ranked_report(min_score: int = 0, scraped_date: str = "",
                        limit: int = 50):
    """Imprime un reporte de ofertas rankeadas por score."""
    db = DatabaseManager()
    jobs = db.get_top_jobs(min_score=min_score, scraped_date=scraped_date,
                           limit=limit)

    if not jobs:
        print("\n⚠️  No se encontraron ofertas con esos filtros.\n")
        return

    today = scraped_date or "todas las fechas"
    print(f"\n{'═' * 80}")
    print(f"  🏆 OFERTAS RANKEADAS POR MATCH CON CV — {today}")
    print(f"  📊 {len(jobs)} ofertas (score >= {min_score})")
    print(f"{'═' * 80}\n")

    current_tier = None
    for i, job in enumerate(jobs, 1):
        score = job["score"]
        label = score_label(score)
        portal = job["portal"]
        title = job["title"]
        company = job["company"] or "N/D"
        location = job["location"] or ""
        url = job["url"]
        salary = job["salary"] or ""
        s_date = job["scraped_date"] or ""

        # Separador visual por tier
        tier = label
        if tier != current_tier:
            current_tier = tier
            print(f"  {'─' * 76}")
            print(f"  {label}")
            print(f"  {'─' * 76}")

        # Línea principal
        print(f"  {i:3d}. [{score:3d}] {title}")
        print(f"       🏢 {company}  📍 {location}")
        details = f"       🌐 {portal}"
        if salary:
            details += f"  💰 {salary}"
        if s_date:
            details += f"  📅 {s_date}"
        print(details)
        print(f"       🔗 {url}")
        print()
