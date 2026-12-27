QUESTION = """
WITH first_metformin AS (
    SELECT PATIENT, min("START") AS first_date
    FROM clean_medications
    WHERE GENERIC_NAME ILIKE '%metformin%'
    GROUP BY PATIENT
)
SELECT count(*)
FROM first_metformin m
JOIN clean_patients p ON p.Id = m.PATIENT
WHERE date_sub('year', p.BIRTHDATE, m.first_date) >= 18
  AND EXISTS (SELECT 1 FROM clean_conditions c
              WHERE c.PATIENT = m.PATIENT AND c.CODE = '44054006')
  AND EXISTS (SELECT 1 FROM clean_observations o
              WHERE o.PATIENT = m.PATIENT AND o.CODE = '4548-4'
                AND o."DATE" > m.first_date
                AND TRY_CAST(o.VALUE AS DOUBLE) > 5.7)
"""


def answer(con):
    return con.execute(QUESTION).fetchall()[0][0]