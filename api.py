"""Count-only query API over the anonymized data. No endpoint returns records."""
import duckdb
from fastapi import FastAPI, HTTPException

from privacy import DB_PATH, MIN_COUNT, safe_count

app = FastAPI(title="Mini Clinical Data Platform")


def count_patients(table, where, params):
    with duckdb.connect(DB_PATH, read_only=True) as con:
        sql = f"SELECT count(DISTINCT PATIENT) FROM {table} WHERE {where}"
        count = safe_count(con.execute(sql, params).fetchall()[0][0])
    if count is None:
        raise HTTPException(403, f"Refused: fewer than {MIN_COUNT} patients match")
    return {"patients": count}


@app.get("/count/diagnosis")
def by_diagnosis(code: str):
    """Patients with a SNOMED diagnosis code."""
    return count_patients("conditions", "CODE = ?", [code])


@app.get("/count/drug")
def by_drug(name: str):
    """Patients prescribed a generic ingredient, e.g. metformin."""
    where = "list_contains(string_split(GENERIC_NAME, ' / '), ?)"
    return count_patients("medications", where, [name.strip().lower()])


@app.get("/count/lab")
def by_lab(code: str, above: float | None = None, below: float | None = None):
    """Patients with a numeric result for a LOINC code, optionally in a range."""
    where, params = """CODE = ? AND "TYPE" = 'numeric'""", [code]
    for operator, limit in ((">", above), ("<", below)):
        if limit is not None:
            where += f' AND TRY_CAST("VALUE" AS DOUBLE) {operator} ?'
            params.append(limit)
    return count_patients("observations", where, params)