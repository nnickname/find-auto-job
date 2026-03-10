"""Backfill posted_date para todos los posts de LinkedIn que tienen NULL."""
import sqlite3
import re
from datetime import datetime, timezone

con = sqlite3.connect("data/jobs.db")
rows = con.execute(
    "SELECT id, url FROM jobs WHERE portal='LinkedIn Posts' AND posted_date IS NULL"
).fetchall()

updated = 0
for row_id, url in rows:
    m = re.search(r"(?:-|/)activity-(\d{15,})", url)
    if not m:
        continue
    try:
        ms = int(m.group(1)) >> 22
        d = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()
        con.execute("UPDATE jobs SET posted_date=? WHERE id=?", (d, row_id))
        updated += 1
    except Exception:
        pass

con.commit()
con.close()
print(f"Backfill completado: {updated} filas actualizadas de {len(rows)} con NULL")
