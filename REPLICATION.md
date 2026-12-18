# Replicating the FRN cash flows and stress tests

The archived inputs are sufficient. Run commands at the repository root, using ordinary Python with assertions enabled. The tests used CPython 3.12.14 on Windows x64. Files use UTF-8 with LF line endings.

## Clean run

Copy only `data/`, `code/` and `requirements.txt` to an empty directory. In a fresh Python environment run

```sh
python -m pip install -r requirements.txt
python -B code/rebuild.py
python -B code/audit.py
python -B code/report.py
python -B code/design.py
```

The first three calculations use only the standard library. The last uses SciPy’s HiGHS linear programming solver as a check on exact rational policy calculations. No network is needed after package installation. A small floating-point discrepancy in the last decimals of a numerical cross-check is possible across platforms. [REPRODUCED.txt](REPRODUCED.txt) lists the verified file hashes for the recorded run.

## Input contracts

The four compact tables come from the [U.S. Treasury Fiscal Data API](https://fiscaldata.treasury.gov/api-documentation/). [sources.json](data/sources.json) gives exact URLs, hashes of the downloaded responses, coverage and hashes of the extracts. The long date is the calendar date. All joins take place locally. The source code checks that original dated dates and FRN identifiers correspond one to one. The original dated date is used in place of the security identifier in the frozen tables. Extraction retains the source strings, including the literal `null`. Financial records contain no investor names.

| File | Rows | Selection and units |
| --- | ---: | --- |
| [sales.csv](data/sales.csv) | 155 | FRN issue dates through 2026-09-30. Values of spread and determination rate are percentage points. Amounts accepted, outstanding and offered are dollars. Dates of auction and delivery may differ. |
| [bills.csv](data/bills.csv) | 665 | 13-week auctions from January 2014 through September 2026. Use issue to maturity for the actual tenor and auction date for effective timing. High discount rate is in percentage points. |
| [faces.csv](data/faces.csv) | 297 | MSPD Table 3 marketable FRNs. For each vintage retain only monthly statements for months with a sale of that security. Each issue row’s issued amount is in millions of dollars. Do not repeat a security total on every tranche. |
| [daily.csv](data/daily.csv) | 2,348 | Daily file observed 2026-12-18, restricted to the 51 vintage keys and accrual starts through September 2026. Seven keys remain. Accrual starts on 2025-01-31. Dollar amounts are per $100. Record date in the API is the file date. |

For a new download into a nonexistent directory, use `python -B code/source.py --fresh new-download`. For saved original JSON responses in a directory named `raw/` under another directory, run `python -B code/source.py --local that-directory` (filenames frna.json, bills.json, flt.json and fr.json). These commands create a separate data directory under the named destination. The script requires an unpaginated response that fits each specified page. The auction sample ends with September 2026. A later vintage of Treasury’s rolling daily file can have a different universe even with the same cutoff. Use the supplied frozen files for exact replication.

## Output map

* [events.csv](results/events.csv) gives old and new bill tenors, converted yields, daily differences, window lengths, faces, accrued-interest offsets and event changes. A positive sign increases the net amount received by holders relative to prompt reset. `pre_only` is the old units’ exposure under release on settlement. `day_only` is the removed last day on all units present. `later_invoice` and `daily_panel` are indicators for availability in this snapshot.
* [invoices.csv](results/invoices.csv) includes the 14 nonmissing inaugural invoices and every reopening. Table 1 uses the April 2025 vintage. [conventions.csv](results/conventions.csv) gives Table 2 and [paired.csv](results/paired.csv) identifies days with simultaneous distinct index values. `reported` names the through-settlement reconstruction. `official` is the published invoice.
* [totals.csv](results/totals.csv) gives Table 3, auxiliary splits and volumes at event-month weights. [cohorts.csv](results/cohorts.csv) fixes faces within each vintage at its last sale month, retaining the net for each cohort. These labels track issue units, not trades or investors. `older_face` uses the principal already issued, including any intervening small placement.
* [audit.csv](results/audit.csv) and [bounds.csv](results/bounds.csv) come from a separate integer/rational construction of prompt invoices. The audit enumerates all window lengths matching all invoices and observed daily amounts. Table 4 retains the six rows with `missing_active_endpoint=1`. The low and high numbers sum across vintages. The first check uses decimal daily accrual, the second uses integer billionths and exact fraction division.
* [weights.csv](results/weights.csv) changes face sources. Month and announced-plus-award rows describe event-level sensitivity. Only time-constant face vectors permit exact cohort netting. Rows named awards, announced_plus_award and offering use total accepted, prior amount announced plus current accepted, and offering amount respectively.
* [stress.csv](results/stress.csv) uses the post-floor daily equivalent of one annual basis point at every skipped fixing, including four with unchanged realized accrual. Sum by number of active windows to obtain Table 5. Dollar RMS columns are the square root of total face times the face-weighted squared loss, divided by 100. The LP column is a numerical check on the absolute optimum. [historical.csv](results/historical.csv) uses the observed shocks, with updated later invoices, for the four fixed rules. Neutral is exactly balanced. The stress-optimal absolute rule depends on caps, so it does not enter that replay.

To compile the manuscript with XeLaTeX, install Times New Roman, TeX Gyre Termes Math and the LaTeX packages listed in [paper.tex](paper.tex), then run `xelatex paper.tex` twice. PDF metadata can change between builds.
