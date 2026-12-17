# Data dictionary: U.S. Nonprofit History Explorer

Every organization-level table links to the others on `ein` (9 digits, no dash). Columns marked *Derived* are calculated from other columns; everything else is copied from the source file named for the table. Names of individual people are not included in any table.

## Tables

| Table | Rows | One row is | Source |
|---|---:|---|---|
| [`org_history`](#org_history) | 20,489,406 | One row per EIN per year | derived from all organization-level tables |
| [`organizations`](#organizations) | 4,000,362 | One row per EIN | nccs_bmf + derived |
| [`org_year`](#org_year) | 18,585,799 | One row per EIN per fiscal year | derived from filings_990, filings_990pf, efile_returns, postcards_990n |
| [`filings_990`](#filings_990) | 14,274,453 | One row per return (EIN, fiscal year) | nccs_core |
| [`filings_990pf`](#filings_990pf) | 2,396,112 | One row per return (EIN, fiscal year) | nccs_core |
| [`efile_returns`](#efile_returns) | 5,160,925 | One row per e-filed return | nccs_efile |
| [`leadership_by_year`](#leadership_by_year) | 5,538,350 | One row per EIN per fiscal year | nccs_efile |
| [`postcards_990n`](#postcards_990n) | 1,543,378 | One row per organization (latest e-Postcard) | irs_990n |
| [`revocations`](#revocations) | 1,246,164 | One row per revocation | irs_revocation |
| [`schedule_n_filings`](#schedule_n_filings) | 30,929 | One row per Schedule N with Part I questions answered | nccs_efile |
| [`schedule_n_asset_transfers`](#schedule_n_asset_transfers) | 53,884 | One row per asset distribution | nccs_efile |
| [`grants_schedule_i`](#grants_schedule_i) | 2,879,444 | One row per grant | nccs_efile |
| [`grants_990pf`](#grants_990pf) | 4,828,109 | One row per grant | pf_grants |
| [`merger_pairs`](#merger_pairs) | 15,494 | One row per dissolving organization | derived_mergers |
| [`summary_filings`](#summary_filings) | 505,407 | One row per fiscal year, state, mission area, type, form and size band | derived from org_year + organizations |
| [`summary_efile`](#summary_efile) | 177,111 | One row per fiscal year, state, mission area, type, form and size band | derived from efile_returns + leadership_by_year + organizations |
| [`summary_organizations`](#summary_organizations) | 159,104 | One row per state, mission area, type and IRS ruling year | derived from organizations |
| [`summary_revocations`](#summary_revocations) | 36,351 | One row per state, mission area, type and revocation year | derived from revocations + organizations |

## Sources

**NCCS Unified Business Master File (geocoded, national)** (`nccs_bmf`)  
Publisher: Urban Institute, National Center for Charitable Statistics (built from IRS Exempt Organizations Business Master File extracts)  
Link: <https://urbaninstitute.github.io/nccs/catalogs/catalog-bmf.html>  
Files used: bmf_unified_geocoded.csv  
Coverage: BMF snapshots June 1989 to July 2026  
Notes: One row per organization that has ever appeared on the IRS list of tax-exempt organizations. Rows marked 'legacy' come from older NCCS snapshots and have fewer fields filled in. Organizations are assigned to the state in their most recent BMF address.

**NCCS Core Series, merged files (Form 990, 990-EZ and 990-PF)** (`nccs_core`)  
Publisher: Urban Institute, National Center for Charitable Statistics (built from IRS Statistics of Income extracts and legacy NCCS files)  
Link: <https://urbaninstitute.github.io/nccs/catalogs/catalog-core.html>  
Files used: core_YYYY_990combined.parquet, core_YYYY_990pf.parquet  
Coverage: Fiscal years ending 1987 to 2024  
Notes: 1987, 1988 and 2024 are partial. Coverage dips in 1997 and 1999 (990/990-EZ) and in 1993 and 2016-2018 (990-PF) are gaps in the source files, not real drops. Legacy files (through 2011) do not say whether a return was a 990 or a 990-EZ.

**NCCS e-file tables (Form 990 Part I, Part VII, Part IX, Schedule I, Schedule N)** (`nccs_efile`)  
Publisher: Urban Institute NCCS and the Nonprofit Open Data Collective (built from IRS e-file XML returns)  
Link: <https://urbaninstitute.github.io/nccs/datasets/efile>  
Files used: F9-P01-T00-SUMMARY, F9-P07-T01-COMPENSATION, F9-P09-T00-EXPENSES, SI-P02-T01-GRANTS-US-ORGS-GOVTS, SN-P01-T00 and SN-P01-T01 LIQUIDATION-TERMINATION-DISSOLUTION  
Coverage: Tax years 2012 to 2024 (Schedule I: 2020 to 2022 only; Schedule N: 2009 to 2022)  
Notes: Electronically filed returns only, so small and paper filers are missing in early years; e-filing was optional for most organizations for much of this period and became mandatory in stages around 2020 to 2022. In the files used here Part I is incomplete for 2023 and largely missing for 2024.

**IRS Automatic Revocation of Exemption List** (`irs_revocation`)  
Publisher: Internal Revenue Service, Tax Exempt Organization Search bulk data  
Link: <https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads>  
Files used: data-download-revocation.txt  
Coverage: Revocations posted 2010 to the download date (September 2026)  
Notes: Organizations whose exemption was revoked for not filing for three consecutive years. The IRS notes that listed revocation dates between April 1 and July 14, 2020 should read July 15, 2020; dates here are as published.

**IRS Form 990-N (e-Postcard) filings** (`irs_990n`)  
Publisher: Internal Revenue Service, Tax Exempt Organization Search bulk data  
Link: <https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads>  
Files used: data-download-epostcard.txt  
Coverage: Most recent e-Postcard on record per organization, as of the download date (August 2026)  
Notes: The IRS file holds each small organization's most recent postcard, not its full postcard history, so earlier 990-N years are not shown.

**Grants paid by large private foundations (Form 990-PF Part XV)** (`pf_grants`)  
Publisher: Parsed for this project from IRS e-file XML returns of roughly the 3,000 largest private foundations  
Link: <https://www.irs.gov/charities-non-profits/form-990-series-downloads>  
Files used: pf_grants.csv  
Coverage: Tax years 2013 to 2025; large foundations only  
Notes: Recipients are identified by name, city and state only (the 990-PF does not report a recipient EIN), so these grants are NOT linked to organizations by EIN. Not a complete record of foundation giving.

**Merger pairs identified in the book research** (`derived_mergers`)  
Publisher: Derived by Sarah Miller from Schedule N asset transfers  
Link: none (research product)  
Files used: verified_merger_pairs.csv  
Coverage: Tax years 2012 to 2022  
Notes: A research product, not an IRS file. A pair is a dissolving organization and the organization that received the largest share of its assets.

## org_history

THE COMBINED TABLE. Everything known about each organization in each year, joined by EIN: its profile, finances, e-filed detail, leadership totals (no names), status events, mergers and grants. A year appears if any source has something for the organization that year. Start here.

| Column | Meaning |
|---|---|
| `ein` | Employer Identification Number, 9 digits, no dash. The key that links every table. |
| `fiscal_year` | Calendar year in which the organization's fiscal year ended. Revocations and reinstatements are placed in the calendar year of the event; grants received are placed in the funder's fiscal year. |
| `name` | Organization name from its most recent IRS record. The same name is shown for every year. |
| `city` | City from the most recent record. |
| `state` | State or territory from the most recent record. An organization that moved is shown in its latest state for all years. |
| `county` | County from NCCS geocoding of the most recent address. |
| `subsection_code` | IRS 501(c) subsection from the most recent record, e.g. 3 = 501(c)(3). |
| `exempt_group` | '501(c)(3)', 'Other 501(c) types' or 'Not recorded'. Derived. |
| `ntee_code` | NTEE mission code from the most recent record. |
| `mission_area` | NTEE major group; 'Not classified' where the code is missing or generic. Derived. |
| `ruling_year` | Year the IRS recognized the exemption. |
| `on_current_irs_list` | 1 if the organization is on the most recent IRS Business Master File snapshot (July 2026). |
| `has_return` | 1 if a Form 990, 990-EZ or 990-PF is on record for this year. 0 for years known only from a 990-N postcard or an event. Derived. |
| `form` | Return on record: 990, 990EZ, 990PF, '990 or 990EZ' (legacy years), 990N (postcard only), or blank (no return; the row exists because of an event). |
| `financial_source` | Which table the financial figures come from: nccs_core_990, nccs_core_990pf, efile, or irs_990n (no financials). |
| `size_band` | Band of this year's total revenue (only when has_return = 1). Derived. |
| `total_revenue` | Total revenue. |
| `total_expenses` | Total expenses. |
| `total_assets` | Total assets, end of year. |
| `total_liabilities` | Total liabilities, end of year. |
| `net_assets` | Net assets or fund balances, end of year. |
| `contributions_received` | Contributions, gifts and grants received, from the same return as the financial figures. |
| `program_service_revenue` | Program service revenue, from the same return (not on 990-PF). |
| `investment_income` | Investment income, from the same return (not on 990-PF). |
| `pf_grants_paid` | Private foundations only: contributions, gifts and grants paid (Form 990-PF). |
| `pf_fair_market_value_assets` | Private foundations only: fair market value of all assets at year end. |
| `efile_form` | Form of the e-filed return used for the e-file columns that follow (990 or 990EZ). Blank if no e-filed return for the year. |
| `employees` | Employees reported (W-2 count, includes part-time). E-filed returns, 2012 on. |
| `volunteers` | Volunteers reported (the organization's own estimate). A few very large figures exist; use medians. |
| `board_voting_members` | Voting members of the governing body. |
| `board_independent_members` | Independent voting members. |
| `exp_salaries_benefits` | Salaries, other compensation and employee benefits. |
| `exp_grants_paid` | Grants and similar amounts paid. |
| `exp_program` | Program service expenses (Form 990 Part IX; full Form 990 only). |
| `exp_management_general` | Management and general expenses (full Form 990 only). |
| `exp_fundraising` | Fundraising expenses (full Form 990 only). |
| `mission` | Mission or most significant activities as written on that year's e-filed return. |
| `leadership_listed` | Number of officers, directors, trustees, key and highest-paid employees listed (Part VII). Names are not included. |
| `leadership_directors_trustees` | Number listed as a director or trustee. |
| `leadership_officers` | Number listed as an officer. |
| `leadership_key_employees` | Number listed as a key employee. |
| `leadership_paid` | Number listed with pay from the organization above zero. |
| `leadership_pay_total` | Total reportable pay from the organization to everyone listed. |
| `leadership_top_pay` | Largest single reportable pay from the organization. |
| `leadership_top_paid_title` | Title, as written on the return, of the highest-paid person listed. |
| `filed_990n` | 1 if a 990-N e-Postcard is on record for a period ending this year (the IRS file keeps only each organization's latest postcard). |
| `reported_terminated_990n` | 1 if that postcard reported the organization has terminated. |
| `revocations` | Number of automatic revocations of exemption that took effect this calendar year. |
| `reinstatements` | Number of reinstatements of exemption this calendar year. |
| `filed_schedule_n` | 1 if a Schedule N (liquidation, termination, dissolution or major asset disposition) was filed for this year. |
| `schedule_n_assets_distributed` | Total fair market value of assets the organization reported distributing on Schedule N this year. |
| `merged_into_ein` | If the organization dissolved this year and passed most of its assets to one successor (research finding from Schedule N), that successor's EIN. |
| `merged_into_name` | Name of that successor. |
| `organizations_absorbed` | Number of dissolving organizations whose largest asset transfer came to this organization this year. |
| `assets_received_from_dissolved` | Value of those transfers. |
| `grants_made_count` | Number of grants to U.S. organizations and governments reported on this organization's Schedule I (tax years 2020 to 2022). |
| `grants_made_cash` | Cash value of those grants. |
| `grants_received_count` | Number of Schedule I grants other organizations reported paying to this EIN (funders' tax years 2020 to 2022). Private foundation grants are not included. |
| `grants_received_cash` | Cash value of those grants. |
| `grants_received_funders` | Number of different funders behind those grants. |
| `irs_return_url` | Link to the original IRS e-filed return (XML) for this year, when there is one. |

## organizations

Every organization that appears in any source: the Business Master File, the revocation list, the 990-N file or any return. One row each, with a summary of what the other tables hold for it. Start here.

| Column | Meaning |
|---|---|
| `ein` | Employer Identification Number, 9 digits, no dash. The key that links every table. |
| `name` | Organization name (BMF display name; otherwise the name on the 990-N, the revocation list or the latest e-filed return). |
| `dba_name` | 'Doing business as' name, if any (BMF). |
| `city` | City (BMF; otherwise 990-N or revocation list). |
| `state` | State or territory, two letters (BMF; otherwise 990-N or revocation list). Blank if no source has an address. |
| `zip5` | ZIP code (BMF). |
| `county` | County from NCCS geocoding of the BMF address. |
| `lat` | Latitude from NCCS geocoding. |
| `lon` | Longitude from NCCS geocoding. |
| `subsection_code` | IRS 501(c) subsection, e.g. 3 = 501(c)(3). |
| `exempt_type` | Subsection written out, e.g. 501(c)(3). |
| `ntee_code` | National Taxonomy of Exempt Entities code (mission category). Z99 or blank = unclassified. |
| `ntee_major_group` | NTEE major group label. |
| `ntee_definition` | Description of the NTEE code. |
| `foundation_type` | IRS foundation code description (public charity type or private foundation). |
| `affiliation` | IRS affiliation code description (independent, group ruling parent or subordinate). Blank for legacy rows. |
| `organization_form` | Corporation, trust, association, etc. Blank for legacy rows. |
| `deductibility` | Whether contributions are deductible. Blank for legacy rows. |
| `irs_status` | IRS exemption status description. Blank for legacy rows. |
| `filing_requirement` | Which return the IRS expects the organization to file. |
| `group_exemption_number` | Group exemption number; 0000 = not part of a group ruling. |
| `ruling_date` | Month the IRS recognized the exemption. |
| `ruling_year` | Year of ruling_date. Derived. |
| `in_bmf` | 1 if the organization appears in the NCCS Unified BMF. 0 means it is known only from returns, the revocation list or the 990-N file, so it has no mission category or ruling date. Derived. |
| `bmf_source` | 'current' = seen in IRS monthly BMF files; 'legacy' = seen only in older NCCS snapshots. |
| `bmf_first_seen` | First BMF snapshot (year-month) that lists the organization. |
| `bmf_last_seen` | Last BMF snapshot (year-month) that lists the organization. |
| `first_year_in_bmf` | Year of bmf_first_seen. |
| `last_year_in_bmf` | Year of bmf_last_seen. |
| `on_latest_bmf` | 1 if the organization is on the most recent BMF snapshot in the file, i.e. currently recognized as exempt. Derived. |
| `bmf_asset_amount` | Assets on the organization's latest BMF record. |
| `bmf_income_amount` | Income on the latest BMF record. |
| `bmf_revenue_amount` | Revenue on the latest BMF record. |
| `first_filing_year` | Earliest fiscal year with any return in this database. Derived from org_year. |
| `last_filing_year` | Latest fiscal year with any return in this database. Derived from org_year. |
| `n_filing_years` | Number of fiscal years with a return. Derived from org_year. |
| `latest_form` | Form type of the most recent return. Derived. |
| `latest_financial_year` | Most recent fiscal year with reported revenue. Derived. |
| `latest_revenue` | Total revenue in latest_financial_year. |
| `latest_expenses` | Total expenses in latest_financial_year. |
| `latest_assets` | Total assets at the end of latest_financial_year. |
| `ever_revoked` | 1 if the organization is on the IRS automatic revocation list. Derived. |
| `revocation_date` | Date exemption was revoked (IRS revocation list). |
| `reinstatement_date` | Date exemption was reinstated, if it was. |
| `reported_terminated_990n` | 1 if the organization's latest 990-N says it has terminated. |
| `filed_schedule_n` | 1 if the organization filed a Schedule N (liquidation, termination, dissolution or major asset transfer) in the e-file data. Derived. |

## org_year

The organization's history at a glance: one line for each fiscal year in which any return is on record. Figures come from the NCCS Core Series when it has the year, otherwise from the e-filed return. Derived table.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `fiscal_year` | Calendar year in which the fiscal year ended. |
| `form` | 990, 990EZ, 990PF, 990N, or '990 or 990EZ' (legacy Core files do not distinguish). |
| `source` | Which table the figures came from: nccs_core_990, nccs_core_990pf, efile, or irs_990n (no financials). |
| `total_revenue` | Total revenue. |
| `total_expenses` | Total expenses. |
| `total_assets_eoy` | Total assets, end of year. |
| `total_liabilities_eoy` | Total liabilities, end of year. |
| `net_assets_eoy` | Net assets or fund balances, end of year. |
| `filed_990n` | 1 if a 990-N e-Postcard is on record for a period ending in this year. |

## filings_990

Form 990 and 990-EZ financial data from the NCCS Core Series, fiscal years 1987-2024. The longest financial history in the database.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `fiscal_year` | Calendar year in which the fiscal year ended (NCCS tax_year). |
| `tax_period` | Fiscal year end as YYYYMM. |
| `form` | 990 or 990EZ for 2012 on; '990 or 990EZ' for legacy years. |
| `source_pipeline` | 'legacy' (NCCS files, through 2011) or 'soi_current' (IRS SOI extracts, 2012 on). |
| `total_revenue` | Total revenue. |
| `total_expenses` | Total expenses. |
| `total_contributions` | Contributions, gifts and grants received. |
| `program_service_revenue` | Program service revenue. |
| `investment_income` | Investment income. |
| `total_assets_eoy` | Total assets, end of year. |
| `total_liabilities_eoy` | Total liabilities, end of year. |
| `total_net_assets_eoy` | Net assets or fund balances, end of year. |
| `gross_receipts` | Gross receipts (legacy years). |
| `program_service_expense` | Program service expenses (legacy years). |
| `compensation_current_officers` | Compensation of current officers, directors and key employees (legacy years). |
| `other_salaries_wages` | Other salaries and wages (legacy years). |
| `payroll_taxes` | Payroll taxes (legacy years). |
| `professional_fundraising_fees` | Professional fundraising fees (legacy years). |
| `n_employees_w3` | Number of employees reported on Form W-3 (legacy years). |
| `is_amendment` | 1 if an amended return (2012 on). |
| `efile_indicator` | 1 if filed electronically (2012 on). |

## filings_990pf

Form 990-PF (private foundation) financial data from the NCCS Core Series, fiscal years 1987-2024.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `fiscal_year` | Calendar year in which the fiscal year ended. |
| `tax_period` | Fiscal year end as YYYYMM. |
| `source_pipeline` | 'legacy' or 'soi_current'. |
| `contributions_received` | Contributions, gifts and grants received. |
| `total_revenue_col_a` | Total revenue per books (Part I, column a). |
| `total_expenses_col_a` | Total expenses and disbursements per books (Part I, column a). |
| `contributions_paid` | Contributions, gifts and grants paid. |
| `compensation_officers` | Compensation of officers, directors and trustees. |
| `net_investment_income` | Net investment income. |
| `total_assets_eoy` | Total assets, end of year (book value). |
| `fair_mkt_value_total_assets_eoy` | Fair market value of all assets, end of year. |
| `total_liabilities_eoy` | Total liabilities, end of year. |
| `total_fund_net_worth_eoy` | Total net assets or fund balances, end of year. |
| `distributable_amount` | Distributable amount for the year (the payout requirement). |
| `qualifying_distributions_curr_yr` | Qualifying distributions made in the year. |
| `operating_foundation_cd` | Operating foundation indicator as coded in the source. |
| `liquidated_terminated_cd` | Liquidation or termination indicator as coded in the source. |

## efile_returns

Electronically filed Form 990 and 990-EZ returns, tax years 2012-2024: Part I summary joined to Part IX functional expenses. Richer than filings_990 (mission, staff, volunteers, board, program vs. overhead spending) but covers e-filers only.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `tax_year` | IRS tax year: the year in which the fiscal year BEGAN. |
| `object_id` | IRS identifier of the return. |
| `fiscal_year` | Calendar year in which the fiscal year ENDED (use this to line up with the other tables). |
| `form` | 990 or 990EZ. |
| `tax_period_begin` | First day of the fiscal year. |
| `tax_period_end` | Last day of the fiscal year. |
| `is_amended` | 1 if an amended return. |
| `filed_timestamp` | When the return was signed and submitted. |
| `name_on_return` | Organization name as written on the return. |
| `mission` | Mission or most significant activities (Part I, line 1). |
| `board_voting_members` | Voting members of the governing body. |
| `board_independent_members` | Independent voting members. |
| `employees` | Total employees (W-2 count, includes part-time). |
| `volunteers` | Total volunteers (the organization's own estimate). |
| `rev_contributions` | Contributions and grants. |
| `rev_program_services` | Program service revenue. |
| `rev_investment` | Investment income. |
| `rev_other` | Other revenue. |
| `total_revenue` | Total revenue. |
| `exp_grants_paid` | Grants and similar amounts paid. |
| `exp_salaries_benefits` | Salaries, other compensation and employee benefits. |
| `exp_professional_fundraising` | Professional fundraising fees. |
| `exp_other` | Other expenses. |
| `total_expenses` | Total expenses. |
| `revenue_less_expenses` | Revenue less expenses. |
| `total_assets_eoy` | Total assets, end of year. |
| `total_liabilities_eoy` | Total liabilities, end of year. |
| `net_assets_eoy` | Net assets or fund balances, end of year. |
| `functional_expenses_total` | Total functional expenses (Part IX, line 25, column A). Form 990 only. |
| `exp_program` | Program service expenses (Part IX column B). |
| `exp_management_general` | Management and general expenses (Part IX column C). |
| `exp_fundraising` | Fundraising expenses (Part IX column D). |
| `source_xml_url` | Link to the original IRS XML return this row was read from. |
| `is_latest_for_year` | 1 for the most recently filed return for this EIN and fiscal year (use it to avoid double-counting amended returns). Derived. |

## leadership_by_year

Totals from the list of officers, directors, trustees, key employees and highest-compensated employees on e-filed Form 990 Part VII (and 990-EZ Part IV), tax years 2012-2024. Individual names are deliberately left out. When an organization filed more than one return for a year, the latest is used.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `object_id` | IRS identifier of the return the totals come from. |
| `tax_year` | IRS tax year (year the fiscal year began). |
| `fiscal_year` | Calendar year in which the fiscal year ended. |
| `form` | 990 or 990EZ. |
| `people_listed` | Number of people (or businesses) listed. |
| `directors_trustees` | Number with the 'individual trustee or director' box checked. |
| `officers` | Number with the officer box checked. |
| `key_employees` | Number with the key employee box checked. |
| `highest_compensated` | Number with the highest compensated employee box checked. |
| `former` | Number with the former box checked. |
| `people_paid` | Number with reportable compensation from the organization above zero. |
| `people_paid_100k_plus` | Number with reportable compensation from the organization of $100,000 or more. |
| `pay_from_org_total` | Sum of reportable compensation from the organization. |
| `pay_from_related_total` | Sum of reportable compensation from related organizations. |
| `other_compensation_total` | Sum of estimated other compensation. |
| `top_pay_from_org` | Largest single reportable compensation from the organization. |
| `top_paid_title` | Title, as written on the return, of the person with the largest compensation from the organization. Blank if no one was paid. |

## postcards_990n

Form 990-N e-Postcards, the annual notice filed by the smallest organizations. Confirms an organization was alive in that year; carries no financial data.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `tax_year` | Tax year of the postcard. |
| `name` | Organization name on the postcard. |
| `gross_receipts_under_threshold` | 1 if the organization confirmed gross receipts are normally at or under the 990-N threshold. |
| `terminated` | 1 if the organization reported it has terminated or gone out of business. |
| `tax_period_begin` | First day of the tax period. |
| `tax_period_end` | Last day of the tax period. |
| `website` | Website, if reported. |
| `city` | City. |
| `state` | State. |
| `zip` | ZIP code. |

## revocations

IRS automatic revocations: organizations that lost exemption after three consecutive years without filing.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `name` | Legal name on the list. |
| `dba_name` | Doing-business-as name. |
| `city` | City. |
| `state` | State. |
| `zip` | ZIP code. |
| `subsection_code` | 501(c) subsection, two digits. |
| `revocation_date` | Effective date of revocation. |
| `posting_date` | Date the IRS posted the revocation. |
| `reinstatement_date` | Date exemption was reinstated; blank if never reinstated. |

## schedule_n_filings

Schedule N (Liquidation, Termination, Dissolution, or Significant Disposition of Assets) yes/no answers, tax years 2009-2022. Values are as reported on the return.

| Column | Meaning |
|---|---|
| `ein` | EIN. |
| `tax_year` | IRS tax year. |
| `object_id` | IRS identifier of the return. |
| `form` | Return type. |
| `officer_became_successor_director` | Did an officer, director or key employee become a director or trustee of a successor organization? |
| `officer_became_successor_employee` | ...become an employee or contractor of a successor? |
| `officer_became_successor_owner` | ...become an owner of a successor? |
| `officer_received_compensation` | ...receive compensation or similar payments because of the dissolution? |
| `assets_distributed_per_governing_docs` | Were assets distributed according to the governing documents? |
| `required_to_notify_attorney_general` | Was the organization required to notify a state attorney general? |
| `attorney_general_notified` | Did it notify one? |
| `liabilities_paid` | Were all liabilities paid or provided for? |
| `bonds_outstanding` | Did it have tax-exempt bonds outstanding? |
| `bond_liabilities_discharged` | Were bond liabilities discharged? |
| `source_xml_url` | Link to the original IRS XML return. |

## schedule_n_asset_transfers

Where the assets went when an organization dissolved or disposed of a large share of its assets (Schedule N Part I table), tax years 2013-2022. All filers nationally.

| Column | Meaning |
|---|---|
| `ein` | EIN of the organization distributing the assets. |
| `tax_year` | IRS tax year. |
| `object_id` | IRS identifier of the return. |
| `form` | Return type. |
| `name_on_return` | Name of the distributing organization. |
| `asset_description` | Description of the assets distributed or the transaction expense. |
| `distribution_date` | Date of distribution as written on the return. |
| `fair_market_value` | Fair market value of the assets. |
| `recipient_ein` | EIN of the recipient, when reported. Placeholder EINs that filers write when there is none (000000000, 111111111, 123456789, 999999999) are left blank. |
| `recipient_org_name` | Name of the recipient when it is an organization. |
| `recipient_is_individual` | 1 if the recipient is a person. Names of individuals are left out. |
| `recipient_city` | Recipient city. |
| `recipient_state` | Recipient state. |
| `recipient_irc_section` | Recipient's tax code section, when reported. |
| `source_xml_url` | Link to the original IRS XML return. |

## grants_schedule_i

Grants to U.S. organizations and governments reported on Schedule I of e-filed Form 990s, tax years 2020-2022. All filers nationally.

| Column | Meaning |
|---|---|
| `grantor_ein` | EIN of the organization making the grant. |
| `grantor_name` | Name of the grantor. |
| `tax_year` | IRS tax year. |
| `object_id` | IRS identifier of the grantor's return. |
| `recipient_ein` | EIN of the recipient, when reported. Placeholder EINs that filers write when there is none (000000000, 111111111, 123456789, 999999999) are left blank. |
| `recipient_name` | Recipient name. |
| `recipient_city` | Recipient city. |
| `recipient_state` | Recipient state. |
| `recipient_irc_section` | Recipient's tax code section. |
| `amount_cash` | Cash grant amount. |
| `amount_noncash` | Non-cash assistance amount. |
| `purpose` | Purpose of the grant. |

## grants_990pf

Grants paid by large private foundations (Form 990-PF Part XV) nationally. Recipients have no EIN in this source, so match by name with care.

| Column | Meaning |
|---|---|
| `foundation_ein` | EIN of the foundation. |
| `tax_year` | IRS tax year. |
| `recipient_name` | Recipient name as written. |
| `recipient_city` | Recipient city. |
| `recipient_state` | Recipient state. |
| `recipient_status` | Recipient's foundation status as written (e.g. PC = public charity). |
| `purpose` | Purpose of the grant. |
| `amount` | Amount paid. |

## merger_pairs

Research product: organizations that dissolved and passed most of their assets to one successor, identified from Schedule N. Pairs whose successor EIN is a placeholder (000000000, 111111111, 123456789 or 999999999) are left out because the successor is not identified.

| Column | Meaning |
|---|---|
| `transferring_ein` | EIN of the organization that transferred its assets. |
| `transferring_name` | Its name. |
| `tax_year` | IRS tax year of the Schedule N. |
| `successor_ein` | EIN of the organization that received the largest share. |
| `successor_name` | Its name. |
| `assets_to_successor` | Fair market value transferred to the successor. |
| `total_assets_distributed` | Total fair market value distributed to all recipients. |
| `share_to_successor` | assets_to_successor divided by total_assets_distributed. |
| `n_recipients` | Number of recipients with an EIN. |

## summary_filings

How many organizations had a return on record and what they reported, 1987 on. Form 990-N postcards are excluded because the IRS publishes only each organization's latest one.

| Column | Meaning |
|---|---|
| `fiscal_year` | Calendar year in which the fiscal year ended. |
| `state` | State or territory of the organization's most recent address; 'Unknown' if none on record. |
| `mission_area` | NTEE major group; 'Not classified' where the IRS/NCCS code is missing or generic. |
| `exempt_group` | '501(c)(3)', 'Other 501(c) types', or 'Not recorded'. |
| `form` | 990, 990EZ, 990PF, or '990 or 990EZ' (legacy years). |
| `size_band` | Band of that year's total revenue: 'No revenue reported', 'Under $50,000' (includes negative revenue), '$50,000 to $249,999', '$250,000 to $999,999', '$1 million to $9.9 million', '$10 million or more'. |
| `organizations` | Number of organizations with a return for the year. |
| `total_revenue` | Sum of total revenue. |
| `total_expenses` | Sum of total expenses. |
| `total_assets` | Sum of total assets at year end. |
| `total_liabilities` | Sum of total liabilities at year end. |
| `net_assets` | Sum of net assets at year end. |

## summary_efile

Staff, volunteers, boards, spending by function and leadership pay from e-filed returns, tax years 2012 on (latest return per organization per year). Covers e-filers only.

| Column | Meaning |
|---|---|
| `fiscal_year` | Calendar year in which the fiscal year ended. |
| `state` | State or territory of the organization's most recent address; 'Unknown' if none on record. |
| `mission_area` | NTEE major group; 'Not classified' where the IRS/NCCS code is missing or generic. |
| `exempt_group` | '501(c)(3)', 'Other 501(c) types', or 'Not recorded'. |
| `form` | 990 or 990EZ. |
| `size_band` | Band of that year's total revenue: 'No revenue reported', 'Under $50,000' (includes negative revenue), '$50,000 to $249,999', '$250,000 to $999,999', '$1 million to $9.9 million', '$10 million or more'. |
| `returns` | Number of e-filed returns (one per organization per year). |
| `employees` | Sum of employees reported. |
| `volunteers` | Sum of volunteers reported. A few very large self-reported figures swing this total; use with care. |
| `board_voting_members` | Sum of voting board members reported. Also affected by a few very large reported figures. |
| `rev_contributions` | Sum of contributions and grants. |
| `rev_program_services` | Sum of program service revenue. |
| `total_expenses` | Sum of total expenses. |
| `exp_salaries_benefits` | Sum of salaries, other compensation and benefits. |
| `functional_expenses_total` | Sum of total functional expenses (Form 990 only). |
| `exp_program` | Sum of program service expenses (Form 990 only). |
| `exp_management_general` | Sum of management and general expenses (Form 990 only). |
| `exp_fundraising` | Sum of fundraising expenses (Form 990 only). |
| `returns_with_leadership` | Number of these returns that have a leadership list. |
| `people_listed` | Sum of people listed in leadership. |
| `people_paid` | Sum of listed people paid by the organization. |
| `leadership_pay_total` | Sum of reportable compensation from the organization to listed people. |
| `expenses_of_returns_with_leadership` | Sum of total expenses for the returns counted in returns_with_leadership (the right denominator for leadership pay as a share of spending). |

## summary_organizations

How many organizations the IRS recognized in each year and how many of those are on the current IRS list.

| Column | Meaning |
|---|---|
| `state` | State or territory of the organization's most recent address; 'Unknown' if none on record. |
| `mission_area` | NTEE major group; 'Not classified' where the IRS/NCCS code is missing or generic. |
| `exempt_group` | '501(c)(3)', 'Other 501(c) types', or 'Not recorded'. |
| `ruling_year` | Year the IRS recognized the exemption; blank if not recorded. |
| `organizations` | Number of organizations ever on record. |
| `on_current_irs_list` | Number of those on the most recent BMF snapshot. |

## summary_revocations

Automatic revocations by year, and how many were later reinstated.

| Column | Meaning |
|---|---|
| `state` | State or territory of the organization's most recent address; 'Unknown' if none on record. |
| `mission_area` | NTEE major group; 'Not classified' where the IRS/NCCS code is missing or generic. |
| `exempt_group` | '501(c)(3)', 'Other 501(c) types', or 'Not recorded'. |
| `revocation_year` | Year the revocation took effect. |
| `revocations` | Number of revocations. |
| `later_reinstated` | Number with a reinstatement date. |
