"""Build the national EIN-linked nonprofit tables as Parquet files.

Every value is copied from a public IRS or NCCS source file (see DATA_DICTIONARY.md).
Nothing is estimated or imputed. People named on returns are NOT carried into the
database: Form 990 Part VII is rolled up to per-organization, per-year totals.

Run all steps:   python build/01_build_tables.py
Run one step:    python build/01_build_tables.py bmf   (bmf, lists, core, efile, leadership, misc, orgyear)
"""
import duckdb, sys, os, glob, datetime, shutil
sys.path.insert(0, os.path.dirname(__file__))
from config import *

WORK.mkdir(parents=True, exist_ok=True); PQ.mkdir(parents=True, exist_ok=True); (WORK / "tmp").mkdir(exist_ok=True)
c = duckdb.connect()
c.execute("PRAGMA memory_limit='2600MB'"); c.execute("PRAGMA threads=4")
c.execute(f"PRAGMA temp_directory='{WORK}/tmp'"); c.execute("SET preserve_insertion_order=false")
def log(*a): print(datetime.datetime.now().strftime("%H:%M:%S"), *a, flush=True)
def T(name): return f"read_parquet('{PQ}/{name}.parquet')"
def W(name): return f"read_parquet('{WORK}/{name}.parquet')"
def save(name, sql, where=PQ):
    tmp = WORK / f"_{name}.parquet"
    c.execute(f"COPY ({sql}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    shutil.copyfile(tmp, where / f"{name}.parquet"); tmp.unlink()
    log(name, c.execute(f"SELECT count(*) FROM read_parquet('{where}/{name}.parquet')").fetchone()[0], "rows,", round((where / f"{name}.parquet").stat().st_size / 1e6), "MB")
NUM = lambda col: f"TRY_CAST(NULLIF(NULLIF({col},''),'NA') AS DOUBLE)"
TXT = lambda col: f"NULLIF(NULLIF(trim({col}),''),'NA')"
E9  = lambda col: f"lpad(regexp_replace(CAST({col} AS VARCHAR),'[^0-9]','','g'),9,'0')"
X   = lambda col: f"(upper(COALESCE({col},'')) IN ('X','TRUE','1','YES'))"
FIX = lambda col: f"replace(replace({col},'â€”','—'),'â€“','–')"   # repair text double-encoded in the source file
CSV = "all_varchar=true, union_by_name=true, ignore_errors=true"

def step_bmf():
    save("_bmf", f"""SELECT {E9('ein')} AS ein, org_name_display AS name, dba_name,
      org_addr_city AS city, org_addr_state AS state, org_addr_zip5 AS zip5, geo_county AS county,
      TRY_CAST(geo_lat AS DOUBLE) AS lat, TRY_CAST(geo_lon AS DOUBLE) AS lon,
      subsection_code, exempt_organization_type AS exempt_type,
      ntee_code_clean AS ntee_code, ntee_code_major_group AS ntee_major_group, ntee_code_definition AS ntee_definition,
      {FIX('foundation_code_definition')} AS foundation_type, affiliation_code_definition AS affiliation,
      organization_code_definition AS organization_form, deductibility_code_definition AS deductibility,
      status_code_definition AS irs_status, filing_requirement_code_definition AS filing_requirement,
      group_exemption_number, TRY_CAST(ruling_date AS DATE) AS ruling_date, year(TRY_CAST(ruling_date AS DATE)) AS ruling_year,
      TRY_CAST(asset_amount AS DOUBLE) AS bmf_asset_amount, TRY_CAST(income_amount AS DOUBLE) AS bmf_income_amount,
      TRY_CAST(revenue_amount AS DOUBLE) AS bmf_revenue_amount,
      bmf_source, first_vintage_ym AS bmf_first_seen, last_vintage_ym AS bmf_last_seen,
      TRY_CAST(first_year_in_bmf AS INT) AS first_year_in_bmf, TRY_CAST(last_year_in_bmf AS INT) AS last_year_in_bmf
    FROM read_csv('{RAW_BMF}', all_varchar=true)""", WORK)

def step_lists():
    save("revocations", f"""SELECT {E9('column00')} AS ein, trim(column01) AS name, {TXT('column02')} AS dba_name,
      column04 AS city, column05 AS state, column06 AS zip, column08 AS subsection_code,
      TRY_CAST(strptime(column09,'%d-%b-%Y') AS DATE) AS revocation_date,
      TRY_CAST(strptime(column10,'%d-%b-%Y') AS DATE) AS posting_date,
      TRY_CAST(strptime(column11,'%d-%b-%Y') AS DATE) AS reinstatement_date
    FROM read_csv('{RAW_EFILE}/data-download-revocation.txt', delim='|', header=false, all_varchar=true, ignore_errors=true, quote='')
    WHERE column00 IS NOT NULL ORDER BY 1""")
    save("postcards_990n", f"""SELECT {E9('column00')} AS ein, TRY_CAST(column01 AS INT) AS tax_year, trim(column02) AS name,
      CASE column03 WHEN 'T' THEN 1 WHEN 'F' THEN 0 END AS gross_receipts_under_threshold,
      CASE column04 WHEN 'T' THEN 1 WHEN 'F' THEN 0 END AS terminated,
      TRY_CAST(strptime(column05,'%m-%d-%Y') AS DATE) AS tax_period_begin,
      TRY_CAST(strptime(column06,'%m-%d-%Y') AS DATE) AS tax_period_end,
      {TXT('column07')} AS website, column18 AS city, column20 AS state, column21 AS zip
    FROM read_csv('{RAW_EFILE}/data-download-epostcard.txt', delim='|', header=false, all_varchar=true, ignore_errors=true, quote='', null_padding=true)
    WHERE column00 IS NOT NULL ORDER BY 1""")

def core_cols(pattern, wanted):
    have = [r[0] for r in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{pattern}', union_by_name=true)").fetchall()]
    return [w for w in wanted if w in have]
def step_core():
    P = f"{RAW_CORE}/core_*_990combined.parquet"
    cols = core_cols(P, ["total_revenue","total_expenses","total_contributions","program_service_revenue","investment_income",
        "total_assets_eoy","total_liabilities_eoy","total_net_assets_eoy","gross_receipts","program_service_expense",
        "compensation_current_officers","other_salaries_wages","payroll_taxes","professional_fundraising_fees","n_employees_w3"])
    save("filings_990", f"""SELECT {E9('ein')} AS ein, tax_year AS fiscal_year, tax_period,
      COALESCE(upper(source_form), '990 or 990EZ') AS form, source_pipeline, {', '.join(cols)},
      is_amendment::INT AS is_amendment, efile_indicator::INT AS efile_indicator
    FROM read_parquet('{P}', union_by_name=true) ORDER BY 1, 2""")
    P = f"{RAW_CORE}/core_*_990pf.parquet"
    cols = core_cols(P, ["contributions_received","total_revenue_col_a","total_expenses_col_a","contributions_paid","compensation_officers",
        "net_investment_income","total_assets_eoy","fair_mkt_value_total_assets_eoy","total_liabilities_eoy","total_fund_net_worth_eoy",
        "distributable_amount","qualifying_distributions_curr_yr","operating_foundation_cd","liquidated_terminated_cd"])
    save("filings_990pf", f"""SELECT {E9('ein')} AS ein, tax_year AS fiscal_year, tax_period, source_pipeline, {', '.join(cols)}
    FROM read_parquet('{P}', union_by_name=true) ORDER BY 1, 2""")

HDR = f"{E9('ORG_EIN')} AS ein, TRY_CAST(TAX_YEAR AS INT) AS tax_year, OBJECTID AS object_id"
def step_efile():
    for f in sorted(glob.glob(f"{RAW_EFILE}/F9-P01-T00-SUMMARY-*.CSV")):
        yr = f[-8:-4]; f9 = f"{RAW_EFILE}/F9-P09-T00-EXPENSES-{yr}.CSV"
        c.execute(f"""COPY (
        WITH p1 AS (SELECT {HDR}, year(TRY_CAST(TAX_PERIOD_END_DATE AS DATE)) AS fiscal_year, RETURN_TYPE AS form,
          TRY_CAST(TAX_PERIOD_BEGIN_DATE AS DATE) AS tax_period_begin, TRY_CAST(TAX_PERIOD_END_DATE AS DATE) AS tax_period_end,
          CASE upper(RETURN_AMENDED_X) WHEN 'TRUE' THEN 1 WHEN 'FALSE' THEN 0 END AS is_amended,
          RETURN_TIME_STAMP AS filed_timestamp, trim(ORG_NAME_L1||' '||COALESCE(ORG_NAME_L2,'')) AS name_on_return,
          {TXT('F9_01_ACT_GVRN_ACT_MISSION')} AS mission,
          {NUM('F9_01_ACT_GVRN_NUM_VOTE_MEMB')} AS board_voting_members, {NUM('F9_01_ACT_GVRN_NUM_VOTE_MEMB_IND')} AS board_independent_members,
          {NUM('F9_01_ACT_GVRN_EMPL_TOT')} AS employees, {NUM('F9_01_ACT_GVRN_VOL_TOT')} AS volunteers,
          {NUM('F9_01_REV_CONTR_TOT_CY')} AS rev_contributions, {NUM('F9_01_REV_PROG_TOT_CY')} AS rev_program_services,
          {NUM('F9_01_REV_INVEST_TOT_CY')} AS rev_investment, {NUM('F9_01_REV_OTH_CY')} AS rev_other, {NUM('F9_01_REV_TOT_CY')} AS total_revenue,
          {NUM('F9_01_EXP_GRANT_SIMILAR_CY')} AS exp_grants_paid, {NUM('F9_01_EXP_SAL_ETC_CY')} AS exp_salaries_benefits,
          {NUM('F9_01_EXP_PROF_FUNDR_TOT_CY')} AS exp_professional_fundraising, {NUM('F9_01_EXP_OTH_CY')} AS exp_other,
          {NUM('F9_01_EXP_TOT_CY')} AS total_expenses, {NUM('F9_01_EXP_REV_LESS_EXP_CY')} AS revenue_less_expenses,
          {NUM('F9_01_NAFB_ASSET_TOT_EOY')} AS total_assets_eoy, {NUM('F9_01_NAFB_LIAB_TOT_EOY')} AS total_liabilities_eoy,
          {NUM('F9_01_NAFB_TOT_EOY')} AS net_assets_eoy, URL AS source_xml_url
          FROM read_csv('{f}', {CSV}) QUALIFY row_number() OVER (PARTITION BY OBJECTID ORDER BY 1)=1),
        p9 AS (SELECT OBJECTID AS object_id, {NUM('F9_09_EXP_TOT_TOT')} AS functional_expenses_total, {NUM('F9_09_EXP_TOT_PROG')} AS exp_program,
          {NUM('F9_09_EXP_TOT_MGMT')} AS exp_management_general, {NUM('F9_09_EXP_TOT_FUNDR')} AS exp_fundraising
          FROM read_csv('{f9}', {CSV}) QUALIFY row_number() OVER (PARTITION BY OBJECTID ORDER BY 1)=1)
        SELECT p1.* EXCLUDE (source_xml_url), p9.* EXCLUDE (object_id), p1.source_xml_url FROM p1 LEFT JOIN p9 USING (object_id)
        ) TO '{WORK}/ef_{yr}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
        log("e-file", yr, c.execute(f"SELECT count(*) FROM '{WORK}/ef_{yr}.parquet'").fetchone()[0])
    save("efile_returns", f"""SELECT *, (row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY filed_timestamp DESC NULLS LAST, object_id DESC)=1)::INT AS is_latest_for_year
      FROM (SELECT * FROM read_parquet('{WORK}/ef_*.parquet', union_by_name=true) QUALIFY row_number() OVER (PARTITION BY object_id ORDER BY 1)=1) ORDER BY ein, fiscal_year""")

def step_leadership():
    for f in sorted(glob.glob(f"{RAW_EFILE}/F9-P07-T01-COMPENSATION-*.parquet")):
        yr = f[-12:-8]
        c.execute(f"""COPY (
        WITH p AS (SELECT {HDR}, year(TRY_CAST(TAX_PERIOD_END_DATE AS DATE)) AS fiscal_year, RETURN_TYPE AS form,
          {TXT('F9_07_COMP_DTK_TITLE')} AS title, {X('F9_07_COMP_DTK_POS_INDIV_TRUST_X')} AS tr, {X('F9_07_COMP_DTK_POS_OFF_X')} AS off,
          {X('F9_07_COMP_DTK_POS_KEY_EMPL_X')} AS ke, {X('F9_07_COMP_DTK_POS_HIGH_COMP_X')} AS hc, {X('F9_07_COMP_DTK_POS_FORMER_X')} AS fo,
          COALESCE({NUM('F9_07_COMP_DTK_COMP_ORG')},0) AS co, COALESCE({NUM('F9_07_COMP_DTK_COMP_RLTD')},0) AS cr, COALESCE({NUM('F9_07_COMP_DTK_COMP_OTH')},0) AS ot
          FROM read_parquet('{f}'))
        SELECT ein, object_id, any_value(tax_year) AS tax_year, any_value(fiscal_year) AS fiscal_year, any_value(form) AS form,
          count(*) AS people_listed, count(*) FILTER (WHERE tr) AS directors_trustees, count(*) FILTER (WHERE off) AS officers,
          count(*) FILTER (WHERE ke) AS key_employees, count(*) FILTER (WHERE hc) AS highest_compensated, count(*) FILTER (WHERE fo) AS former,
          count(*) FILTER (WHERE co > 0) AS people_paid, count(*) FILTER (WHERE co >= 100000) AS people_paid_100k_plus,
          sum(co) AS pay_from_org_total, sum(cr) AS pay_from_related_total, sum(ot) AS other_compensation_total,
          max(co) AS top_pay_from_org, arg_max(title, co) FILTER (WHERE co > 0) AS top_paid_title
        FROM p GROUP BY ein, object_id
        ) TO '{WORK}/ld_{yr}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
        log("leadership", yr, c.execute(f"SELECT count(*), sum(people_listed) FROM '{WORK}/ld_{yr}.parquet'").fetchone())
    save("leadership_by_year", f"""SELECT * FROM read_parquet('{WORK}/ld_*.parquet', union_by_name=true)
      WHERE fiscal_year IS NOT NULL QUALIFY row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY object_id DESC)=1 ORDER BY ein, fiscal_year""")

PH = "(" + ", ".join(f"'{e}'" for e in PLACEHOLDER_EINS) + ")"
REAL_EIN = lambda col: f"CASE WHEN {TXT(col)} IS NOT NULL AND {E9(col)} NOT IN {PH} THEN {E9(col)} END"   # placeholder EINs become blank

def step_misc():
    FL = ["DTK_DIR_SUCCESSOR_X","DTK_EMPL_SUCCESSOR_X","DTK_OWN_SUCCESSOR_X","DTK_REC_COMP_X","ASSET_DIST_GVRN_X",
          "REQ_NOTIFY_ATTORNEY_X","ATTORNEY_NOTIFIED_X","LIAB_PAID_X","BOND_OUTSTANDING_X","BOND_LIAB_DISCHARGED_X"]
    NM = ["officer_became_successor_director","officer_became_successor_employee","officer_became_successor_owner","officer_received_compensation",
          "assets_distributed_per_governing_docs","required_to_notify_attorney_general","attorney_general_notified","liabilities_paid",
          "bonds_outstanding","bond_liabilities_discharged"]
    save("schedule_n_filings", f"""SELECT {E9('ORG_EIN')} AS ein, TRY_CAST(TAX_YEAR AS INT) AS tax_year, regexp_extract(URL,'([0-9]+)_public',1) AS object_id, RETURN_TYPE AS form,
      {', '.join(f"{TXT('SN_01_ORG_'+a)} AS {b}" for a,b in zip(FL,NM))}, URL AS source_xml_url
    FROM read_csv('{RAW_EFILE}/SN-P01-T00-LIQUIDATION-TERMINATION-DISSOLUTION-*.csv', {CSV}, nullstr='NA')
    WHERE {' OR '.join('SN_01_ORG_'+a+' IS NOT NULL' for a in FL)} ORDER BY 1, 2""")
    save("schedule_n_asset_transfers", f"""SELECT {HDR}, RETURN_TYPE AS form, trim(ORG_NAME_L1||' '||COALESCE(ORG_NAME_L2,'')) AS name_on_return,
      {TXT('SN_01_LTD_ASSET_DIST_DESC')} AS asset_description, {TXT('SN_01_LTD_ASSET_DIST_DATE')} AS distribution_date,
      {NUM('SN_01_LTD_ASSET_DIST_FMV')} AS fair_market_value,
      {REAL_EIN('SN_01_LTD_RECIP_EIN')} AS recipient_ein,
      {TXT('SN_01_LTD_RECIP_NAME_ORG_L1')} AS recipient_org_name, ({TXT('SN_01_LTD_RECIP_NAME_PERS')} IS NOT NULL)::INT AS recipient_is_individual,
      {TXT('SN_01_LTD_RECIP_ADDR_CITY')} AS recipient_city, {TXT('SN_01_LTD_RECIP_ADDR_STATE')} AS recipient_state,
      {TXT('SN_01_LTD_RECIP_IRC_SECTION')} AS recipient_irc_section, URL AS source_xml_url
    FROM read_csv('{RAW_EFILE}/CSV/SN-P01-T01-LIQUIDATION-TERMINATION-DISSOLUTION-*.CSV', {CSV}) ORDER BY 1, 2""")
    save("grants_schedule_i", f"""SELECT {E9('ORG_EIN')} AS grantor_ein, trim(ORG_NAME_L1||' '||COALESCE(ORG_NAME_L2,'')) AS grantor_name,
      TRY_CAST(TAX_YEAR AS INT) AS tax_year, OBJECTID AS object_id,
      {REAL_EIN('SI_02_GRANT_US_ORG_EIN')} AS recipient_ein,
      trim({TXT('SI_02_GRANT_US_ORG_NAME_L1')}||' '||COALESCE({TXT('SI_02_GRANT_US_ORG_NAME_L2')},'')) AS recipient_name,
      {TXT('SI_02_GRANT_US_ORG_ADDR_CITY')} AS recipient_city, {TXT('SI_02_GRANT_US_ORG_ADDR_STATE')} AS recipient_state,
      {TXT('SI_02_GRANT_US_ORG_IRC_SECTION')} AS recipient_irc_section,
      {NUM('SI_02_GRANT_US_ORG_AMT_CASH')} AS amount_cash, {NUM('SI_02_GRANT_US_ORG_AMT_NONCSH')} AS amount_noncash, {TXT('SI_02_GRANT_US_ORG_PURPOSE')} AS purpose
    FROM read_csv('{RAW_EFILE}/CSV/SI-P02-T01-GRANTS-US-ORGS-GOVTS-*.CSV', {CSV}) ORDER BY 1, 3""")
    save("grants_990pf", f"""SELECT {E9('foundation_ein')} AS foundation_ein, TRY_CAST(tax_year AS INT) AS tax_year,
      recip_name AS recipient_name, recip_city AS recipient_city, recip_state AS recipient_state, recip_status AS recipient_status,
      purpose, TRY_CAST(amount AS DOUBLE) AS amount
    FROM read_csv('{RAW_EFILE}/pf_grants.csv', all_varchar=true, ignore_errors=true) ORDER BY 1, 2""")
    save("merger_pairs", f"""SELECT {E9('ein')} AS transferring_ein, name AS transferring_name, TRY_CAST(year AS INT) AS tax_year,
      {E9('top_recip_ein')} AS successor_ein, top_recip_name AS successor_name, TRY_CAST(top_recip_fmv AS DOUBLE) AS assets_to_successor,
      TRY_CAST(total_fmv AS DOUBLE) AS total_assets_distributed, TRY_CAST(top_share AS DOUBLE) AS share_to_successor, TRY_CAST(n_recipients AS INT) AS n_recipients
    FROM read_csv('{RAW_EFILE}/verified_merger_pairs.csv', all_varchar=true)
    WHERE {E9('top_recip_ein')} NOT IN {PH} ORDER BY 1""")   # a placeholder EIN is not a real successor

def step_orgyear():
    # one row per organization per fiscal year: NCCS Core first, then the e-filed return, plus 990-N years with no financials.
    # Worked in ten slices (by last digit of the EIN) to stay inside a small computer's memory.
    latest = c.execute(f"SELECT max(bmf_last_seen) FROM {W('_bmf')}").fetchone()[0]; log("latest BMF snapshot", latest)
    for d in "0123456789":
        S = lambda t: f"(SELECT * FROM {t} WHERE right(ein,1)='{d}')"
        c.execute(f"""COPY (
        WITH fin AS (
          SELECT ein, fiscal_year, form, total_revenue, total_expenses, total_assets_eoy, total_liabilities_eoy, total_net_assets_eoy AS net_assets_eoy, 1 AS pri,
                 row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY tax_period DESC NULLS LAST, total_revenue DESC NULLS LAST) AS rn FROM {S(T('filings_990'))}
          UNION ALL
          SELECT ein, fiscal_year, '990PF', total_revenue_col_a, total_expenses_col_a, total_assets_eoy, total_liabilities_eoy, total_fund_net_worth_eoy, 2,
                 row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY tax_period DESC NULLS LAST) FROM {S(T('filings_990pf'))}
          UNION ALL
          SELECT ein, fiscal_year, form, total_revenue, total_expenses, total_assets_eoy, total_liabilities_eoy, net_assets_eoy, 3, 1 FROM {S(T('efile_returns'))} WHERE is_latest_for_year=1 AND fiscal_year IS NOT NULL),
        f AS (SELECT * FROM fin WHERE rn=1 AND fiscal_year IS NOT NULL QUALIFY row_number() OVER (PARTITION BY ein, fiscal_year ORDER BY pri)=1),
        pc AS (SELECT ein, year(tax_period_end) AS fiscal_year FROM {S(T('postcards_990n'))} WHERE tax_period_end IS NOT NULL GROUP BY 1,2)
        SELECT COALESCE(f.ein, pc.ein) AS ein, COALESCE(f.fiscal_year, pc.fiscal_year) AS fiscal_year, COALESCE(f.form, '990N') AS form,
          CASE f.pri WHEN 1 THEN 'nccs_core_990' WHEN 2 THEN 'nccs_core_990pf' WHEN 3 THEN 'efile' ELSE 'irs_990n' END AS source,
          f.total_revenue, f.total_expenses, f.total_assets_eoy, f.total_liabilities_eoy, f.net_assets_eoy, (pc.ein IS NOT NULL)::INT AS filed_990n
        FROM f FULL OUTER JOIN pc ON f.ein=pc.ein AND f.fiscal_year=pc.fiscal_year ORDER BY 1, 2
        ) TO '{WORK}/oy_{d}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
        OY = f"read_parquet('{WORK}/oy_{d}.parquet')"
        c.execute(f"""COPY (
        WITH u AS (SELECT ein FROM {S(W('_bmf'))} UNION SELECT ein FROM {S(T('revocations'))} UNION SELECT ein FROM {S(T('postcards_990n'))}
                   UNION SELECT ein FROM {OY} UNION SELECT ein FROM {S(T('efile_returns'))} UNION SELECT ein FROM {S(T('leadership_by_year'))}),
         oy AS (SELECT ein, min(fiscal_year) AS first_filing_year, max(fiscal_year) AS last_filing_year, count(*) AS n_filing_years,
                  arg_max(total_revenue, fiscal_year) FILTER (WHERE total_revenue IS NOT NULL) AS latest_revenue,
                  arg_max(total_expenses, fiscal_year) FILTER (WHERE total_revenue IS NOT NULL) AS latest_expenses,
                  arg_max(total_assets_eoy, fiscal_year) FILTER (WHERE total_revenue IS NOT NULL) AS latest_assets,
                  max(fiscal_year) FILTER (WHERE total_revenue IS NOT NULL) AS latest_financial_year,
                  arg_max(form, fiscal_year) AS latest_form FROM {OY} GROUP BY 1),
         rv AS (SELECT ein, max(revocation_date) AS revocation_date, max(reinstatement_date) AS reinstatement_date, any_value("name") AS rname, any_value(city) AS rcity, any_value(state) AS rstate, any_value(subsection_code) AS sub FROM {S(T('revocations'))} GROUP BY 1),
         pc AS (SELECT ein, arg_max("name", tax_year) AS pname, arg_max(city, tax_year) AS pcity, arg_max(state, tax_year) AS pstate, max(terminated) AS t FROM {S(T('postcards_990n'))} GROUP BY 1),
         ef AS (SELECT ein, arg_max(name_on_return, fiscal_year) AS ename FROM {S(T('efile_returns'))} GROUP BY 1),
         sn AS (SELECT ein FROM {T('schedule_n_asset_transfers')} UNION SELECT ein FROM {T('schedule_n_filings')})
        SELECT u.ein, COALESCE(b.name, pc.pname, rv.rname, ef.ename) AS name, b.dba_name,
          upper(COALESCE(b.city, pc.pcity, rv.rcity)) AS city, upper(COALESCE(b.state, pc.pstate, rv.rstate)) AS state, b.zip5, b.county, b.lat, b.lon,
          COALESCE(b.subsection_code, CAST(TRY_CAST(rv.sub AS INT) AS VARCHAR)) AS subsection_code, b.exempt_type,
          b.ntee_code, b.ntee_major_group, b.ntee_definition, b.foundation_type, b.affiliation, b.organization_form, b.deductibility,
          b.irs_status, b.filing_requirement, b.group_exemption_number, b.ruling_date, b.ruling_year,
          (b.ein IS NOT NULL)::INT AS in_bmf, b.bmf_source, b.bmf_first_seen, b.bmf_last_seen, b.first_year_in_bmf, b.last_year_in_bmf,
          COALESCE((b.bmf_last_seen='{latest}'),false)::INT AS on_latest_bmf, b.bmf_asset_amount, b.bmf_income_amount, b.bmf_revenue_amount,
          oy.first_filing_year, oy.last_filing_year, oy.n_filing_years, oy.latest_form, oy.latest_financial_year, oy.latest_revenue, oy.latest_expenses, oy.latest_assets,
          (rv.ein IS NOT NULL)::INT AS ever_revoked, rv.revocation_date, rv.reinstatement_date,
          COALESCE(pc.t,0) AS reported_terminated_990n, (sn.ein IS NOT NULL)::INT AS filed_schedule_n
        FROM u LEFT JOIN {S(W('_bmf'))} b USING(ein) LEFT JOIN oy USING(ein) LEFT JOIN rv USING(ein) LEFT JOIN pc USING(ein) LEFT JOIN ef USING(ein) LEFT JOIN sn USING(ein)
        ORDER BY 1
        ) TO '{WORK}/org_{d}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
        log("slice", d, c.execute(f"SELECT (SELECT count(*) FROM {OY}), (SELECT count(*) FROM '{WORK}/org_{d}.parquet')").fetchone())
    save("org_year", f"SELECT * FROM read_parquet('{WORK}/oy_*.parquet')")
    save("organizations", f"SELECT * FROM read_parquet('{WORK}/org_*.parquet')")

STEPS = dict(bmf=step_bmf, lists=step_lists, core=step_core, efile=step_efile, leadership=step_leadership, misc=step_misc, orgyear=step_orgyear)
for s in (sys.argv[1:] or list(STEPS)):
    log("== step", s); STEPS[s](); log("== done", s)
