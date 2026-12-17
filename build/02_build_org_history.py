"""Build org_history: one row per organization (EIN) per year, with every source joined in.

This is the combined view of the database. Each row carries the organization's profile
(from its most recent IRS record), that year's finances, e-filed detail, leadership totals
(no names), and that year's status events, asset transfers, mergers and grants.

A year appears if ANY source has something for the organization in that year: a return,
a 990-N postcard, a revocation or reinstatement, a dissolution filing, a merger, or a grant
made or received. Nothing is estimated. Every value is copied or added up from the
organization-level tables built by 01_build_tables.py, and the script checks its own
totals against those tables before saving.

Run:  python build/02_build_org_history.py
"""
import duckdb, sys, os, datetime, shutil
sys.path.insert(0, os.path.dirname(__file__))
from config import *

c = duckdb.connect(); c.execute("PRAGMA memory_limit='2600MB'"); c.execute("PRAGMA threads=4")
c.execute(f"PRAGMA temp_directory='{WORK}/tmp'"); c.execute("SET preserve_insertion_order=false")
def log(*a): print(datetime.datetime.now().strftime("%H:%M:%S"), *a, flush=True)
T = lambda n: f"read_parquet('{PQ}/{n}.parquet')"
SIZES = ["No revenue reported", "Under $50,000", "$50,000 to $249,999", "$250,000 to $999,999", "$1 million to $9.9 million", "$10 million or more"]

# ---- 1. events by organization and year (small tables, built once)
c.execute(f"CREATE TEMP TABLE efmap AS SELECT object_id, fiscal_year FROM {T('efile_returns')} WHERE fiscal_year IS NOT NULL")
c.execute(f"CREATE TEMP TABLE ef_ty AS SELECT ein, tax_year, max(fiscal_year) AS fiscal_year FROM {T('efile_returns')} WHERE is_latest_for_year=1 AND fiscal_year IS NOT NULL GROUP BY 1,2")
EV = WORK / "oh_events.parquet"
c.execute(f"""COPY (
WITH rv AS (SELECT ein, y, sum(a) AS revocations, sum(b) AS reinstatements FROM (
              SELECT ein, year(revocation_date) AS y, 1 AS a, 0 AS b FROM {T('revocations')} WHERE revocation_date IS NOT NULL
              UNION ALL SELECT ein, year(reinstatement_date), 0, 1 FROM {T('revocations')} WHERE reinstatement_date IS NOT NULL) GROUP BY 1,2),
 snf AS (SELECT s.ein, COALESCE(m.fiscal_year, l.fiscal_year, s.tax_year) AS y, count(*) AS n FROM {T('schedule_n_filings')} s
           LEFT JOIN efmap m ON m.object_id = 'OID-' || s.object_id LEFT JOIN ef_ty l ON l.ein = s.ein AND l.tax_year = s.tax_year GROUP BY 1,2),
 snt AS (SELECT s.ein, COALESCE(m.fiscal_year, s.tax_year) AS y, count(*) AS n, sum(s.fair_market_value) AS fmv FROM {T('schedule_n_asset_transfers')} s
           LEFT JOIN efmap m ON m.object_id = s.object_id GROUP BY 1,2),
 mp AS (SELECT p.*, COALESCE(l.fiscal_year, p.tax_year) AS y FROM {T('merger_pairs')} p LEFT JOIN ef_ty l ON l.ein = p.transferring_ein AND l.tax_year = p.tax_year),
 mt AS (SELECT transferring_ein AS ein,  -- pairs with no dollar amount recorded still count
                 y, arg_max(successor_ein, COALESCE(assets_to_successor, -1)) AS merged_into_ein, arg_max(successor_name, COALESCE(assets_to_successor, -1)) AS merged_into_name, count(*) AS n FROM mp GROUP BY 1,2),
 ms AS (SELECT successor_ein AS ein, y, count(*) AS absorbed, sum(assets_to_successor) AS assets_received FROM mp GROUP BY 1,2),
 gi AS (SELECT g.grantor_ein, g.recipient_ein, g.amount_cash, COALESCE(m.fiscal_year, g.tax_year) AS y FROM {T('grants_schedule_i')} g LEFT JOIN efmap m ON m.object_id = g.object_id),
 gm AS (SELECT grantor_ein AS ein, y, count(*) AS n, sum(amount_cash) AS cash FROM gi GROUP BY 1,2),
 gr AS (SELECT recipient_ein AS ein, y, count(*) AS n, sum(amount_cash) AS cash, count(DISTINCT grantor_ein) AS funders FROM gi WHERE recipient_ein IS NOT NULL GROUP BY 1,2),
 pct AS (SELECT ein, year(tax_period_end) AS y, max(terminated) AS terminated FROM {T('postcards_990n')} WHERE tax_period_end IS NOT NULL GROUP BY 1,2),
 k AS (SELECT ein, y FROM rv UNION SELECT ein, y FROM snf UNION SELECT ein, y FROM snt UNION SELECT ein, y FROM mt UNION SELECT ein, y FROM ms
       UNION SELECT ein, y FROM gm UNION SELECT ein, y FROM gr UNION SELECT ein, y FROM pct)
SELECT k.ein, k.y AS fiscal_year, pct.terminated AS reported_terminated_990n,
  COALESCE(rv.revocations, 0) AS revocations, COALESCE(rv.reinstatements, 0) AS reinstatements,
  (COALESCE(snf.n, 0) + COALESCE(snt.n, 0) > 0)::INT AS filed_schedule_n, snt.fmv AS schedule_n_assets_distributed,
  mt.merged_into_ein, mt.merged_into_name, ms.absorbed AS organizations_absorbed, ms.assets_received AS assets_received_from_dissolved,
  gm.n AS grants_made_count, gm.cash AS grants_made_cash, gr.n AS grants_received_count, gr.cash AS grants_received_cash, gr.funders AS grants_received_funders,
  COALESCE(mt.n, 0) AS _merger_rows
FROM k SEMI JOIN {T('organizations')} o ON o.ein = k.ein
LEFT JOIN rv ON rv.ein = k.ein AND rv.y = k.y LEFT JOIN snf ON snf.ein = k.ein AND snf.y = k.y LEFT JOIN snt ON snt.ein = k.ein AND snt.y = k.y
LEFT JOIN mt ON mt.ein = k.ein AND mt.y = k.y LEFT JOIN ms ON ms.ein = k.ein AND ms.y = k.y LEFT JOIN gm ON gm.ein = k.ein AND gm.y = k.y
LEFT JOIN gr ON gr.ein = k.ein AND gr.y = k.y LEFT JOIN pct ON pct.ein = k.ein AND pct.y = k.y
WHERE k.y IS NOT NULL
) TO '{EV}' (FORMAT parquet, COMPRESSION zstd)""")
c.execute("DROP TABLE efmap; DROP TABLE ef_ty")
log("events", c.execute(f"SELECT count(*) FROM '{EV}'").fetchone()[0])

# ---- 2. join everything, in ten slices by FIRST EIN digit to stay within memory (slices come out in EIN order, so no final sort is needed)
BAND = lambda col: f"""CASE WHEN {col} IS NULL THEN '{SIZES[0]}' WHEN {col} < 5e4 THEN '{SIZES[1]}' WHEN {col} < 2.5e5 THEN '{SIZES[2]}'
                      WHEN {col} < 1e6 THEN '{SIZES[3]}' WHEN {col} < 1e7 THEN '{SIZES[4]}' ELSE '{SIZES[5]}' END"""
for d in "0123456789":
    S = lambda src, extra="": f"(SELECT * FROM {src} WHERE left(ein,1)='{d}' {extra})"
    c.execute(f"""COPY (
    WITH o AS {S(T('organizations'))},
     oy AS {S(T('org_year'))},
     core AS (SELECT * FROM {S(T('filings_990'))} QUALIFY row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY tax_period DESC NULLS LAST, total_revenue DESC NULLS LAST)=1),
     pf AS (SELECT * FROM {S(T('filings_990pf'))} QUALIFY row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY tax_period DESC NULLS LAST)=1),
     ef AS {S(T('efile_returns'), "AND is_latest_for_year=1 AND fiscal_year IS NOT NULL")},
     ld AS {S(T('leadership_by_year'))},
     ev AS {S(f"read_parquet('{EV}')")},
     k AS (SELECT ein, fiscal_year FROM oy UNION SELECT ein, fiscal_year FROM ef UNION SELECT ein, fiscal_year FROM ld UNION SELECT ein, fiscal_year FROM ev)
    SELECT k.ein, k.fiscal_year,
      o.name, o.city, o.state, o.county, o.subsection_code,
      CASE WHEN o.subsection_code = '3' THEN '501(c)(3)' WHEN o.subsection_code IS NULL THEN 'Not recorded' ELSE 'Other 501(c) types' END AS exempt_group,
      o.ntee_code, CASE WHEN o.ntee_major_group IS NULL OR o.ntee_major_group IN ('UNDEFINED','Unknown') THEN 'Not classified' ELSE o.ntee_major_group END AS mission_area,
      o.ruling_year, o.on_latest_bmf AS on_current_irs_list,
      (oy.form IS NOT NULL AND oy.form <> '990N')::INT AS has_return, oy.form, oy.source AS financial_source,
      CASE WHEN oy.form IS NOT NULL AND oy.form <> '990N' THEN {BAND('oy.total_revenue')} END AS size_band,
      oy.total_revenue, oy.total_expenses, oy.total_assets_eoy AS total_assets, oy.total_liabilities_eoy AS total_liabilities, oy.net_assets_eoy AS net_assets,
      CASE oy.source WHEN 'nccs_core_990' THEN core.total_contributions WHEN 'efile' THEN ef.rev_contributions WHEN 'nccs_core_990pf' THEN pf.contributions_received END AS contributions_received,
      CASE oy.source WHEN 'nccs_core_990' THEN core.program_service_revenue WHEN 'efile' THEN ef.rev_program_services END AS program_service_revenue,
      CASE oy.source WHEN 'nccs_core_990' THEN core.investment_income WHEN 'efile' THEN ef.rev_investment END AS investment_income,
      pf.contributions_paid AS pf_grants_paid, pf.fair_mkt_value_total_assets_eoy AS pf_fair_market_value_assets,
      ef.form AS efile_form, ef.employees, ef.volunteers, ef.board_voting_members, ef.board_independent_members,
      ef.exp_salaries_benefits, ef.exp_grants_paid, ef.exp_program, ef.exp_management_general, ef.exp_fundraising, ef.mission,
      ld.people_listed AS leadership_listed, ld.directors_trustees AS leadership_directors_trustees, ld.officers AS leadership_officers,
      ld.key_employees AS leadership_key_employees, ld.people_paid AS leadership_paid, ld.pay_from_org_total AS leadership_pay_total,
      ld.top_pay_from_org AS leadership_top_pay, ld.top_paid_title AS leadership_top_paid_title,
      COALESCE(oy.filed_990n, 0) AS filed_990n, ev.reported_terminated_990n,
      CAST(COALESCE(ev.revocations, 0) AS INTEGER) AS revocations, CAST(COALESCE(ev.reinstatements, 0) AS INTEGER) AS reinstatements,
      CAST(COALESCE(ev.filed_schedule_n, 0) AS INTEGER) AS filed_schedule_n, ev.schedule_n_assets_distributed,
      ev.merged_into_ein, ev.merged_into_name, ev.organizations_absorbed, ev.assets_received_from_dissolved,
      ev.grants_made_count, ev.grants_made_cash, ev.grants_received_count, ev.grants_received_cash, ev.grants_received_funders,
      ef.source_xml_url AS irs_return_url
    FROM k JOIN o USING (ein)
    LEFT JOIN oy ON oy.ein = k.ein AND oy.fiscal_year = k.fiscal_year
    LEFT JOIN core ON core.ein = k.ein AND core.fiscal_year = k.fiscal_year
    LEFT JOIN pf ON pf.ein = k.ein AND pf.fiscal_year = k.fiscal_year
    LEFT JOIN ef ON ef.ein = k.ein AND ef.fiscal_year = k.fiscal_year
    LEFT JOIN ld ON ld.ein = k.ein AND ld.fiscal_year = k.fiscal_year
    LEFT JOIN ev ON ev.ein = k.ein AND ev.fiscal_year = k.fiscal_year
    ORDER BY k.ein, k.fiscal_year
    ) TO '{WORK}/ohL_{d}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    log("slice", d, c.execute(f"SELECT count(*) FROM '{WORK}/ohL_{d}.parquet'").fetchone()[0])

OH = "read_parquet([" + ", ".join(f"'{WORK}/ohL_{d}.parquet'" for d in "0123456789") + "])"
# ---- 3. reconcile against the source tables before saving
one = lambda q: c.execute(q).fetchone()[0]
checks = [
 ("(ein, fiscal_year) is unique", f"SELECT count(*) - count(DISTINCT (ein, fiscal_year)) FROM {OH}", "SELECT 0"),
 ("every org_year row is present", f"SELECT count(*) FROM {OH} WHERE form IS NOT NULL", f"SELECT count(*) FROM {T('org_year')} SEMI JOIN {T('organizations')} USING (ein)"),
 ("total revenue = org_year", f"SELECT round(sum(total_revenue)) FROM {OH}", f"SELECT round(sum(total_revenue)) FROM {T('org_year')}"),
 ("total assets = org_year", f"SELECT round(sum(total_assets)) FROM {OH}", f"SELECT round(sum(total_assets_eoy)) FROM {T('org_year')}"),
 ("employees = latest e-filed returns", f"SELECT round(sum(employees)) FROM {OH}", f"SELECT round(sum(employees)) FROM {T('efile_returns')} WHERE is_latest_for_year=1 AND fiscal_year IS NOT NULL"),
 ("program expenses = latest e-filed returns", f"SELECT round(sum(exp_program)) FROM {OH}", f"SELECT round(sum(exp_program)) FROM {T('efile_returns')} WHERE is_latest_for_year=1 AND fiscal_year IS NOT NULL"),
 ("leadership listed = leadership_by_year", f"SELECT sum(leadership_listed) FROM {OH}", f"SELECT sum(people_listed) FROM {T('leadership_by_year')}"),
 ("leadership pay = leadership_by_year", f"SELECT round(sum(leadership_pay_total)) FROM {OH}", f"SELECT round(sum(pay_from_org_total)) FROM {T('leadership_by_year')}"),
 ("990-PF grants paid = filings_990pf (one return per year)", f"SELECT round(sum(pf_grants_paid)) FROM {OH}", f"SELECT round(sum(contributions_paid)) FROM (SELECT * FROM {T('filings_990pf')} QUALIFY row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY tax_period DESC NULLS LAST)=1)"),
 ("revocations = revocations table", f"SELECT sum(revocations) FROM {OH}", f"SELECT count(*) FROM {T('revocations')} WHERE revocation_date IS NOT NULL"),
 ("reinstatements = revocations table", f"SELECT sum(reinstatements) FROM {OH}", f"SELECT count(reinstatement_date) FROM {T('revocations')}"),
 ("Schedule N assets distributed = transfers table", f"SELECT round(sum(schedule_n_assets_distributed)) FROM {OH}", f"SELECT round(sum(fair_market_value)) FROM {T('schedule_n_asset_transfers')}"),
 ("merger pairs as dissolving organization", f"SELECT count(merged_into_ein) FROM {OH}", f"SELECT count(*) FROM (SELECT DISTINCT transferring_ein, tax_year FROM {T('merger_pairs')})"),
 ("organizations absorbed = merger pairs", f"SELECT sum(organizations_absorbed) FROM {OH}", f"SELECT count(*) FROM {T('merger_pairs')} SEMI JOIN {T('organizations')} o ON o.ein = successor_ein"),
 ("grants made (cash) = Schedule I", f"SELECT round(sum(grants_made_cash)) FROM {OH}", f"SELECT round(sum(amount_cash)) FROM {T('grants_schedule_i')}"),
 ("grants received (cash) = Schedule I to known EINs", f"SELECT round(sum(grants_received_cash)) FROM {OH}", f"SELECT round(sum(amount_cash)) FROM {T('grants_schedule_i')} g SEMI JOIN {T('organizations')} o ON o.ein = g.recipient_ein"),
]
bad = 0
for label, a, b in checks:
    x, y = one(a), one(b); ok = x == y; bad += not ok
    print(("PASS" if ok else "FAIL"), label, "| org_history:", x, "| source:", y, flush=True)
if bad: sys.exit(f"{bad} check(s) failed; org_history not saved")
tmp = WORK / "_org_history.parquet"
c.execute("SET preserve_insertion_order=true")   # files are read in order 0-9, each already sorted, so the result is in EIN order
c.execute(f"COPY (SELECT * FROM {OH}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 100000)")
shutil.copyfile(tmp, PQ / "org_history.parquet"); tmp.unlink()
log("org_history", one(f"SELECT count(*) FROM '{PQ}/org_history.parquet'"), "rows,", round((PQ / "org_history.parquet").stat().st_size / 1e6), "MB")
