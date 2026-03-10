"""
Gestión de la base de datos SQLite para almacenar ofertas de empleo.
Evita duplicados para no enviar notificaciones repetidas.
"""
import sqlite3
import logging
import os
from datetime import date

from config.settings import DB_PATH

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Administra las operaciones CRUD sobre la tabla de empleos."""

    def __init__(self, db_path: str = DB_PATH):
        os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    portal        TEXT    NOT NULL,
                    title         TEXT    NOT NULL,
                    company       TEXT,
                    location      TEXT,
                    url           TEXT    NOT NULL UNIQUE,
                    description   TEXT,
                    salary        TEXT,
                    score         INTEGER DEFAULT 0,
                    scraped_date  TEXT,
                    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Migración: agregar columnas si la tabla ya existía sin ellas
            existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "score" not in existing_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN score INTEGER DEFAULT 0")
            if "scraped_date" not in existing_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN scraped_date TEXT")
            if "posted_date" not in existing_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN posted_date TEXT")
            conn.commit()
        logger.info("Base de datos inicializada en %s", self.db_path)

    def job_exists(self, url: str) -> bool:
        """Verifica si una oferta ya fue guardada (por URL)."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT 1 FROM jobs WHERE url = ?", (url,))
            return cursor.fetchone() is not None

    def save_job(self, portal: str, title: str, company: str,
                 location: str, url: str, description: str = "",
                 salary: str = "", score: int = 0,
                 posted_date: str = "") -> bool:
        """Guarda una oferta nueva. Devuelve True si fue insertada."""
        if self.job_exists(url):
            return False
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO jobs (portal, title, company, location, url, description, salary, score, scraped_date, posted_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (portal, title, company, location, url, description, salary, score,
                 date.today().isoformat(), posted_date or None),
            )
            conn.commit()
        logger.debug("Guardada: %s – %s (score=%d)", title, company, score)
        return True

    def get_recent_jobs(self, portal: str = "", limit: int = 20):
        """Devuelve las ofertas más recientes."""
        with self._get_connection() as conn:
            if portal:
                cursor = conn.execute(
                    "SELECT * FROM jobs WHERE portal = ? ORDER BY created_at DESC LIMIT ?",
                    (portal, limit),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            return cursor.fetchall()

    def get_top_jobs(self, min_score: int = 0, scraped_date: str = "",
                     limit: int = 50):
        """Devuelve ofertas rankeadas por score."""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM jobs WHERE score >= ?"
            params: list = [min_score]
            if scraped_date:
                query += " AND scraped_date = ?"
                params.append(scraped_date)
            query += " ORDER BY score DESC LIMIT ?"
            params.append(limit)
            return conn.execute(query, params).fetchall()

    def cleanup_old_jobs(self, keep_days_posts: int = 3, keep_days_boards: int = 7) -> dict:
        """
        Elimina ofertas antiguas para mantener la DB limpia.
        - LinkedIn Posts: borra filas con posted_date < hoy - keep_days_posts
        - Otros portales (job boards): borra filas con scraped_date < hoy - keep_days_boards
        Devuelve {'posts': N, 'boards': N} con las cantidades borradas.
        """
        with self._get_connection() as conn:
            # LinkedIn Posts: limpiar por posted_date
            cur_posts = conn.execute(
                "DELETE FROM jobs WHERE portal = 'LinkedIn Posts' AND posted_date IS NOT NULL "
                "AND posted_date < date('now', ?)",
                (f"-{keep_days_posts} days",),
            )
            # Otros portales: limpiar por scraped_date
            cur_boards = conn.execute(
                "DELETE FROM jobs WHERE portal != 'LinkedIn Posts' AND scraped_date IS NOT NULL "
                "AND scraped_date < date('now', ?)",
                (f"-{keep_days_boards} days",),
            )
            conn.commit()
        deleted = {"posts": cur_posts.rowcount, "boards": cur_boards.rowcount}
        if deleted["posts"] or deleted["boards"]:
            logger.info(
                "Limpieza DB: %d LinkedIn Posts viejos, %d ofertas de job boards viejas eliminadas",
                deleted["posts"], deleted["boards"],
            )
        return deleted

    def update_scores(self, scorer_fn):
        """Re-calcula scores para todas las ofertas sin score."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT id, title, company, description, location, salary FROM jobs WHERE score = 0 OR score IS NULL"
            ).fetchall()
            updated = 0
            for row in rows:
                result = scorer_fn(
                    title=row[1], company=row[2] or "",
                    description=row[3] or "", location=row[4] or "",
                    salary=row[5] or "",
                )
                conn.execute("UPDATE jobs SET score = ? WHERE id = ?", (result["score"], row[0]))
                updated += 1
            conn.commit()
            return updated
