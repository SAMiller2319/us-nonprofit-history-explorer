"""Assemble the public dataset folder for Hugging Face (or any file host).

Writes ../huggingface-dataset/ next to the repository:
  README.md                 plain-language dataset card (with the viewer configuration)
  org_history/ein-N.parquet the combined table, split by first EIN digit (EIN order kept)
  tables/*.parquet          the 13 organization-level source tables
  summaries/*.parquet       the 4 summary tables
  by_state/XX.zip           the combined table as CSV, one zip per state, split into
                            parts where a state has more rows than an Excel sheet holds
  example_questions.md      SQL for the Hugging Face SQL console, each one test-run here
  DATA_DICTIONARY.md        copy of the repository's dictionary
Run after 02 and 03:  python build/06_package.py
  add 'nostates' to skip the state files; add 'statesonly' to build only the state files,
  keeping any state zip already in by_state/ (lets an interrupted run pick up where it stopped);
  add redo=AK,TX to rebuild particular states anyway
"""
import duckdb, sys, os, json, shutil, zipfile, datetime
sys.path.insert(0, os.path.dirname(__file__))
from config import *
from dictionary import D, SOURCES

OUT = REPO.parent / "huggingface-dataset"
for sub in ("org_history", "tables", "summaries", "by_state"): (OUT / sub).mkdir(parents=True, exist_ok=True)
c = duckdb.connect(); c.execute("PRAGMA memory_limit='2600MB'"); c.execute("PRAGMA threads=4"); c.execute(f"PRAGMA temp_directory='{WORK}/tmp'")
def log(*a): print(datetime.datetime.now().strftime("%H:%M:%S"), *a, flush=True)
OH = f"read_parquet('{PQ}/org_history.parquet')"
SUMS = ["summary_filings", "summary_efile", "summary_organizations", "summary_revocations"]
SOURCE_TABLES = [t for t in D if t != "org_history" and t not in SUMS]
EXCEL_ROWS = 1_048_575   # an Excel sheet holds 1,048,576 rows including the header

STATES_ONLY = "statesonly" in sys.argv
c.execute("SET preserve_insertion_order=true")
n_oh = c.execute(f"SELECT count(*) FROM {OH}").fetchone()[0]
# ---- 1. combined table, split by first EIN digit
if not STATES_ONLY:
  for d in "0123456789":
      tmp = WORK / f"pk_ein-{d}.parquet"
      c.execute(f"COPY (SELECT * FROM {OH} WHERE left(ein,1)='{d}') TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 100000)")
      shutil.copyfile(tmp, OUT / "org_history" / f"ein-{d}.parquet"); tmp.unlink()
  n_oh = c.execute(f"SELECT count(*) FROM read_parquet('{OUT}/org_history/*.parquet')").fetchone()[0]
  assert n_oh == c.execute(f"SELECT count(*) FROM {OH}").fetchone()[0]
  log("org_history shards", n_oh)
  # ---- 2. source and summary tables
  for t in SOURCE_TABLES: shutil.copyfile(PQ / f"{t}.parquet", OUT / "tables" / f"{t}.parquet")
  for t in SUMS:
      tmp = WORK / f"pk_{t}.parquet"
      c.execute(f"COPY (SELECT * FROM read_csv('{DATA}/summary/{t}.csv.gz')) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
      shutil.copyfile(tmp, OUT / "summaries" / f"{t}.parquet"); tmp.unlink()
  shutil.copyfile(REPO / "DATA_DICTIONARY.md", OUT / "DATA_DICTIONARY.md")
  log("tables copied")

  # ---- 3. example questions, each run against the real data
  c.execute(f"CREATE VIEW org_history AS SELECT * FROM {OH}")   # the Hugging Face SQL Console names the view after the subset
  Q = [
   ("One organization's full history (Heifer Project International, EIN 35-1019477)",
    "SELECT fiscal_year, form, total_revenue, total_expenses, total_assets, employees,\n       leadership_listed, revocations, grants_received_cash\nFROM org_history\nWHERE ein = '351019477'\nORDER BY fiscal_year;"),
   ("Find organizations by name in one state",
    "SELECT ein, any_value(name) AS name, any_value(city) AS city,\n       min(fiscal_year) AS first_year, max(fiscal_year) AS last_year,\n       max(total_revenue) AS largest_revenue_on_record\nFROM org_history\nWHERE state = 'AR' AND name ILIKE '%food bank%'\nGROUP BY ein\nORDER BY largest_revenue_on_record DESC NULLS LAST;"),
   ("How many organizations filed a return each year, in one state and mission area",
    "SELECT fiscal_year, count(*) AS organizations_with_a_return, sum(total_revenue) AS total_revenue\nFROM org_history\nWHERE state = 'TN' AND mission_area = 'Human Services' AND has_return = 1\n  AND fiscal_year BETWEEN 1990 AND 2023\nGROUP BY fiscal_year\nORDER BY fiscal_year;"),
   ("Where are small organizations with the same mission most concentrated? (counties, fiscal year 2022)",
    "SELECT state, county, mission_area, count(*) AS small_organizations\nFROM org_history\nWHERE fiscal_year = 2022 AND has_return = 1\n  AND size_band IN ('Under $50,000', '$50,000 to $249,999')\n  AND mission_area <> 'Not classified' AND county IS NOT NULL\nGROUP BY state, county, mission_area\nORDER BY small_organizations DESC\nLIMIT 50;"),
   ("Dissolutions where most assets went to one successor, by year",
    "SELECT fiscal_year, count(*) AS dissolutions, sum(schedule_n_assets_distributed) AS assets_distributed\nFROM org_history\nWHERE merged_into_ein IS NOT NULL\nGROUP BY fiscal_year\nORDER BY fiscal_year;"),
   ("Organizations that absorbed the most dissolving organizations",
    "SELECT ein, any_value(name) AS name, any_value(state) AS state,\n       sum(organizations_absorbed) AS organizations_absorbed,\n       sum(assets_received_from_dissolved) AS assets_received\nFROM org_history\nWHERE organizations_absorbed > 0\nGROUP BY ein\nORDER BY organizations_absorbed DESC\nLIMIT 25;"),
   ("Lost exemption, then came back: reinstatements by state",
    "SELECT state, sum(revocations) AS revocations, sum(reinstatements) AS reinstatements,\n       round(100.0 * sum(reinstatements) / sum(revocations), 1) AS pct_reinstated\nFROM org_history\nGROUP BY state\nHAVING sum(revocations) >= 1000\nORDER BY pct_reinstated DESC;"),
   ("Leadership pay as a share of spending, by size (fiscal year 2022)",
    "SELECT size_band, count(*) AS organizations,\n       round(100.0 * sum(leadership_pay_total) / sum(total_expenses), 2) AS leadership_pay_pct_of_expenses\nFROM org_history\nWHERE fiscal_year = 2022 AND leadership_listed IS NOT NULL AND total_expenses > 0\nGROUP BY size_band\nORDER BY sum(total_expenses);"),
   ("Which organizations received grants from the most different nonprofit funders? (2020 to 2022)",
    "SELECT ein, any_value(name) AS name, any_value(state) AS state,\n       sum(grants_received_cash) AS cash_received, max(grants_received_funders) AS most_funders_in_a_year\nFROM org_history\nWHERE grants_received_count > 0\nGROUP BY ein\nORDER BY most_funders_in_a_year DESC\nLIMIT 25;"),
   ("When did organizations in one mission area last file a return? (Arkansas animal organizations)",
    "SELECT last_year, count(*) AS organizations\nFROM (SELECT ein, max(fiscal_year) FILTER (WHERE has_return = 1) AS last_year\n      FROM org_history WHERE state = 'AR' AND mission_area = 'Animal-Related' GROUP BY ein)\nWHERE last_year IS NOT NULL\nGROUP BY last_year\nORDER BY last_year;"),
  ]
  md = ["# Example questions", "",
        "Click **Open this question** to run it in the Hugging Face SQL Console, or open the console yourself (Data Studio, subset **org_history**) and paste the SQL. In the console the combined table is called `org_history`. Change the state, mission area or years to ask your own version. Each query was test-run against the full data before publishing.", "",
        "Note: the console displays a blank (not reported) number as 0. Add `IS NOT NULL` to a filter when the difference matters.", ""]
  import urllib.parse, json
  HFQ = lambda sql: (f"https://huggingface.co/datasets/{HF_DATASET}/viewer/org_history/train?" + urllib.parse.urlencode({"views[]": "org_history", "sql": sql})) if HF_DATASET else ""
  qjson = []
  for title, sql in Q:
      t0 = datetime.datetime.now(); rows = c.execute(sql).fetchall(); secs = (datetime.datetime.now() - t0).total_seconds()
      assert rows, f"no rows: {title}"
      log(f"query ok ({len(rows)} rows, {secs:.1f}s): {title}")
      md += [f"## {title}", ""] + ([f"[Open this question]({HFQ(sql)})", ""] if HF_DATASET else []) + ["```sql", sql, "```", ""]
      qjson.append({"title": title, "sql": sql, "url": HFQ(sql)})
  open(OUT / "example_questions.md", "w").write("\n".join(md))
  json.dump(qjson, open(SITE / "questions.json", "w"), ensure_ascii=False, indent=1)   # the web page lists these

  # ---- 4. dataset card
  counts = {t: c.execute(f"SELECT count(*) FROM read_parquet('{OUT}/{'org_history/*' if t == 'org_history' else ('summaries/' if t in SUMS else 'tables/') + t}.parquet')").fetchone()[0] for t in D}
  yaml = ["---", "pretty_name: U.S. Nonprofit History, Linked by EIN", "license: other", "language:", "- en",
          "tags:", "- nonprofit", "- irs", "- form-990", "- philanthropy", "- tax-exempt-organizations", "size_categories:", "- 10M<n<100M", "configs:",
          "- config_name: org_history", "  default: true", "  data_files:", "  - split: train", "    path: \"org_history/*.parquet\""]
  for t in SOURCE_TABLES + SUMS:
      yaml += [f"- config_name: {t}", "  data_files:", "  - split: train", f"    path: \"{'summaries' if t in SUMS else 'tables'}/{t}.parquet\""]
  yaml += ["---", ""]
  first_year, last_year = c.execute(f"SELECT min(fiscal_year), max(fiscal_year) FROM {OH} WHERE has_return = 1 AND fiscal_year >= 1987").fetchone()
  n_orgs = counts["organizations"]
  card = yaml + [
  "# U.S. Nonprofit History, Linked by EIN", "",
  f"Every tax-exempt organization in the main public IRS records, {n_orgs:,} in all, with each organization's history from 1987 to 2026 pulled together in one place by its Employer Identification Number (EIN).", "",
  "The IRS and the Urban Institute's National Center for Charitable Statistics publish these records as many separate files: the master list of exempt organizations, annual Form 990 returns, e-filed return details, revocations, postcards, dissolution filings and grant schedules. Here they are joined, checked and documented so anyone can read the history of one organization, a mission area, a county or the whole sector without stitching files together first.", "",
  "Free to use. No sign-in is needed to browse or query. **No individual people are named anywhere:** officer and director lists are kept as per-organization totals.", "",
  "## Start here: `org_history`", "",
  f"One row per organization per year ({counts['org_history']:,} rows, 61 columns). Each row has the organization's profile (name, state, county, mission area, tax-exempt type), that year's finances, staff, volunteers and board, program vs. overhead spending, leadership totals and pay, and that year's events: revocation or reinstatement, dissolution and where the assets went, mergers, and grants made and received.", "",
  "## Three ways to use it, no code required", "",
  "1. **Browse and filter** in the Dataset Viewer above. Pick the `org_history` subset, then sort or search any column.",
  "2. **Ask a question** with the SQL Console (button above the viewer). Start from [example_questions.md](example_questions.md): one organization's history, name search, a state's filers by year, crowding of small same-mission organizations by county, mergers, reinstatements, leadership pay, grant flows. Very broad questions over all 20 million rows can run out of browser memory; add a state, mission area or year range. **In the console, a blank (not reported) number is displayed as 0.** Use `IS NULL` to tell the two apart, for example `WHERE total_revenue IS NOT NULL`.",
  "3. **Download a spreadsheet** for one state from [`by_state/`](by_state). Each zip holds CSV files that open in Excel or Google Sheets. States with more rows than one Excel sheet holds are split by year range.", "",
  "Analysts can read every file directly with R, Python or DuckDB; all tables are Parquet and join on `ein`.", "",
  "## What is in this dataset", "",
  "| Subset | Rows | One row is |", "|---|---:|---|"] + [
  f"| `{t}` | {counts[t]:,} | {D[t]['grain']} |" for t in D] + ["",
  "Every column is defined in plain language in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).", "",
  "## Read this before you quote a number", "",
  "- Dollar amounts are as reported on each return and are not adjusted for inflation.",
  "- A year with no return does not mean an organization was inactive. The smallest organizations file a 990-N postcard with no financial data, the IRS publishes only each organization's latest postcard, and churches and some others do not file at all.",
  "- Fiscal years 1987, 1988 and 2024 are incomplete. The source files also have gaps in 1997 and 1999 (Forms 990 and 990-EZ) and in 1993 and 2016 to 2018 (Form 990-PF). Do not read those dips as real declines.",
  "- `fiscal_year` is the calendar year in which the fiscal year ended.",
  "- Name, state, county, mission area and tax-exempt type come from each organization's most recent record and are repeated on every year.",
  "- Staff, volunteers, board, spending by function, leadership and mission text come from electronically filed returns, tax years 2012 on. E-filing was optional for most organizations for much of that period, so early years under-represent small and paper filers. Part I data is incomplete for 2023 and mostly missing for 2024.",
  "- A few organizations report very large volunteer and board figures; use medians rather than sums for typical organizations.",
  "- Grants data covers Schedule I of e-filed Form 990s for tax years 2020 to 2022 only. Grants paid by large private foundations are in `grants_990pf`, but recipients there are named without an EIN, so they are not counted in `grants_received_*`.",
  "- `merger_pairs` and the merger columns are a research finding built from Schedule N asset transfers (a dissolving organization and the one that received the largest share of its assets). They are not an IRS designation.",
  "- Group-ruling subordinates have their own EIN and appear as separate organizations.", "",
  "## How it was checked", "",
  "Every table is re-counted against the raw source files, dollar totals are re-added, random organization-years are traced back to the original files, and the combined table is reconciled column by column to the tables it was built from. The build code, the checks and a full description of the method are in the project's GitHub repository.", "",
  "## Sources and credit", ""] + [
  f"- **{s['name']}**. {s['publisher']}. Coverage: {s['coverage']}." + (f" <{s['url']}>" if s['url'] else "") for s in SOURCES] + ["",
  "This dataset is not affiliated with the IRS or the Urban Institute. The records are public; please credit the original publishers above when you use them, and check their own terms before redistributing.", "",
  "## How to cite", "",
  f"Miller, Sarah. *U.S. Nonprofit History, Linked by EIN*. Built {datetime.date.today().isoformat()} from IRS and Urban Institute NCCS public data.", ""]
  open(OUT / "README.md", "w").write("\n".join(card))
  log("dataset card written")

# ---- 5. one spreadsheet download per state
if "nostates" not in sys.argv:
    states = c.execute(f"SELECT state, fiscal_year, count(*) FROM {OH} GROUP BY ALL ORDER BY 1 NULLS LAST, 2").fetchall()
    by = {}
    for st, y, n in states: by.setdefault(st, []).append((y, n))
    total = 0
    for st, yrs in by.items():
        code = st or "no_state"; parts, cur, cnt = [], [], 0
        for y, n in yrs:
            if cur and cnt + n > EXCEL_ROWS: parts.append(cur); cur, cnt = [], 0
            cur.append(y); cnt += n
        parts.append(cur)
        total += sum(n for _, n in yrs)
        REDO = [x.split("=", 1)[1] for x in sys.argv if x.startswith("redo=")]
        if STATES_ONLY and (OUT / "by_state" / f"{code}.zip").exists() and code not in ",".join(REDO).split(","): continue
        zpath = WORK / f"{code}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in parts:
                name = f"{code}.csv" if len(parts) == 1 else f"{code}_{p[0]}-{p[-1]}.csv"
                csvp = WORK / name; where = "state IS NULL" if st is None else f"state = '{st}'"
                c.execute(f"COPY (SELECT * FROM {OH} WHERE {where} AND fiscal_year BETWEEN {p[0]} AND {p[-1]} ORDER BY ein, fiscal_year) TO '{csvp}' (HEADER, DELIMITER ',')")
                z.write(csvp, name); csvp.unlink()
        shutil.copyfile(zpath, OUT / "by_state" / f"{code}.zip"); zpath.unlink()
        print(code, len(parts), "part(s)", round((OUT / "by_state" / f"{code}.zip").stat().st_size / 1e6, 1), "MB", flush=True)
    assert total == n_oh, (total, n_oh)
    log("state files", len(by), "rows", total)
