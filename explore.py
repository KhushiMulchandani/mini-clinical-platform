import sys
import duckdb

folder = sys.argv[1]
for t in ["patients", "conditions", "medications", "observations"]:
    duckdb.sql(f"CREATE VIEW {t} AS SELECT * FROM read_csv('{folder}/{t}.csv', header=true, all_varchar=true)")

def show(title, query):
    print(f"\n=== {title}")
    duckdb.sql(query).show(max_rows=40, max_width=200)

show("HbA1c units and values", """
    SELECT UNITS, count(*) AS n, min(TRY_CAST(VALUE AS DOUBLE)) AS low,
           max(TRY_CAST(VALUE AS DOUBLE)) AS high,
           count(*) - count(TRY_CAST(VALUE AS DOUBLE)) AS not_numbers
    FROM observations WHERE CODE = '4548-4' GROUP BY UNITS""")

show("Metformin names", """
    SELECT CODE, DESCRIPTION, count(*) AS n FROM medications
    WHERE DESCRIPTION ILIKE '%metformin%' GROUP BY ALL""")

for t in ["conditions", "medications", "observations"]:
    show(f"Unknown patients in {t}", f"""
        SELECT count(*) AS n FROM {t}
        WHERE PATIENT NOT IN (SELECT Id FROM patients)""")

show("Blank UNITS by type", """
    SELECT TYPE, count(*) AS n FROM observations WHERE UNITS IS NULL GROUP BY TYPE""")

show("Lab codes with more than one unit", """
    SELECT CODE, string_agg(DISTINCT UNITS, ' | ') AS units FROM observations
    GROUP BY CODE HAVING count(DISTINCT UNITS) > 1""")