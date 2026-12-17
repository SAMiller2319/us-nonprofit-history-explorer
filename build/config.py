"""Paths for the national build. Raw downloads are not stored in the repository."""
import os
from pathlib import Path
REPO = Path(__file__).resolve().parent.parent
WRITING = REPO.parent.parent
RAW_BMF = Path(os.environ.get("NP_RAW_BMF", REPO.parent / "raw" / "nccs" / "bmf_unified_geocoded.csv"))
RAW_CORE = Path(os.environ.get("NP_RAW_CORE", WRITING / "Arkansas Pilot" / "raw" / "nccs" / "core"))
RAW_EFILE = Path(os.environ.get("NP_RAW_EFILE", WRITING / "Nonprofit Sector Shake Up"))
DATA = REPO / "data"
PQ = DATA / "parquet"            # the full EIN-linked tables (large; hosted separately from the repository)
SITE = REPO / "site-data"        # small summary files the web page reads
WORK = Path(os.environ.get("NP_WORK", Path.home() / "np_work_us"))   # scratch space

# The Hugging Face dataset that holds the full tables, e.g. "username/us-nonprofit-history".
# Set it with:  python build/set_dataset_link.py username/us-nonprofit-history
HF_FILE = REPO / "hf_dataset.txt"
HF_DATASET = HF_FILE.read_text().strip() if HF_FILE.exists() else ""

# EINs that filers write when a recipient has no EIN. They are not real organizations,
# so recipient EINs equal to these are treated as "no EIN reported".
PLACEHOLDER_EINS = ("000000000", "111111111", "123456789", "999999999")
