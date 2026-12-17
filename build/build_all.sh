#!/bin/bash
# Rebuild everything from the raw files. Run from the repository folder:  bash build/build_all.sh
set -e
cd "$(dirname "$0")/.."
python3 build/01_build_tables.py        # organization-level tables (Parquet)
python3 build/02_build_org_history.py   # the combined organization-by-year table; checks itself before saving
python3 build/03_build_summaries.py     # summary tables and the small files the web page reads
python3 build/04_verify.py              # re-checks everything against the raw files
python3 build/05_write_docs.py          # DATA_DICTIONARY.md
python3 build/06_package.py             # the public dataset folder for Hugging Face, with per-state spreadsheets
