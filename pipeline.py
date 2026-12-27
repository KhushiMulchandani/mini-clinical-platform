import argparse

import duckdb

from ingest import TABLES, load
from research import answer
from privacy import anonymize, save

parser = argparse.ArgumentParser()
parser.add_argument("--data", required=True, help="folder with the four CSV files")
args = parser.parse_args()

con = duckdb.connect()  # in memory
load(con, args.data)
anonymize(con)
save(con)

for table in TABLES:
    count = con.execute(f"SELECT count(*) FROM clean_{table}").fetchall()[0][0]
    print(f"{table}: {count} clean rows")
con.sql("SELECT source, reason, count(*) AS n FROM rejected GROUP BY ALL").show()
print("Research question answer:", answer(con))