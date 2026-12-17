"""Build the summary tables and the small files the web page reads.

data/summary/*.csv(.gz)        the four summary tables
data/summary/summary.sqlite.gz.partN the same tables in one SQLite file, gzipped and split in parts (the page's query tab loads this)
site-data/us.json              national figures
site-data/state/XX.json        one file per state or territory
site-data/states.json          state-by-state comparison
site-data/meta.json            table list, data dictionary, sources, build date
"""
import duckdb, sqlite3, json, os, sys, gzip, shutil, datetime
sys.path.insert(0, os.path.dirname(__file__))
from config import *
from dictionary import D, SOURCES

c = duckdb.connect(); c.execute("PRAGMA memory_limit='2600MB'"); c.execute(f"PRAGMA temp_directory='{WORK}/tmp'")
T = lambda n: f"read_parquet('{PQ}/{n}.parquet')"
(DATA / "summary").mkdir(exist_ok=True); (SITE / "state").mkdir(parents=True, exist_ok=True)
SIZES = ["No revenue reported", "Under $50,000", "$50,000 to $249,999", "$250,000 to $999,999", "$1 million to $9.9 million", "$10 million or more"]
BAND = lambda col: f"""CASE WHEN {col} IS NULL THEN '{SIZES[0]}' WHEN {col} < 5e4 THEN '{SIZES[1]}' WHEN {col} < 2.5e5 THEN '{SIZES[2]}'
                      WHEN {col} < 1e6 THEN '{SIZES[3]}' WHEN {col} < 1e7 THEN '{SIZES[4]}' ELSE '{SIZES[5]}' END"""
c.execute(f"""CREATE TABLE org AS SELECT ein, COALESCE(state, 'Unknown') AS state,
  CASE WHEN ntee_major_group IS NULL OR ntee_major_group IN ('UNDEFINED','Unknown') THEN 'Not classified' ELSE ntee_major_group END AS mission_area,
  CASE WHEN subsection_code = '3' THEN '501(c)(3)' WHEN subsection_code IS NULL THEN 'Not recorded' ELSE 'Other 501(c) types' END AS exempt_group,
  ruling_year, on_latest_bmf FROM {T('organizations')}""")
c.execute(f"""CREATE TABLE summary_filings AS SELECT y.fiscal_year, o.state, o.mission_area, o.exempt_group, y.form, {BAND('y.total_revenue')} AS size_band,
  count(*) AS organizations, sum(y.total_revenue) AS total_revenue, sum(y.total_expenses) AS total_expenses, sum(y.total_assets_eoy) AS total_assets,
  sum(y.total_liabilities_eoy) AS total_liabilities, sum(y.net_assets_eoy) AS net_assets
  FROM {T('org_year')} y JOIN org o USING (ein) WHERE y.form <> '990N' AND y.fiscal_year BETWEEN 1987 AND 2026 GROUP BY ALL ORDER BY ALL""")
c.execute(f"""CREATE TABLE summary_efile AS SELECT e.fiscal_year, o.state, o.mission_area, o.exempt_group, e.form, {BAND('e.total_revenue')} AS size_band,
  count(*) AS returns, sum(e.employees) AS employees, sum(e.volunteers) AS volunteers, sum(e.board_voting_members) AS board_voting_members,
  sum(e.rev_contributions) AS rev_contributions, sum(e.rev_program_services) AS rev_program_services, sum(e.total_expenses) AS total_expenses,
  sum(e.exp_salaries_benefits) AS exp_salaries_benefits, sum(e.functional_expenses_total) AS functional_expenses_total, sum(e.exp_program) AS exp_program,
  sum(e.exp_management_general) AS exp_management_general, sum(e.exp_fundraising) AS exp_fundraising,
  count(l.ein) AS returns_with_leadership, sum(l.people_listed) AS people_listed, sum(l.people_paid) AS people_paid, sum(l.pay_from_org_total) AS leadership_pay_total,
  sum(CASE WHEN l.ein IS NOT NULL THEN e.total_expenses END) AS expenses_of_returns_with_leadership
  FROM {T('efile_returns')} e JOIN org o USING (ein) LEFT JOIN {T('leadership_by_year')} l ON l.ein = e.ein AND l.fiscal_year = e.fiscal_year
  WHERE e.is_latest_for_year = 1 AND e.fiscal_year BETWEEN 2012 AND 2026 GROUP BY ALL ORDER BY ALL""")
c.execute("""CREATE TABLE summary_organizations AS SELECT state, mission_area, exempt_group, ruling_year, count(*) AS organizations, sum(on_latest_bmf) AS on_current_irs_list
  FROM org GROUP BY ALL ORDER BY ALL""")
c.execute(f"""CREATE TABLE summary_revocations AS SELECT o.state, o.mission_area, o.exempt_group, year(r.revocation_date) AS revocation_year,
  count(*) AS revocations, count(r.reinstatement_date) AS later_reinstated
  FROM {T('revocations')} r JOIN org o USING (ein) WHERE r.revocation_date IS NOT NULL GROUP BY ALL ORDER BY ALL""")
SUMS = ["summary_filings", "summary_efile", "summary_organizations", "summary_revocations"]
counts = {}
for t in SUMS:
    assert [r[0] for r in c.execute(f"DESCRIBE {t}").fetchall()] == [x[0] for x in D[t]["columns"]], t
    counts[t] = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
for t in D:
    if t not in counts: counts[t] = c.execute(f"SELECT count(*) FROM {T(t)}").fetchone()[0]

# ---- CSV + SQLite copies of the summary tables
TMP_DB = WORK / "summary.sqlite"
if TMP_DB.exists(): TMP_DB.unlink()
db = sqlite3.connect(TMP_DB)
for t in SUMS:
    df = c.execute(f"SELECT * FROM {t}").fetchdf()
    for col in df.columns:
        if str(df[col].dtype) == "float64": df[col] = df[col].round().astype("Int64")
    df.to_sql(t, db, index=False, chunksize=50000)
    df.to_csv(WORK / f"{t}.csv.gz", index=False); shutil.copyfile(WORK / f"{t}.csv.gz", DATA / "summary" / f"{t}.csv.gz")
cur = db.cursor()
cur.execute("CREATE INDEX i1 ON summary_filings(state, fiscal_year)"); cur.execute("CREATE INDEX i2 ON summary_efile(state, fiscal_year)")
cur.execute("CREATE TABLE data_dictionary (table_name TEXT, column_name TEXT, description TEXT)")
cur.execute("CREATE TABLE tables (table_name TEXT, rows INTEGER, one_row_is TEXT, source TEXT, description TEXT, in_this_file INTEGER)")
cur.execute("CREATE TABLE sources (source_id TEXT, name TEXT, publisher TEXT, url TEXT, files_used TEXT, coverage TEXT, notes TEXT)")
for t, m in D.items():
    cur.execute("INSERT INTO tables VALUES (?,?,?,?,?,?)", (t, counts[t], m["grain"], m["source"], m["description"], int(t in SUMS)))
    cur.executemany("INSERT INTO data_dictionary VALUES (?,?,?)", [(t, a, b) for a, b in m["columns"]])
cur.executemany("INSERT INTO sources VALUES (?,?,?,?,?,?,?)", [(s["id"], s["name"], s["publisher"], s["url"], s["file"], s["coverage"], s["notes"]) for s in SOURCES])
db.commit(); cur.execute("VACUUM"); db.close()
with open(TMP_DB, "rb") as f, gzip.open(WORK / "summary.sqlite.gz", "wb", compresslevel=9) as g: shutil.copyfileobj(f, g)
# stored in parts of at most 9 MB so every file the page loads stays small enough for static hosts
PART = 9_000_000; blob = open(WORK / "summary.sqlite.gz", "rb").read(); parts = []
for i in range(0, len(blob), PART):
    name = f"summary.sqlite.gz.part{i // PART}"; open(WORK / name, "wb").write(blob[i:i + PART])
    shutil.copyfile(WORK / name, DATA / "summary" / name); parts.append(f"data/summary/{name}")

# ---- JSON for the page (columnar; text columns are stored as indexes into the lists in meta.json)
def dump(obj, path):
    with open(path, "w", encoding="utf-8") as f: json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
missions = [r[0] for r in c.execute("SELECT DISTINCT mission_area FROM org ORDER BY 1").fetchall()]
groups = ["501(c)(3)", "Other 501(c) types", "Not recorded"]; forms = ["990", "990EZ", "990 or 990EZ", "990PF"]
states = [r[0] for r in c.execute("SELECT state FROM org GROUP BY 1 ORDER BY count(*) DESC").fetchall()]
for name, lst in (("m", missions), ("g", groups), ("f", forms), ("s", SIZES)):
    c.execute(f"CREATE TABLE lk_{name}(v VARCHAR, i INT)"); c.executemany(f"INSERT INTO lk_{name} VALUES (?,?)", [(v, i) for i, v in enumerate(lst)])
IDX = "JOIN lk_m ON lk_m.v = t.mission_area JOIN lk_g ON lk_g.v = t.exempt_group"
def cols(q):
    r = c.execute(q); names = [d[0] for d in r.description]; rows = r.fetchall()
    return {n: [None if v is None else int(v) for v in col] for n, col in zip(names, zip(*rows))} if rows else {n: [] for n in names}
def pack(where):
    return {
     "f": cols(f"""SELECT fiscal_year y, lk_m.i m, lk_g.i g, lk_f.i f, lk_s.i s, sum(organizations) n, sum(total_revenue) rev, sum(total_expenses) exp, sum(total_assets) ast
                   FROM summary_filings t {IDX} JOIN lk_f ON lk_f.v = t.form JOIN lk_s ON lk_s.v = t.size_band WHERE {where} GROUP BY ALL ORDER BY ALL"""),
     "e": cols(f"""SELECT fiscal_year y, lk_m.i m, lk_g.i g, lk_f.i f, lk_s.i s, sum(returns) n, sum(employees) emp, sum(volunteers) vol, sum(board_voting_members) brd,
                   sum(total_expenses) texp, sum(functional_expenses_total) fx, sum(exp_program) prog, sum(exp_management_general) mgmt, sum(exp_fundraising) fund,
                   sum(returns_with_leadership) ln, sum(people_listed) lp, sum(people_paid) lpaid, sum(leadership_pay_total) lpay, sum(expenses_of_returns_with_leadership) lexp
                   FROM summary_efile t {IDX} JOIN lk_f ON lk_f.v = t.form JOIN lk_s ON lk_s.v = t.size_band WHERE {where} GROUP BY ALL ORDER BY ALL"""),
     "o": cols(f"""SELECT lk_m.i m, lk_g.i g, ruling_year y, sum(organizations) n, sum(on_current_irs_list) cur FROM summary_organizations t {IDX} WHERE {where} GROUP BY ALL ORDER BY ALL"""),
     "r": cols(f"""SELECT lk_m.i m, lk_g.i g, revocation_year y, sum(revocations) n, sum(later_reinstated) re FROM summary_revocations t {IDX} WHERE {where} GROUP BY ALL ORDER BY ALL""")}
dump(pack("true"), SITE / "us.json")
sizes = []
for st in states:
    p = SITE / "state" / f"{st}.json"; dump(pack(f"state = '{st}'"), p); sizes.append(p.stat().st_size)
dump(cols(f"""SELECT lk_st.i st, lk_m.i m, lk_g.i g, sum(n) n, sum(cur) cur, sum(f22) f22, sum(rev22) rev22 FROM (
    SELECT state, mission_area, exempt_group, sum(organizations) n, sum(on_current_irs_list) cur, 0 f22, 0 rev22 FROM summary_organizations GROUP BY ALL
    UNION ALL SELECT state, mission_area, exempt_group, 0, 0, sum(organizations), sum(total_revenue) FROM summary_filings WHERE fiscal_year = 2022 GROUP BY ALL) t
    {IDX} JOIN (SELECT unnest(?) v, unnest(range(?)) i) lk_st ON lk_st.v = t.state GROUP BY ALL ORDER BY ALL""".replace("?", str(states), 1).replace("?", str(len(states)), 1)), SITE / "states.json")
gz = WORK / "summary.sqlite.gz"
dump({"built": datetime.date.today().isoformat(), "missions": missions, "groups": groups, "forms": forms, "sizes": SIZES, "states": states,
      "db_parts": parts, "db_mb": round(TMP_DB.stat().st_size / 1e6), "db_gz_mb": round(gz.stat().st_size / 1e6, 1),
      "downloads_base": "", "hf_dataset": HF_DATASET, "summary_tables": SUMS,
      "tables": [dict(table_name=t, rows=counts[t], one_row_is=m["grain"], source=m["source"], description=m["description"],
                      mb=(round((PQ / f"{t}.parquet").stat().st_size / 1e6, 1) if t not in SUMS else None)) for t, m in D.items()],
      "sources": SOURCES, "dictionary": {t: m["columns"] for t, m in D.items()}}, SITE / "meta.json")
json.dump({"built": datetime.date.today().isoformat(), "rows": counts}, open(DATA / "build_info.json", "w"), indent=1)
print({t: counts[t] for t in SUMS}); print("sqlite MB", round(TMP_DB.stat().st_size / 1e6, 1), "gz MB", round(gz.stat().st_size / 1e6, 1),
      "| us.json KB", (SITE / "us.json").stat().st_size // 1000, "| state files KB max/total", max(sizes) // 1000, sum(sizes) // 1000, "| states", len(states))
