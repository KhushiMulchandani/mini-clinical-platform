"""Feed the pipeline bad inputs and check how it responds. All data here is made up."""
from datetime import date

import duckdb
import pytest
from fastapi import HTTPException

import api
from dateshift import shift_dates
from ingest import load
from normalize import normalize
from privacy import anonymize, save
from unit_audit import verdict,audit_units

PATIENT_COLUMNS = ("Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,FIRST,LAST,"
                   "ADDRESS,CITY,ZIP,GENDER,RACE,ETHNICITY")
FILES = {
    "patients": [PATIENT_COLUMNS,
                 "real-id-1,1970-01-01,,999-11-2222,S99,X88,Zelda,Quimby,12 Elm St,Salem,01970,F,white,no"],
    "conditions": ["START,STOP,PATIENT,CODE,DESCRIPTION",
                   "2001-01-01,,real-id-1,44054006,Diabetes",
                   "2001-02-30,,real-id-1,1,Impossible date",
                   "2001-01-01,,nobody,44054006,Unknown patient"],
    "medications": ["START,STOP,PATIENT,CODE,DESCRIPTION",
                    "2002-01-01T10:00:00Z,2001-01-01T10:00:00Z,real-id-1,860975,Metformin 500 MG Tablet"],
    "observations": ["DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
                     "2003-01-01T10:00:00Z,real-id-1,4548-4,HbA1c,48,mmol/mol,numeric",
                     "2003-01-02T10:00:00Z,real-id-1,4548-4,HbA1c,120,mg/dL,numeric",
                     "2003-01-03T10:00:00Z,real-id-1,4548-4,HbA1c,high,%,numeric",
                     "2003-01-04T10:00:00Z,real-id-1,4548-4,HbA1c,6.0,%,numeric",
                     "2003-01-04T10:00:00Z,real-id-1,4548-4,HbA1c,6.0,%,numeric"],
}


@pytest.fixture
def con(tmp_path):
    for name, lines in FILES.items():
        (tmp_path / f"{name}.csv").write_text("\n".join(lines) + "\n")
    connection = duckdb.connect()
    load(connection, tmp_path)
    audit_units(connection)
    normalize(connection)
    shift_dates(connection)
    anonymize(connection)
    return connection


def reasons(con, source):
    query = "SELECT reason FROM rejected WHERE source = ?"
    return {row[0] for row in con.execute(query, [source]).fetchall()}


def test_impossible_date_and_unknown_patient_are_rejected(con):
    assert reasons(con, "conditions") == {"invalid START", "unknown patient"}


def test_bad_lab_results_are_rejected(con):
    assert reasons(con, "observations") == {"unexpected unit", "value is not a number", "duplicate row"}


def test_known_other_unit_is_converted(con):
    values = con.execute('SELECT "VALUE" FROM clean_observations ORDER BY "DATE"').fetchall()
    assert values == [("6.5",), ("6.0",)]


def test_stop_before_start_keeps_the_row(con):
    assert con.execute('SELECT "STOP" FROM clean_medications').fetchall() == [(None,)]


def test_no_identifiers_reach_the_output(con, tmp_path):
    save(con, tmp_path / "out")
    out = duckdb.connect(str(tmp_path / "out" / "clean.duckdb"))
    text = str([out.execute(f"SELECT * FROM {t}").fetchall()
                for t in ["patients", "conditions", "medications", "observations", "rejected"]])
    for secret in ["real-id-1", "999-11-2222", "S99", "X88", "Zelda", "Quimby", "Elm St"]:
        assert secret not in text


def test_query_singling_out_one_patient_is_refused(con, tmp_path, monkeypatch):
    save(con, tmp_path / "out")
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "out" / "clean.duckdb"))
    with pytest.raises(HTTPException) as error:
        api.by_diagnosis("44054006")
    assert error.value.status_code == 403


def test_date_shift_keeps_gaps_between_dates(con):
    query = """SELECT date_diff('day', p.BIRTHDATE, m."START"), p.BIRTHDATE
               FROM clean_patients p, clean_medications m"""
    gap, birth = con.execute(query).fetchall()[0]
    assert gap == (date(2002, 1, 1) - date(1970, 1, 1)).days
    assert birth < date(1970, 1, 1)


def test_unit_detective_spots_a_wrong_label():
    assert verdict(("g/dL", 3.3), ("g/L", 2.7)) == "LABEL LIKELY WRONG"
    assert verdict(("g/dL", 3.3), ("g/L", 31.0)) == "labels agree with values"