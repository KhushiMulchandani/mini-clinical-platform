from pathlib import Path

# table: (required columns, date columns)
TABLES = {
    "patients": (["Id", "BIRTHDATE"], ["BIRTHDATE", "DEATHDATE"]),
    "conditions": (["PATIENT", "CODE", "START"], ["START", "STOP"]),
    "medications": (["PATIENT", "CODE", "START"], ["START", "STOP"]),
    "observations": (["PATIENT", "CODE", "DATE", "VALUE"], ["DATE"]),
}


def as_date(column):
    """Take the calendar date as written, ignoring any time part."""
    return f'TRY_CAST(left("{column}", 10) AS DATE)'


def load(con, folder):
    con.execute("CREATE TABLE rejected (source VARCHAR, row_number BIGINT, reason VARCHAR)")

    for table, (required, dates) in TABLES.items():
        path = (Path(folder) / f"{table}.csv").as_posix().replace("'", "''")
        con.execute(f"""CREATE TEMP TABLE raw AS SELECT row_number() OVER () AS rn, *
                        FROM read_csv('{path}', header=true, all_varchar=true)""")
        columns = [r[0] for r in con.execute("DESCRIBE raw").fetchall() if r[0] != "rn"]
        all_columns = ", ".join(f'"{c}"' for c in columns)

        rules = [("copy > 1", "duplicate row")]
        rules += [(f'"{c}" IS NULL', f"missing {c}") for c in required]
        rules += [(f'"{c}" IS NOT NULL AND {as_date(c)} IS NULL', f"invalid {c}") for c in dates]
        # if "STOP" in dates:
        #     rules.append((f"{as_date('STOP')} < {as_date('START')}", "STOP before START"))
        if table == "patients":
            rules.append(("id_copy > 1", "repeated patient Id"))
            id_copy = ', row_number() OVER (PARTITION BY "Id" ORDER BY rn) AS id_copy'
        else:
            rules.append(("PATIENT NOT IN (SELECT Id FROM clean_patients)", "unknown patient"))
            id_copy = ""

        cases = " ".join(f"WHEN {test} THEN '{reason}'" for test, reason in rules)
        con.execute(f"""CREATE TEMP TABLE checked AS
            SELECT *, CASE {cases} END AS reason FROM (
                SELECT *, row_number() OVER (PARTITION BY {all_columns} ORDER BY rn) AS copy {id_copy}
                FROM raw)""")

        con.execute(f"""INSERT INTO rejected
            SELECT '{table}', rn, reason FROM checked WHERE reason IS NOT NULL""")
        converted = ", ".join(f'{as_date(c)} AS "{c}"' for c in dates)
        con.execute(f"""CREATE TEMP TABLE clean_{table} AS
            SELECT * REPLACE ({converted})
            FROM (SELECT rn,{all_columns} FROM checked WHERE reason IS NULL)""")
        if "STOP" in dates:
            con.execute(f"""INSERT INTO rejected
            SELECT '{table}', rn, 'STOP before START (row kept, STOP blanked)' FROM checked
            WHERE reason IS NULL AND {as_date('STOP')} < {as_date('START')}""")
            con.execute(f'UPDATE clean_{table} SET "STOP" = NULL WHERE "STOP" < "START"')
        con.execute("DROP TABLE raw")
        con.execute("DROP TABLE checked")