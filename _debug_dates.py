import sqlite3
import re
from datetime import datetime, timezone

con = sqlite3.connect("data/jobs.db")
rows = con.execute(
    "SELECT url, posted_date FROM jobs WHERE portal='LinkedIn Posts' ORDER BY id DESC LIMIT 15"
).fetchall()
con.close()

print("Ultimas 15 URLs + posted_date en DB:\n")
for url, pd in rows:
    m = re.search(r"-activity-(\d{15,})", url)
    if m:
        ms = int(m.group(1)) >> 22
        decoded = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()
    else:
        decoded = "NO-ID"
    print(f"  db={pd or 'NULL':<12}  decoded={decoded:<12}  ...{url[-55:]}")
