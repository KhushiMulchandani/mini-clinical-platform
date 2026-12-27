# Mini Clinical Data Platform

A pipeline that turns four raw patient CSV files into one clean, anonymized dataset, with a count-only query API.

Built for Dumroo Hackathon 2026, Problem 3. All patient data is synthetic.

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Developed on Windows with Python 3.14.

## Run

```
python pipeline.py --data <folder with the four CSV files>
```

This loads, cleans, shifts dates, anonymizes, saves to `output/clean.duckdb` and prints the research answer.

**Research question:** How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

**Answer on the provided data: 66.** `python crosscheck.py <data folder>` recomputes it from the raw files in plain Python, as an independent check.

## Query API

Run the pipeline first, then:

```
uvicorn api:app
```

Open http://127.0.0.1:8000/docs.

| Endpoint | Example |
|---|---|
| Patients by diagnosis | `/count/diagnosis?code=44054006` |
| Patients by drug | `/count/drug?name=metformin` |
| Patients by lab value | `/count/lab?code=4548-4&above=5.7` |

Only counts are returned. Counts under 10 are refused with HTTP 403.

## Tests

```
python -m pytest tests -v
```

The tests use made-up bad inputs: an impossible date, an unknown patient, a wrong unit, a non-numeric result, a duplicate row, a STOP date before START, leaked identifiers and a query that singles out one patient.

## Cleaning rules

Rows affected on the provided data:

| Rule | Rows |
|---|---|
| Exact duplicate rows removed (observations) | 1,249 |
| STOP before START: row kept, STOP blanked (medications) | 70 |
| Generic drug name added | 371,210 |
| `[iU]/L` renamed to `U/L` | 30 |
| eGFR unit label unified | 14,640 |
| Globulin labelled `g/L` but holding `g/dL` values: relabelled | 12,773 |

- Timestamps are reduced to the calendar date as written, with no time zone conversion.
- Rows with a missing required field, an invalid date or an unknown patient are rejected.
- Numeric lab results that are not numbers, or use an unexpected unit, are rejected.
- HbA1c in `mmol/mol` is converted to `%`.
- A blank STOP means ongoing. Text results have no unit.

Every rejection and fix is logged in the `rejected` table of the output, and normalization counts are in `changes`.

## Privacy

- Patient IDs, names, addresses, SSN, driver's licence and passport numbers are replaced with made-up IDs, hashed with a secret key.
- The key is created on first run in `.secret_key` and is not committed. IDs stay the same between runs that use the same key.
- Other identifying columns (birthplace, coordinates, encounter and payer IDs and so on) are dropped.
- Raw data is processed in memory. Only anonymized tables are written to disk.
- Each patient's dates are shifted back by one secret offset, which keeps the gaps between events. The offset is chosen so that age at first metformin does not change.

### Several queries that reveal one person

Refusing small counts is not enough. If "above 5.7" returns 100 patients and "above 5.8" returns 99, the difference is one person.

This is not implemented. I would handle it in layers:

1. Allow only fixed thresholds, so ranges cannot be narrowed step by step.
2. Keep a log of answered queries per user, and refuse a new one if its patient set differs from an earlier one by 1 to 9 patients.
3. Require login and limit the number of queries.
4. For wider access, add random noise to counts (differential privacy).

## Own feature: unit label detective

While exploring, I found that globulin results labelled `g/L` were really `g/dL`. `unit_audit.py` checks for this automatically: when one test arrives under two units, it tests whether the values agree after conversion, or only without it. It reports to the `unit_audit` table and changes no data.

## Files

| File | Purpose |
|---|---|
| `pipeline.py` | Runs everything |
| `ingest.py` | Loading, validation, rejection log |
| `normalize.py` | Generic drug names and units |
| `unit_audit.py` | Unit label detective |
| `dateshift.py` | Per-patient date shifting |
| `privacy.py` | Anonymization, saving, small-count rule |
| `research.py` | The research query |
| `api.py` | Query API |
| `crosscheck.py` | Independent check of the answer |
| `profile.py`, `explore.py` | Data exploration |

## Limits

- Drug names are parsed with rules and a short brand list. An unlisted brand stays as written.
- The unit rules cover the cases found in this data plus HbA1c. The expected unit for other tests is the most common one.
- Free-text observation values are not scanned for identifying details.
- Demographics are kept, so the dataset is pseudonymized and should not be released publicly.
- The API has no login or query log.

## Data

Coherent Data Set, MITRE, CC BY 4.0. The data is not included in this repository.
