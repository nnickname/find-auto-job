import sqlite3
con = sqlite3.connect("data/jobs.db")
total = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
print(f"Total: {total}\n")

print("── LinkedIn Posts (por posted_date) ─────────────────")
rows = con.execute("""
  SELECT posted_date, COUNT(*) as n FROM jobs
  WHERE portal = 'LinkedIn Posts'
  GROUP BY posted_date ORDER BY posted_date DESC
""").fetchall()
for posted, n in rows:
    print(f"  posted={posted or 'NULL':<14}  n={n}")

print("\n── Job Boards (por scraped_date) ─────────────────────")
rows = con.execute("""
  SELECT portal, scraped_date, COUNT(*) as n FROM jobs
  WHERE portal != 'LinkedIn Posts'
  GROUP BY portal, scraped_date ORDER BY portal, scraped_date DESC
""").fetchall()
for portal, scraped, n in rows:
    print(f"  {(portal or ''):<22}  scraped={scraped or 'NULL':<14}  n={n}")
con.close()
