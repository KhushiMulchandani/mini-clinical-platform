# AI Log

| Used AI for | What it got wrong | What I changed or rejected |
|---|---|---|
| Choosing the problem, planning, setup steps | | |
| Data profiling script | Used fetchone(), which my DuckDB version rejects | Changed to fetchall() |
| Ingestion | First rejected rows with a bad STOP date | Kept the rows, since START still counts |
| Unit rules | Unit labels in the data can't be trusted: globulin "g/L" values were really g/dL | Relabelled instead of converting |
| Date shifting | A plain random shift can change age in years near a birthday | Choose offsets that keep age at first metformin |
| Unit detective | Verdict was vague for same-sized units | Reworded to point to the data source |