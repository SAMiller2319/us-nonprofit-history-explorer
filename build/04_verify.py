"""Check the national tables against the raw files, and against the separately built Arkansas database.
Every check prints PASS or FAIL."""
import duckdb, sqlite3, sys, os, random, subprocess
sys.path.insert(0, os.path.dirname(__file__))
from config import *
c = duckdb.connect(); c.execute("PRAGMA memory_limit='2600MB'"); c.execute(f"PRAGMA temp_directory='{WORK}/tmp'")
T = lambda n: f"read_parquet('{PQ}/{n}.parquet')"
one = lambda q: c.execute(q).fetchone()[0]
ok = True
def check(label, got, want):
    global ok; good = got == want; ok &= good
    print(("PASS" if good else "FAIL"), label, "| database:", got, "| raw:", want, flush=True)
E9 = lambda col: f"lpad(regexp_replace(CAST({col} AS VARCHAR),'[^0-9]','','g'),9,'0')"

check("organizations.ein is unique", one(f"SELECT count(*) FROM {T('organizations')}"), one(f"SELECT count(DISTINCT ein) FROM {T('organizations')}"))
check("org_year (ein, fiscal_year) is unique", one(f"SELECT count(*) FROM {T('org_year')}"), one(f"SELECT count(*) FROM (SELECT DISTINCT ein, fiscal_year FROM {T('org_year')})"))
check("leadership_by_year (ein, fiscal_year) is unique", one(f"SELECT count(*) FROM {T('leadership_by_year')}"), one(f"SELECT count(*) FROM (SELECT DISTINCT ein, fiscal_year FROM {T('leadership_by_year')})"))
for t in ["org_year","filings_990","filings_990pf","efile_returns","leadership_by_year","postcards_990n","revocations"]:
    check(f"every ein in {t} is in organizations", one(f"SELECT count(*) FROM (SELECT DISTINCT ein FROM {T(t)}) a ANTI JOIN {T('organizations')} o USING (ein)"), 0)

wc = lambda path, test: int(subprocess.run(["awk", "-F|", test + " {n++} END {print n+0}", str(path)], capture_output=True, text=True).stdout)
check("BMF rows (csv line count minus header)", one(f"SELECT sum(in_bmf) FROM {T('organizations')}"), one(f"SELECT count(*) FROM read_csv('{RAW_BMF}', all_varchar=true, columns={{'ein':'VARCHAR'}}, header=true, ignore_errors=true, null_padding=true, strict_mode=false)") if False else one(f"SELECT count(*) FROM read_csv('{RAW_BMF}', all_varchar=true)"))
check("revocation rows (independent line count)", one(f"SELECT count(*) FROM {T('revocations')}"), wc(RAW_EFILE / "data-download-revocation.txt", "NF>1"))
check("990-N rows (independent line count)", one(f"SELECT count(*) FROM {T('postcards_990n')}"), wc(RAW_EFILE / "data-download-epostcard.txt", "NF>1"))
check("Core 990/990-EZ rows", one(f"SELECT count(*) FROM {T('filings_990')}"), one(f"SELECT count(*) FROM read_parquet('{RAW_CORE}/core_*_990combined.parquet', union_by_name=true)"))
check("Core 990-PF rows", one(f"SELECT count(*) FROM {T('filings_990pf')}"), one(f"SELECT count(*) FROM read_parquet('{RAW_CORE}/core_*_990pf.parquet', union_by_name=true)"))
check("Core 990 total revenue, all years summed", round(one(f"SELECT sum(total_revenue) FROM {T('filings_990')}")), round(one(f"SELECT sum(total_revenue) FROM read_parquet('{RAW_CORE}/core_*_990combined.parquet', union_by_name=true)")))
check("Core 990-PF total assets, all years summed", round(one(f"SELECT sum(total_assets_eoy) FROM {T('filings_990pf')}")), round(one(f"SELECT sum(total_assets_eoy) FROM read_parquet('{RAW_CORE}/core_*_990pf.parquet', union_by_name=true)")))
P1 = f"read_csv('{RAW_EFILE}/F9-P01-T00-SUMMARY-*.CSV', all_varchar=true, union_by_name=true, ignore_errors=true)"
check("e-filed returns (distinct returns in Part I)", one(f"SELECT count(*) FROM {T('efile_returns')}"), one(f"SELECT count(DISTINCT OBJECTID) FROM {P1}"))
check("Part I total revenue, all returns summed", round(one(f"SELECT sum(total_revenue) FROM {T('efile_returns')}")), round(one(f"SELECT sum(r) FROM (SELECT OBJECTID, any_value(TRY_CAST(NULLIF(NULLIF(F9_01_REV_TOT_CY,''),'NA') AS DOUBLE)) r FROM {P1} GROUP BY 1)")))
P7 = f"read_parquet('{RAW_EFILE}/F9-P07-T01-COMPENSATION-*.parquet', union_by_name=true)"
LD = f"read_parquet('{WORK}/ld_*.parquet', union_by_name=true)"
check("Part VII listings rolled up (all returns)", one(f"SELECT sum(people_listed) FROM {LD}"), one(f"SELECT count(*) FROM {P7}"))
check("Part VII pay from the organization (all returns)", round(one(f"SELECT sum(pay_from_org_total) FROM {LD}")), round(one(f"SELECT sum(TRY_CAST(F9_07_COMP_DTK_COMP_ORG AS DOUBLE)) FROM {P7}")))
check("Schedule I grants rows", one(f"SELECT count(*) FROM {T('grants_schedule_i')}"), one(f"SELECT count(*) FROM read_csv('{RAW_EFILE}/CSV/SI-P02-T01-GRANTS-US-ORGS-GOVTS-*.CSV', all_varchar=true, union_by_name=true, ignore_errors=true)"))
check("990-PF grants rows", one(f"SELECT count(*) FROM {T('grants_990pf')}"), one(f"SELECT count(*) FROM read_csv('{RAW_EFILE}/pf_grants.csv', all_varchar=true, ignore_errors=true)"))
check("summary_filings organizations = org_year rows in scope", one(f"SELECT sum(organizations) FROM read_csv('{DATA}/summary/summary_filings.csv.gz')"), one(f"SELECT count(*) FROM {T('org_year')} WHERE form <> '990N' AND fiscal_year BETWEEN 1987 AND 2026"))
check("summary_filings revenue = org_year revenue in scope", round(one(f"SELECT sum(total_revenue) FROM read_csv('{DATA}/summary/summary_filings.csv.gz')")), round(one(f"SELECT sum(total_revenue) FROM {T('org_year')} WHERE form <> '990N' AND fiscal_year BETWEEN 1987 AND 2026")))
check("summary_organizations total = organizations rows", one(f"SELECT sum(organizations) FROM read_csv('{DATA}/summary/summary_organizations.csv.gz')"), one(f"SELECT count(*) FROM {T('organizations')}"))

# cross-check against the Arkansas database, which was built separately from a different BMF extract
AR = WRITING / "Arkansas Pilot" / "nonprofit-history-explorer" / "data" / "arkansas_nonprofits.sqlite"
if AR.exists():
    shutil_copy = WORK / "ar_check.sqlite"
    import shutil; shutil.copyfile(AR, shutil_copy); ar = sqlite3.connect(shutil_copy)
    c.execute("CREATE TABLE ar(ein VARCHAR)"); c.executemany("INSERT INTO ar VALUES (?)", ar.execute("SELECT ein FROM organizations").fetchall())
    a1 = lambda q: ar.execute(q).fetchone()[0]
    for t in ["filings_990", "filings_990pf", "efile_returns"]:
        check(f"Arkansas cross-check: {t} rows", one(f"SELECT count(*) FROM {T(t)} SEMI JOIN ar USING (ein)"), a1(f"SELECT count(*) FROM {t}"))
    # 990-N years are left out of this comparison: the Arkansas build kept only postcards mailed from Arkansas
    check("Arkansas cross-check: org_year rows with a 990, 990-EZ or 990-PF", one(f"SELECT count(*) FROM {T('org_year')} SEMI JOIN ar USING (ein) WHERE form <> '990N'"), a1("SELECT count(*) FROM org_year WHERE form <> '990N'"))
    check("Arkansas cross-check: org_year revenue", round(one(f"SELECT sum(total_revenue) FROM {T('org_year')} SEMI JOIN ar USING (ein)")), round(a1("SELECT sum(total_revenue) FROM org_year")))
    check("Arkansas cross-check: people listed", one(f"SELECT sum(people_listed) FROM {LD} SEMI JOIN ar USING (ein)"), a1("SELECT count(*) FROM people"))
    # the national BMF file places 3 more organizations in AR than the Arkansas state file does, so test that the state file is contained in it
    c.execute("CREATE TABLE arb(ein VARCHAR)"); c.executemany("INSERT INTO arb VALUES (?)", ar.execute("SELECT ein FROM organizations WHERE in_bmf=1").fetchall())
    check("Arkansas cross-check: every BMF organization in the Arkansas build is in AR nationally", one(f"SELECT count(*) FROM arb SEMI JOIN (SELECT ein FROM {T('organizations')} WHERE in_bmf=1 AND state='AR') USING (ein)"), a1("SELECT count(*) FROM organizations WHERE in_bmf=1"))

from dictionary import D
for t in D:
    if t.startswith("summary_"): continue
    cols = [r[0] for r in c.execute(f"DESCRIBE SELECT * FROM {T(t)}").fetchall()]
    check(f"{t}: columns match the data dictionary", cols == [x[0] for x in D[t]["columns"]], True)
check("org_history (ein, fiscal_year) is unique", one(f"SELECT count(*) - count(DISTINCT (ein, fiscal_year)) FROM {T('org_history')}"), 0)
check("org_history holds every org_year row", one(f"SELECT count(*) FROM {T('org_history')} WHERE form IS NOT NULL"), one(f"SELECT count(*) FROM {T('org_year')}"))
check("org_history revenue = org_year revenue", round(one(f"SELECT sum(total_revenue) FROM {T('org_history')}")), round(one(f"SELECT sum(total_revenue) FROM {T('org_year')}")))
check("org_history leadership pay = leadership_by_year", round(one(f"SELECT sum(leadership_pay_total) FROM {T('org_history')}")), round(one(f"SELECT sum(pay_from_org_total) FROM {T('leadership_by_year')}")))

random.seed(11)
sample = c.execute(f"SELECT ein, fiscal_year, total_revenue, total_expenses, total_assets_eoy FROM {T('filings_990')} WHERE total_revenue IS NOT NULL USING SAMPLE 400 ROWS").fetchall()
for ein, fy, rev, exp, assets in random.sample(sample, 25):
    dash = ein[:2] + "-" + ein[2:]
    got = c.execute(f"SELECT total_revenue, total_expenses, total_assets_eoy FROM read_parquet('{RAW_CORE}/core_{fy}_990combined.parquet') WHERE ein='{dash}'").fetchall()
    check(f"spot check {dash} FY{fy}", (rev, exp, assets) in got, True)
print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED"); sys.exit(0 if ok else 1)
