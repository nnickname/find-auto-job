"""
Configuración base para cada scraper.
Cada scraper hereda de BaseConfig y define sus propios parámetros.
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class BaseConfig:
    """Configuración base que cada scraper debe extender."""
    portal_name: str
    base_url: str
    keywords: List[str] = field(default_factory=lambda: [
        "python", "backend", "developer", "data", "software",
        "fullstack", "frontend", "devops", "qa", "automation"
    ])
    country: str = ""
    pages_to_scrape: int = 3
    delay_between_requests: float = 2.0
