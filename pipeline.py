import argparse

import duckdb

from ingest import TABLES, load
from research import answer
from privacy import anonymize, save, safe_count
from normalize import normalize
from dateshift import shift_dates
from unit_audit import audit_units

parser = argparse.ArgumentParser()
parser.add_argument("--data", required=True, help="folder with the four CSV files")
args = parser.parse_args()

con = duckdb.connect()  # in memory
load(con, args.data)
audit_units(con)
normalize(con)
shift_dates(con)
anonymize(con)
save(con)

for table in TABLES:
    count = con.execute(f"SELECT count(*) FROM clean_{table}").fetchall()[0][0]
    print(f"{table}: {count} clean rows")
con.sql("SELECT source, reason, count(*) AS n FROM rejected GROUP BY ALL").show()
print("Research question answer:", safe_count(answer(con)) or "refused (under 10 patients)")
con.sql("SELECT * FROM changes").show(max_width=200)
con.sql("SELECT * FROM unit_audit").show(max_width=200)