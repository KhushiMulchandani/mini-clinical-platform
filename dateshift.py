"""Move all of a patient's dates back by one secret, per-patient number of days."""
from privacy import load_key

DATE_COLUMNS = {
    "patients": ("Id", ["BIRTHDATE", "DEATHDATE"]),
    "conditions": ("PATIENT", ["START", "STOP"]),
    "medications": ("PATIENT", ["START", "STOP"]),
    "observations": ("PATIENT", ["DATE"]),
}


def shift_dates(con):
    key = load_key()
    # Leap days can change an age in years by one near a birthday. So try several
    # offsets and keep the first that preserves the age at first metformin.
    # Fallback: 1461 days (four years) keeps the calendar day, so age is unchanged.
    con.execute(f"""CREATE TEMP TABLE offsets AS
        WITH first_metformin AS (
            SELECT PATIENT, min("START") AS first_date FROM clean_medications
            WHERE GENERIC_NAME ILIKE '%metformin%' GROUP BY PATIENT),
        candidates AS (
            SELECT Id, BIRTHDATE, attempt, -(1 + CAST(
                '0x' || left(sha256('{key}shift' || Id || attempt), 8) AS BIGINT) % 365)::INTEGER AS days
            FROM clean_patients, range(20) t(attempt)),
        safe AS (
            SELECT c.Id, arg_min(c.days, c.attempt) AS days
            FROM candidates c LEFT JOIN first_metformin m ON m.PATIENT = c.Id
            WHERE m.first_date IS NULL
               OR date_sub('year', c.BIRTHDATE + c.days, m.first_date + c.days)
                = date_sub('year', c.BIRTHDATE, m.first_date)
            GROUP BY c.Id)
        SELECT p.Id, coalesce(s.days, -1461) AS days
        FROM clean_patients p LEFT JOIN safe s USING (Id)""")

    for table, (patient, columns) in DATE_COLUMNS.items():
        changes = ", ".join(f'"{c}" = t."{c}" + o.days' for c in columns)
        con.execute(f"""UPDATE clean_{table} AS t SET {changes}
                        FROM offsets o WHERE t.{patient} = o.Id""")
    con.execute("DROP TABLE offsets")
