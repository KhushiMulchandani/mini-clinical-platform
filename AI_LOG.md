# AI Log

| Used AI for | What it got wrong | What I changed or rejected |
|---|---|---|
| Choosing the problem, planning, setup steps | | |
| Data profiling script | Used fetchone(), which my DuckDB version rejects | Changed to fetchall() |
| Ingestion code | Put REPLACE after a column list, a syntax error | Selected the columns in a subquery, then applied * REPLACE |
| Unit rules | Unit labels in the data can't be trusted: globulin "g/L" values were really g/dL | Relabelled instead of converting |
| Date shifting | A plain random shift can change age in years near a birthday | Choose offsets that keep age at first metformin |