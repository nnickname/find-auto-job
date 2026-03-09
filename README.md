# 🔍 Auto Find Job — LATAM

Scraper modular de ofertas de empleo para portales de trabajo en Latinoamérica, con notificaciones por Telegram.

## 📋 Portales soportados

| Portal | Países | Dificultad |
|---|---|---|
| **Computrabajo** | AR, MX, CO, CL, PE, EC | ⭐ Fácil |
| **Bumeran** | AR, MX, PE, EC, PA, VE | ⭐ Fácil |
| **GetOnBoard** | CL, CO, MX, AR, PE, Remoto | ⭐⭐ Media |
| **OCC Mundial** | MX | ⭐⭐ Media |
| **Trabajando.com** | CL, PE, CO | ⭐ Fácil |

## 🚀 Instalación

```bash
# Clonar el repo
git clone <tu-repo-url>
cd auto-find-job

# Crear entorno virtual
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # Linux/Mac

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tu TELEGRAM_TOKEN y TELEGRAM_CHAT_ID
```

## ⚙️ Uso

### Ejecutar todos los portales (Argentina)
```bash
python main.py --country ar
```

### Solo Computrabajo y Bumeran en México
```bash
python main.py --portals computrabajo bumeran --country mx
```

### Buscar keywords específicos
```bash
python main.py --keywords python backend devops --country co
```

### Modo loop continuo (cada 60 min)
```bash
python main.py --loop --country ar
```

### Todas las opciones
```bash
python main.py --portals computrabajo bumeran getonboard occ trabajando \
               --country ar \
               --keywords python backend \
               --pages 5 \
               --loop
```

## 🏗️ Arquitectura

```
auto-find-job/
├── main.py                         # Punto de entrada
├── config/
│   ├── base_config.py              # BaseConfig (dataclass base)
│   └── settings.py                 # Variables de entorno
├── src/
│   ├── base_scraper.py             # BaseScraper (clase abstracta)
│   ├── db_manager.py               # SQLite manager
│   ├── telegram_notifier.py        # Notificaciones Telegram
│   ├── computrabajo_scraper.py     # Computrabajo
│   ├── bumeran_scraper.py          # Bumeran
│   ├── getonboard_scraper.py       # GetOnBoard
│   ├── occ_scraper.py              # OCC Mundial
│   └── trabajando_scraper.py       # Trabajando.com
├── data/
│   └── jobs.db                     # SQLite (auto-generado)
├── .env.example
├── .gitignore
└── requirements.txt
```

### Agregar un nuevo portal

1. Crear `src/nuevo_portal_scraper.py`
2. Crear un `NuevoPortalConfig(BaseConfig)` con los datos del portal
3. Crear un `NuevoPortalScraper(BaseScraper)` implementando:
   - `build_search_url(keyword, page) -> str`
   - `parse_job_listings(soup) -> List[JobOffer]`
4. Registrarlo en `AVAILABLE_SCRAPERS` en `main.py`

## 🔔 Telegram (opcional)

1. Hablar con [@BotFather](https://t.me/BotFather) y crear un bot
2. Obtener el `TELEGRAM_TOKEN`
3. Enviar un mensaje al bot y obtener tu `CHAT_ID` via `https://api.telegram.org/bot<TOKEN>/getUpdates`
4. Agregar ambos valores al archivo `.env`

## ⚠️ Notas

- Los **CSS selectors** de cada portal pueden cambiar con el tiempo. Si un scraper deja de encontrar ofertas, revisar los selectors en el archivo correspondiente.
- Para **LinkedIn**, se recomienda usar Playwright/Selenium por el anti-bot. Este proyecto usa `requests + BeautifulSoup` (scraping estático).
- Respetá los términos de uso de cada portal y usá delays razonables entre requests.
