import sqlite3
import sys
from datetime import date, timedelta

# Forzar UTF-8 en la salida para emojis
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

con = sqlite3.connect("data/jobs.db")

total = con.execute("SELECT COUNT(*) FROM jobs WHERE portal='LinkedIn Posts'").fetchone()[0]
recents = con.execute(
    "SELECT COUNT(*) FROM jobs WHERE portal='LinkedIn Posts' AND posted_date >= date('now','-1 day')"
).fetchone()[0]
rows = con.execute(
    "SELECT score, title, location, posted_date FROM jobs WHERE portal='LinkedIn Posts' ORDER BY posted_date DESC, score DESC LIMIT 25"
).fetchall()

today = date.today().isoformat()
yesterday = (date.today() - timedelta(days=1)).isoformat()

print(f"Total posts guardados: {total}  |  Ultimas 48h (hoy/ayer UTC): {recents}\n")
print("Top 25 mas recientes por score:\n")
for score, title, loc, posted in rows:
    if posted == today:
        tag = " ★ HOY "
    elif posted == yesterday:
        tag = " ◆ AYER"
    elif posted:
        tag = f" [{posted}]"
    else:
        tag = " [?]   "
    print(f"  [{score:>3}]{tag}  {title[:65]}")
    print(f"         {loc[:50]}")
    print()

con.close()
