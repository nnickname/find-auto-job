"""
Sistema de scoring que evalúa cada oferta contra el perfil del CV.
Puntúa de 0 a 100.
"""
import re
import logging
from src.cv_profile import SKILLS, ROLE_KEYWORDS, SENIORITY_KEYWORDS, BONUS_KEYWORDS

logger = logging.getLogger(__name__)


def _normalize(text: str) -> str:
    """Normaliza texto para matching: minúsculas, sin acentos extra."""
    return text.lower().strip()


def _count_matches(text: str, keyword_weights: dict) -> tuple[float, list[str]]:
    """
    Busca keywords en el texto y devuelve (score_acumulado, [keywords encontrados]).
    Usa word-boundary matching para evitar falsos positivos.
    """
    score = 0.0
    matched = []
    text_lower = _normalize(text)

    for keyword, weight in keyword_weights.items():
        kw = _normalize(keyword)
        # Para keywords con puntuación (c#, sr., etc.) usar búsqueda literal
        if re.search(r'[.#+/]', kw):
            if kw in text_lower:
                score += weight
                matched.append(keyword)
        else:
            # Word boundary match
            pattern = r'\b' + re.escape(kw) + r'\b'
            if re.search(pattern, text_lower):
                score += weight
                matched.append(keyword)

    return score, matched


def score_job(title: str, company: str = "", description: str = "",
              location: str = "", salary: str = "") -> dict:
    """
    Evalúa una oferta y devuelve un dict con:
      - score: int (0-100)
      - breakdown: dict con puntajes parciales
      - matched_skills: list de skills encontrados
      - matched_roles: list de roles encontrados
    """
    # Combinar todo el texto disponible
    full_text = f"{title} {company} {description} {location} {salary}"
    title_text = _normalize(title)

    # 1. Skills match (max ~40 pts)
    skill_score, matched_skills = _count_matches(full_text, SKILLS)
    # Normalizar: el max teórico es alto, escalar a 40
    skill_pts = min(40.0, skill_score * 4)

    # 2. Role match en título (max 25 pts)
    role_score, matched_roles = _count_matches(title_text, ROLE_KEYWORDS)
    role_pts = min(25.0, role_score * 6)

    # 3. Seniority match en título (max 15 pts, puede restar)
    seniority_score, matched_seniority = _count_matches(title_text, SENIORITY_KEYWORDS)
    # También buscar en descripción por si dice "3-5 años de experiencia"
    if not matched_seniority:
        seniority_score, matched_seniority = _count_matches(full_text, SENIORITY_KEYWORDS)
    seniority_pts = max(-10.0, min(15.0, seniority_score * 5))

    # 4. Bonus keywords (max 10 pts)
    bonus_score, matched_bonus = _count_matches(full_text, BONUS_KEYWORDS)
    bonus_pts = min(10.0, bonus_score * 3)

    # 5. Densidad: si tiene muchos skills → más relevante (max 10 pts)
    density_pts = min(10.0, len(matched_skills) * 1.5)

    # Total
    raw_score = skill_pts + role_pts + seniority_pts + bonus_pts + density_pts
    final_score = max(0, min(100, round(raw_score)))

    return {
        "score": final_score,
        "breakdown": {
            "skills": round(skill_pts, 1),
            "role": round(role_pts, 1),
            "seniority": round(seniority_pts, 1),
            "bonus": round(bonus_pts, 1),
            "density": round(density_pts, 1),
        },
        "matched_skills": matched_skills,
        "matched_roles": matched_roles,
        "matched_seniority": matched_seniority,
        "matched_bonus": matched_bonus,
    }


def score_label(score: int) -> str:
    """Devuelve una etiqueta visual para el score."""
    if score >= 80:
        return "🔥 EXCELENTE"
    if score >= 60:
        return "⭐ MUY BUENA"
    if score >= 40:
        return "👍 BUENA"
    if score >= 20:
        return "🔹 REGULAR"
    return "⚪ BAJA"
