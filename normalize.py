"""Generic drug names and one unit per lab test."""
import re

# Brand-only descriptions cannot be parsed, so they are listed by name.
BRANDS = {
    "camila": "norethindrone", "errin": "norethindrone", "jolivette": "norethindrone",
    "estrostep": "ethinyl estradiol / norethindrone",
    "levora": "ethinyl estradiol / levonorgestrel",
    "seasonique": "ethinyl estradiol / levonorgestrel",
    "natazia": "estradiol valerate / dienogest",
    "norinyl": "mestranol / norethindrone",
    "nuvaring": "ethinyl estradiol / etonogestrel",
    "ortho tri-cyclen": "ethinyl estradiol / norgestimate",
    "trinessa": "ethinyl estradiol / norgestimate",
    "yaz": "drospirenone / ethinyl estradiol",
    "kyleena": "levonorgestrel", "liletta": "levonorgestrel", "mirena": "levonorgestrel",
    "pulmozyme": "dornase alfa", "glucophage": "metformin",
    "24hr nicotine": "nicotine",
}
# Pack size, duration and similar text before the drug name.
PREFIX = re.compile(r"^(nda\d+\s+|abuse-deterrent\s+|[\d.]+\s+(ml|hr|actuat)\s+)+")
STRENGTH = re.compile(r"\s+[\d.]+\s*(mg|unt)\b.*$")
SALT = re.compile(r"\s+(hydrochloride|hydrocholoride|sulfate|sodium|potassium|bitartrate|"
                  r"hydrobromide|bromide|succinate|maleate|acetate|monohydrate|porcine|"
                  r"macrocrystals|modified)$")
KEEP_WHOLE = {"sodium chloride", "ferrous sulfate", "calcium carbonate"}

UNIT_ALIASES = {"[iU]/L": "U/L"}
EGFR, GLOBULIN, HBA1C = "33914-3", "10834-0", "4548-4"


def generic_name(description):
    text = " ".join(description.lower().split())
    for brand, generic in BRANDS.items():
        if text.startswith(brand):
            return generic
    text = PREFIX.sub("", re.sub(r"\s*\[.*?\]", "", text))
    names = []
    for part in re.split(r"\s+/\s+", text):
        for name in STRENGTH.sub("", part).split("/"):
            while name not in KEEP_WHOLE and SALT.search(name):
                name = SALT.sub("", name)
            names.append(name.strip())
    return " / ".join(names)


def normalize(con):
    con.execute("CREATE TABLE changes (rule VARCHAR, rows_affected BIGINT)")
    normalize_drugs(con)
    normalize_units(con)


def normalize_drugs(con):
    found = con.execute("SELECT DISTINCT DESCRIPTION FROM clean_medications").fetchall()
    con.execute("CREATE TEMP TABLE drug_names (description VARCHAR, generic VARCHAR)")
    pairs = [(d, generic_name(d)) for (d,) in found if d]
    if pairs:
        con.executemany("INSERT INTO drug_names VALUES (?, ?)", pairs)
    con.execute("""CREATE OR REPLACE TEMP TABLE clean_medications AS
        SELECT m.*, d.generic AS GENERIC_NAME FROM clean_medications m
        LEFT JOIN drug_names d ON m.DESCRIPTION = d.description""")
    log(con, "generic drug name added", "clean_medications", "GENERIC_NAME IS NOT NULL")


def log(con, rule, table, where):
    count = con.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchall()[0][0]
    con.execute("INSERT INTO changes VALUES (?, ?)", [rule, count])


def apply(con, rule, assignment, where):
    log(con, rule, "clean_observations", where)
    con.execute(f"UPDATE clean_observations SET {assignment} WHERE {where}")


def normalize_units(con):
    number = 'TRY_CAST("VALUE" AS DOUBLE)'
    for old, new in UNIT_ALIASES.items():
        apply(con, f"unit {old} renamed to {new}", f"UNITS = '{new}'", f"UNITS = '{old}'")
    apply(con, "eGFR unit label unified", "UNITS = 'mL/min/{1.73_m2}'",
          f"CODE = '{EGFR}' AND UNITS = 'mL/min'")
    # Values under 10 labelled g/L are really g/dL: relabel, do not divide.
    apply(con, "globulin mislabelled g/L, relabelled g/dL", "UNITS = 'g/dL'",
          f"CODE = '{GLOBULIN}' AND UNITS = 'g/L' AND {number} < 10")
    apply(con, "globulin converted g/L to g/dL",
          f""""VALUE" = CAST(round({number} / 10, 2) AS VARCHAR), UNITS = 'g/dL'""",
          f"CODE = '{GLOBULIN}' AND UNITS = 'g/L'")
    apply(con, "HbA1c converted mmol/mol to %",
          f""""VALUE" = CAST(round({number} / 10.929 + 2.15, 1) AS VARCHAR), UNITS = '%'""",
          f"CODE = '{HBA1C}' AND UNITS = 'mmol/mol'")
    reject_bad_results(con)


def reject_bad_results(con):
    """Reject numeric results that are not numbers or use an unexpected unit."""
    con.execute(f"""CREATE TEMP TABLE expected AS
        SELECT CODE, CASE WHEN CODE = '{HBA1C}' THEN '%' ELSE mode(UNITS) END AS unit
        FROM clean_observations WHERE "TYPE" = 'numeric' GROUP BY CODE""")
    con.execute("""CREATE TEMP TABLE bad AS
        SELECT o.rn, CASE WHEN TRY_CAST(o."VALUE" AS DOUBLE) IS NULL THEN 'value is not a number'
                          ELSE 'unexpected unit' END AS reason
        FROM clean_observations o JOIN expected e USING (CODE)
        WHERE o."TYPE" = 'numeric'
          AND (TRY_CAST(o."VALUE" AS DOUBLE) IS NULL OR o.UNITS IS DISTINCT FROM e.unit)""")
    con.execute("INSERT INTO rejected SELECT 'observations', rn, reason FROM bad")
    con.execute("DELETE FROM clean_observations WHERE rn IN (SELECT rn FROM bad)")