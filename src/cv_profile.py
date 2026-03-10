"""
Perfil del candidato extraído del CV.
Define skills, roles y experiencia para el sistema de matching.
"""

# ── Skills con pesos (1-3) ────────────────────────────────
# 3 = core skill, 2 = competente, 1 = conocimiento básico
SKILLS = {
    # Mobile (core)
    "flutter": 3,
    "dart": 3,
    "ios": 2,
    "android": 2,
    "xcode": 1,
    "mobile": 3,
    # Frontend (core)
    "react": 3,
    "next.js": 3,
    "nextjs": 3,
    "typescript": 3,
    "javascript": 3,
    "tailwindcss": 2,
    "tailwind": 2,
    "vue": 1,
    "astro": 1,
    "shadcn": 1,
    "radix": 1,
    "html": 1,
    "css": 1,
    "frontend": 3,
    "front end": 3,
    "front-end": 3,
    # Backend
    "node.js": 3,
    "nodejs": 3,
    "node": 3,
    "nest.js": 2,
    "nestjs": 2,
    "python": 2,
    "rest": 2,
    "api": 2,
    "apis": 2,
    "websocket": 2,
    "websockets": 2,
    "oauth": 1,
    "backend": 3,
    "back end": 3,
    "back-end": 3,
    # Data / DB
    "postgresql": 2,
    "postgres": 2,
    "supabase": 3,
    "firebase": 2,
    "elasticsearch": 2,
    "sql": 2,
    "sqlite": 1,
    # Cloud / Infra
    "docker": 2,
    "aws": 2,
    "ec2": 1,
    "lambda": 1,
    "vercel": 2,
    "ci/cd": 2,
    "github actions": 2,
    "devops": 1,
    # Low level
    "c++": 1,
    "c#": 1,
    # IA / Agentes
    "openai": 1,
    "ia": 1,
    "inteligencia artificial": 1,
    "machine learning": 1,
    "n8n": 1,
    "agentes": 1,
    # Integraciones
    "stripe": 1,
    "afip": 1,
    "arca": 1,
    "hubspot": 1,
    "salesforce": 1,
    # Metodología
    "clean architecture": 1,
    "jest": 1,
    "cypress": 1,
    "testing": 1,
    "git": 1,
    "scrum": 1,
    "agile": 1,
    "ágil": 1,
}

# ── Roles que matchean con el perfil ──────────────────────
# Peso 1-3: 3 = rol exacto, 2 = cercano, 1 = aceptable
ROLE_KEYWORDS = {
    "full stack": 3,
    "fullstack": 3,
    "full-stack": 3,
    "mobile": 3,
    "flutter": 3,
    "react": 3,
    "frontend": 2,
    "front end": 2,
    "front-end": 2,
    "backend": 2,
    "back end": 2,
    "back-end": 2,
    "software engineer": 3,
    "software developer": 3,
    "desarrollador": 3,
    "developer": 3,
    "ingeniero de software": 3,
    "web developer": 2,
    "programador": 2,
    "tech lead": 2,
    "lead developer": 2,
    "devops": 1,
    "data engineer": 1,
}

# ── Seniority preferido ──────────────────────────────────
# Con 5+ años, apuntar a Semi-Senior / Senior
SENIORITY_KEYWORDS = {
    "senior": 3,
    "sr": 3,
    "sr.": 3,
    "semi senior": 2,
    "semi-senior": 2,
    "ssr": 2,
    "ssr.": 2,
    "lead": 2,
    "mid": 1,
    "junior": -1,  # resta puntos
    "jr": -1,
    "jr.": -1,
    "trainee": -2,
    "pasante": -2,
    "becario": -2,
}

# ── Bonus keywords ────────────────────────────────────────
BONUS_KEYWORDS = {
    "remoto": 2,
    "remote": 2,
    "híbrido": 1,
    "hybrid": 1,
    "startup": 1,
    "producto": 1,
    "product": 1,
    "usd": 2,
    "dólares": 2,
    "dollars": 2,
}

# Años de experiencia del candidato
YEARS_EXPERIENCE = 5
