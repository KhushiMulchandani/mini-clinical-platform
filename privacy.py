"""Replace identifiers with stable made-up IDs and keep only useful columns."""
import secrets
from pathlib import Path

KEY_FILE = Path(".secret_key")
DB_PATH = "output/clean.duckdb"
MIN_COUNT = 10


def safe_count(count):
    """Return the count, or None if it is too small to release."""
    return count if count >= MIN_COUNT else None

def load_key():
    if not KEY_FILE.exists():
        KEY_FILE.write_text(secrets.token_hex(32))
    return KEY_FILE.read_text().strip()


def anonymize(con):
    key = load_key()

    def fake(kind, value):
        return f"'{kind}_' || left(sha256('{key}{kind}' || {value}), 16)"

    keep = {
        "patients": f"""{fake('P', 'Id')} AS Id,
            {fake('NAME', 'concat_ws(\' \', "FIRST", "LAST")')} AS name_id,
            {fake('ADDR', "concat_ws(' ', ADDRESS, CITY, ZIP)")} AS address_id,
            {fake('SSN', 'SSN')} AS ssn_id,
            {fake('DL', 'DRIVERS')} AS drivers_id,
            {fake('PASS', 'PASSPORT')} AS passport_id,
            BIRTHDATE, DEATHDATE, GENDER, RACE, ETHNICITY""",
        "conditions": f"""{fake('P', 'PATIENT')} AS PATIENT,
            "START", "STOP", CODE, DESCRIPTION""",
        "medications": f"""{fake('P', 'PATIENT')} AS PATIENT,
            "START", "STOP", CODE, DESCRIPTION, GENERIC_NAME""",
        "observations": f"""{fake('P', 'PATIENT')} AS PATIENT,
            "DATE", CODE, DESCRIPTION, "VALUE", UNITS, "TYPE" """,
    }
    for table, columns in keep.items():
        con.execute(f"CREATE OR REPLACE TEMP TABLE clean_{table} AS SELECT {columns} FROM clean_{table}")


def save(con, folder="output"):
    """Write only the anonymized tables to disk."""
    Path(folder).mkdir(exist_ok=True)
    path = Path(folder) / "clean.duckdb"
    path.unlink(missing_ok=True)
    con.execute(f"ATTACH '{path.as_posix()}' AS out")
    for table in ["patients", "conditions", "medications", "observations"]:
        con.execute(f"CREATE TABLE out.{table} AS SELECT * FROM clean_{table}")
    con.execute("CREATE TABLE out.rejected AS SELECT * FROM rejected")
    con.execute("CREATE TABLE out.changes AS SELECT * FROM changes")
    con.execute("CREATE TABLE out.unit_audit AS SELECT * FROM unit_audit")
    con.execute("DETACH out")