# CMF bulletin — expected format (Day 9 assumption)

No real CMF bulletin was in the repository when the parser was written, so
`backend/data/cmf_parser.py` follows the format below. **Owner: drop one real bulletin into
`backend/data/raw/`, run `make parse-cmf ARGS=--dry-run` and adjust the regexes if rows are
missed or names come out wrong.**

## What the parser reads
The text pypdf extracts in *layout* mode (one table row per line, columns separated by 2+ spaces):

```
CONSEIL DU MARCHE FINANCIER - Bulletin officiel
Valeurs liquidatives au 05/12/2026                       <- bulletin date (header)
N  Denomination                 Gestionnaire        Date         VL
1  SICAV EXEMPLE OBLIGATAIRE    Gestion A           05/12/2026   104,123
2  FCP EXEMPLE ACTIONS          Gestion B           1 234,567    1 236,001
```

| Part | Rule |
|---|---|
| Bulletin date | first `Valeurs liquidatives au/du dd/mm/yyyy`, `Situation au ...` or `VL au ...` in the document |
| Row | optional row number · fund name (first column) · other columns · optional `dd/mm/yyyy` · one or more NAVs |
| NAV | French format: `104,123`, `1 234,567`, `1.234,567` (up to 6 decimals), must be > 0; **the last number on the line is the day's NAV** (e.g. "VL veille / VL du jour") |
| Date | the row's own date, else the bulletin date; a row with neither is an error |
| Fund | the printed name is matched to our fund code with `backend/data/raw/fund_aliases.csv` (`name,code`), ignoring case, accents and extra spaces. Unknown names are listed, never guessed |
| Source | `cmf:<pdf file name>` (max 64 chars) in `nav_prices.source` |

Lines that do not end with a French-format number (titles, headers, page numbers) are ignored.

## Second source
`make crosscheck ARGS="primary.csv secondary.csv"` compares two NAV CSVs
(`fund_code,date,nav,source`, e.g. one exported from the CMF bulletins and one from the BVMT /
the manager's site) and writes every overlapping day whose relative gap is > 1% to `data_flags`.

## Files the owner must provide
- `backend/data/raw/*.pdf` — CMF bulletins (daily/weekly OPCVM NAV tables).
- `backend/data/raw/fund_aliases.csv` — `name,code` for every fund (name exactly as printed).
- A second NAV source as CSV (`fund_code,date,nav,source`).
- `backend/data/prospectuses/*.pdf` — fund prospectuses / KIDs (text PDFs; scanned ones need OCR).
