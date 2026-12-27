"""Unit label detective: do a lab's unit labels agree with its numbers?

If one test appears under two units, converting both to a common scale should give
similar typical values. If they only agree *without* converting, a label is wrong.
"""
from itertools import combinations

# Size of one unit relative to others measuring the same thing.
SIZE = {"g/L": 1, "g/dL": 10, "mg/dL": 0.01, "mg/L": 0.001,
        "U/L": 1, "[iU]/L": 1, "mL/min": 1, "mL/min/{1.73_m2}": 1}
MIN_ROWS = 5


def similar(ratio):
    return 0.5 <= ratio <= 2


def verdict(first, second):
    """Each argument is (unit, typical value)."""
    (unit_a, mid_a), (unit_b, mid_b) = first, second
    if unit_a not in SIZE or unit_b not in SIZE:
        return "unknown unit, check manually"
    if similar(mid_a * SIZE[unit_a] / (mid_b * SIZE[unit_b])):
        return "labels agree with values"
    if similar(mid_a / mid_b):
        return "LABEL LIKELY WRONG"
    if SIZE[unit_a] == SIZE[unit_b]:
        return "same unit size, but values differ: check source"
    return "values disagree, check manually"

def audit_units(con):
    """Run on the units as they arrived, before normalization changes them."""
    rows = con.execute(f"""
        SELECT CODE, UNITS, median(TRY_CAST("VALUE" AS DOUBLE)) AS mid
        FROM clean_observations WHERE "TYPE" = 'numeric' AND UNITS IS NOT NULL
        GROUP BY CODE, UNITS HAVING count(TRY_CAST("VALUE" AS DOUBLE)) >= {MIN_ROWS}
        ORDER BY CODE, UNITS""").fetchall()

    groups = {}
    for code, unit, mid in rows:
        groups.setdefault(code, []).append((unit, mid))

    con.execute("CREATE TABLE unit_audit (code VARCHAR, units VARCHAR, verdict VARCHAR)")
    for code, found in groups.items():
        for first, second in combinations(found, 2):
            if first[1] and second[1]:
                con.execute("INSERT INTO unit_audit VALUES (?, ?, ?)",
                            [code, f"{first[0]} vs {second[0]}", verdict(first, second)])
