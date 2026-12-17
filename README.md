# U.S. Nonprofit History Explorer

A free, public database and website that link the main IRS records about
tax-exempt organizations by EIN, for every state and territory, so the history
of the sector can be read in one place.

The website shows **summaries** (by state, mission area, size and year). It has
no organization-by-organization search. The organization-level tables behind it
are public records and are provided as data files for people who want to do
their own analysis. **Names of individual officers, directors and employees are
not included anywhere**: leadership data is kept as per-organization totals.

| Table | Rows | One row is |
|---|---:|---|
| **`org_history`** | **20,489,415** | **an organization in one year, with every source combined (start here)** |
| `organizations` | 4,000,362 | an organization (EIN) ever on record |
| `org_year` | 18,585,799 | an organization in one fiscal year |
| `filings_990` | 14,274,453 | a Form 990 or 990-EZ return, fiscal years 1987-2024 |
| `filings_990pf` | 2,396,112 | a Form 990-PF return |
| `efile_returns` | 5,160,925 | an e-filed return (Part I + Part IX), tax years 2012-2024 |
| `leadership_by_year` | 5,538,350 | leadership totals for an organization in one year (no names) |
| `postcards_990n` | 1,543,378 | an organization's latest 990-N e-Postcard |
| `revocations` | 1,246,164 | an automatic revocation |
| `grants_schedule_i` | 2,879,444 | a grant reported on Schedule I, 2020-2022 |
| `grants_990pf` | 4,828,109 | a grant paid by a large private foundation |
| `schedule_n_filings`, `schedule_n_asset_transfers` | 30,929 / 53,884 | a dissolution filing; an asset transfer |
| `merger_pairs` | 15,616 | a dissolving organization and its successor (research product) |

`org_history` is the combined view: for each organization and year it carries the
profile, finances, e-filed staff, board and spending detail, leadership totals
(no names), status events, dissolutions and mergers, and grants made and
received, all joined by EIN. A year appears if any source has something for the
organization that year. It is reconciled column by column to the tables it was
built from before it is saved.

Four summary tables (`summary_filings`, `summary_efile`,
`summary_organizations`, `summary_revocations`) add these up by state, mission
area, tax-exempt type, size band and year. They are what the website reads.

Every figure is copied or added up from a public source file. Nothing is
estimated or imputed. `build/04_verify.py` re-counts every table against the
raw files, checks dollar totals, traces a random sample back to the source, and
cross-checks the national tables against the separately built Arkansas database.

## What is in this repository

```
index.html             the website (sector trends, compare states, SQL console, about)
site-data/             small JSON files the website reads (generated)
vendor/                sql.js, which runs SQLite in the browser (MIT license)
data/summary/          the four summary tables as CSV, and as a SQLite file split in parts
data/parquet/          the organization-level tables and the combined table (NOT in the repository, see below)
build/                 Python scripts that rebuild everything from the raw files
DATA_DICTIONARY.md     every table, column and source, in plain language
preview.command        double-click on a Mac to preview the site locally
```

## The full data: published on Hugging Face

`data/parquet/` holds the full tables as Parquet files, about 2.4 GB in total,
too large for GitHub (100 MB per-file limit), so the folder is git-ignored.

`build/06_package.py` assembles a public dataset folder next to this repository,
`../huggingface-dataset/` (about 3.2 GB): the combined table split into 10 files,
the 13 source tables, the 4 summary tables, one spreadsheet download per state,
a plain-language dataset card and tested example questions. On Hugging Face,
anyone can browse and filter it, query it with the SQL Console, or download a
state, free and without signing in.

To publish it:
1. Make a free account at huggingface.co and create an access token with write
   permission (Settings -> Access Tokens).
2. In Terminal: `bash ~/Desktop/Writing/"National Nonprofit History"/upload_to_huggingface.sh`
   It asks for your username, a dataset name and the token, then uploads. It is
   safe to run again if it stops partway.
3. Point the web page at it: `python build/set_dataset_link.py username/dataset-name`
   This turns on the "Explore the full data" tab and the download links on the
   About page.

Parquet opens directly in R (`arrow::read_parquet`), Python
(`pandas.read_parquet`) and DuckDB (`SELECT * FROM 'org_year.parquet'`).

## Read this before you quote a number

- Dollar amounts are as reported and are not adjusted for inflation.
- Counts of returns are not counts of active organizations. The smallest
  organizations file a 990-N postcard with no financial data, the IRS publishes
  only each organization's latest postcard, and churches and some others do not
  file at all. Postcards are excluded from the year-by-year summaries.
- Fiscal years 1987, 1988 and 2024 are incomplete. The source files also have
  gaps in 1997 and 1999 (990 / 990-EZ) and in 1993 and 2016-2018 (990-PF).
- `fiscal_year` is the calendar year in which the fiscal year **ended**. The
  e-file tables also carry the IRS `tax_year`, the year it **began**.
- State, mission area and tax-exempt type come from each organization's most
  recent IRS record and are applied to all of its years.
- About 300,000 organizations appear only in returns, the revocation list or
  the 990-N file, not in the IRS master file, and have no mission category.
- E-file detail starts in tax year 2012 and under-represents small and paper
  filers in early years. Part I data in this build is incomplete for 2023 and
  mostly missing for 2024, so the website's e-file charts stop at fiscal year 2022.
- In `org_history`, name, state, mission area and type are each organization's
  most recent values, repeated on every year. Revocations and reinstatements are
  placed in the calendar year of the event; grants received are placed in the
  funder's fiscal year.
- Sums of volunteers and of board members are swung by a few very large
  self-reported figures. Use them with care.
- Private foundation grants cover large foundations only and name recipients
  without an EIN.

## Put the website online

The website is plain HTML and small data files, so any static host works.

**Netlify:** connect this GitHub repository as a new site, leave the build
command empty and set the publish directory to the repository root. Every file
the page loads is under 10 MB. Deploy from the repository rather than by
dragging the folder, so the large `data/parquet/` folder is not uploaded.

**GitHub Pages:** Settings -> Pages -> Deploy from a branch -> `main` / root.

## Preview on your own computer

Browsers will not load the data if you open `index.html` directly. On a Mac,
double-click `preview.command`. On any computer, run this in the folder and
open <http://localhost:8000>:

```
python3 -m http.server 8000
```

## Rebuild from the raw files

```
pip install -r requirements.txt
bash build/build_all.sh
```

The steps, in order: `01_build_tables.py` (organization-level tables),
`02_build_org_history.py` (the combined table; refuses to save if any total
fails to reconcile), `03_build_summaries.py` (summaries and the page's data),
`04_verify.py` (re-checks everything against the raw files), `05_write_docs.py`
(DATA_DICTIONARY.md), `06_package.py` (the public dataset folder).

`build/config.py` says where the scripts look for the raw files: the NCCS
Unified BMF (geocoded) CSV, the NCCS Core Series parquet files, and the folder
with the NCCS e-file tables and the IRS revocation and 990-N bulk files. Links
to each publisher are in `DATA_DICTIONARY.md`. The build runs in a few minutes
on a laptop and needs about 4 GB of memory.

## Sources and credit

- Urban Institute, National Center for Charitable Statistics: Unified Business
  Master File, Core Series, and e-file tables. <https://urbaninstitute.github.io/nccs/>
- Internal Revenue Service, Tax Exempt Organization Search bulk data: automatic
  revocation list and Form 990-N filings.
  <https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads>
- Nonprofit Open Data Collective, whose code produces the e-file tables.

This project is not affiliated with the IRS or the Urban Institute.

## License

Code is MIT licensed. The data comes from public records; see `LICENSE`.
