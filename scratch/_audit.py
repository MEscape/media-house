import sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
c=sqlite3.connect("scratch/aldi-gemini/production_project.db")
print([r[1] for r in c.execute("pragma table_info(audit)")])
for r in c.execute("select * from audit"): print(r)
