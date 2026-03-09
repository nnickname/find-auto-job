"""
Gestión de la base de datos SQLite para almacenar ofertas de empleo.
Evita duplicados para no enviar notificaciones repetidas.
"""
import sqlite3
import logging
import os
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
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    portal      TEXT    NOT NULL,
                    title       TEXT    NOT NULL,
                    company     TEXT,
                    location    TEXT,
                    url         TEXT    NOT NULL UNIQUE,
                    description TEXT,
                    salary      TEXT,
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
        logger.info("Base de datos inicializada en %s", self.db_path)

    def job_exists(self, url: str) -> bool:
        """Verifica si una oferta ya fue guardada (por URL)."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT 1 FROM jobs WHERE url = ?", (url,))
            return cursor.fetchone() is not None

    def save_job(self, portal: str, title: str, company: str,
                 location: str, url: str, description: str = "",
                 salary: str = "") -> bool:
        """Guarda una oferta nueva. Devuelve True si fue insertada."""
        if self.job_exists(url):
            return False
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO jobs (portal, title, company, location, url, description, salary)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (portal, title, company, location, url, description, salary),
            )
            conn.commit()
        logger.debug("Guardada: %s – %s", title, company)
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
