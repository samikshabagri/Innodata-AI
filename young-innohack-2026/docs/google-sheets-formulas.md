# Same logic in Google Sheets (backup demo if the laptop fails)

Columns: A = Record, B = Reported kWh (blank if missing), C = Intake note.
Put the project needs in cells: `H1` = 4 (greenhouse), `H2` = 2 (tool library), `H3` = buffer (e.g. 0 or 0.2).

| Col | Header | Formula (row 2, fill down) |
|---|---|---|
| D | Baseline | `=IF(B2="","Review",IF(B2>=$H$1,"Greenhouse",IF(B2>=$H$2,"Tool library","Review")))` |
| E | kWh in note | `=IFERROR(VALUE(REGEXEXTRACT(C2,"(\d+(?:\.\d+)?)\s*kWh")),"")` |
| F | Safe kWh | `=IF(AND(B2="",E2=""),"",MIN(IF(B2="",E2,B2),IF(E2="",B2,E2)))` |
| G | Gap | `=IF(B2="","missing value",IF(AND(E2<>"",E2<>B2),"conflict",IF(REGEXMATCH(LOWER(C2),"missing"),"missing evidence","")))` |
| I | Improved | `=IF(G2<>"","Review",IF(F2>=$H$1*(1+$H$3),"Greenhouse",IF(F2>=$H$2*(1+$H$3),"Tool library","Review")))` |
| J | Matched on weak evidence (baseline) | `=AND(D2<>"Review",G2<>"")` |

Summary cells:
- Baseline to review: `=COUNTIF(D2:D7,"Review")` → 2
- Improved to review: `=COUNTIF(I2:I7,"Review")` → 4
- Baseline matched on weak evidence: `=COUNTIF(J2:J7,TRUE)` → 2
- Improved matched on weak evidence: 0 (by construction, column I never matches when G is non-empty)
