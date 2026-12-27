import sys
import duckdb

folder = sys.argv[1]

for name in ["patients", "conditions", "medications", "observations"]:
    src = f"read_csv('{folder}/{name}.csv', header=true, all_varchar=true)"
    total = duckdb.sql(f"SELECT count(*) FROM {src}").fetchall()[0][0]
    unique = duckdb.sql(f"SELECT count(*) FROM (SELECT DISTINCT * FROM {src})").fetchall()[0][0]
    columns = duckdb.sql(f"SELECT * FROM {src} LIMIT 0").columns

    print(f"\n=== {name}: {total} rows, {total - unique} duplicate rows")
    print("Columns:", ", ".join(columns))

    checks = ", ".join(f'count(*) - count("{c}")' for c in columns)
    blanks = duckdb.sql(f"SELECT {checks} FROM {src}").fetchall()[0]
    print("Blanks:", {c: n for c, n in zip(columns, blanks) if n})

    if name != "patients":
        for row in duckdb.sql(f"SELECT * FROM {src} LIMIT 2").fetchall():
            print("Sample:", row)