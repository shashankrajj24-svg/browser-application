# BrowseBack

BrowseBack is a local Streamlit application for reviewing browser-history exports. It normalizes timestamps, extracts domains and search terms, supports keyword and date filtering, summarizes browsing activity, and exports findings as CSV or JSON.

The bundled `sample_data/sample_history.csv` contains synthetic demonstration records. The app does not connect to browser profiles, modify evidence, or send data to external services.

## Features

- Dashboard with total visits, unique domains, keyword counts, daily and hourly activity, and top domains.
- CSV import with column and timestamp validation.
- Read-only import of Chromium/Chrome/Edge SQLite history databases (`urls` table).
- Browser-history table search and date-range filtering.
- Investigator-configurable keyword matching and URL search-term extraction.
- Activity heatmap by weekday and UTC hour.
- Domain visit counts and local CSV/JSON exports in `exports/`.
- Explicit validation messages for malformed or unsupported evidence.

## Requirements and setup

Python 3.10 or newer is recommended.

```powershell
cd BrowseBack
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The original copied entry point is retained as `app copy.py`; the supported entry point is `app.py`.

## Import formats

### CSV

Required fields (case-insensitive):

- `url`
- `page_title` or `title`
- `visit_timestamp`, `visit_time`, `timestamp`, `last_visit_time`, `last_visit_date`, `visit_date`, or `datetime`

ISO date strings, Unix seconds/milliseconds, and Chromium's microseconds-since-1601 timestamps are normalized to UTC.

### Chromium SQLite

The SQLite database must contain a `urls` table with `url` and `last_visit_time` columns. A `title` column is optional. BrowseBack opens the database in read-only mode and does not access or modify a live browser profile.

## Exports and privacy

Use **Forensic Report** to create `exports/browseback_findings.csv` or `exports/browseback_findings.json`. Export failures are surfaced in the interface. Uploaded database files are handled through a temporary file that is removed after parsing; other analysis state remains in the current Streamlit session.

Keyword hits are triage results only and do not establish intent. Verify all findings against the original evidence and its provenance.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover timestamp conversion, CSV validation, read-only Chromium loading, URL parsing, summaries, and exports.
