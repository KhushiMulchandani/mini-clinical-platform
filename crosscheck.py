"""Recompute the research answer from the raw files, without DuckDB."""
import csv
import sys
from datetime import date


def rows(name):
    with open(f"{sys.argv[1]}/{name}.csv", newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def day(text):
    return date.fromisoformat(text[:10])


first = {}
for r in rows("medications"):
    if "metformin" in r["DESCRIPTION"].lower():
        d = day(r["START"])
        first[r["PATIENT"]] = min(d, first.get(r["PATIENT"], d))

adults = set()
for r in rows("patients"):
    if r["Id"] in first:
        born, start = day(r["BIRTHDATE"]), first[r["Id"]]
        age = start.year - born.year - ((start.month, start.day) < (born.month, born.day))
        if age >= 18:
            adults.add(r["Id"])

diabetic = {r["PATIENT"] for r in rows("conditions") if r["CODE"] == "44054006"}
high = {r["PATIENT"] for r in rows("observations")
        if r["CODE"] == "4548-4" and r["PATIENT"] in first
        and day(r["DATE"]) > first[r["PATIENT"]] and float(r["VALUE"]) > 5.7}

print("Cross-check answer:", len(adults & diabetic & high))