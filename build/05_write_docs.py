"""Write DATA_DICTIONARY.md from dictionary.py and the build counts."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from config import *
from dictionary import D, SOURCES
rows = json.load(open(DATA / "build_info.json"))["rows"]
L = ["# Data dictionary: U.S. Nonprofit History Explorer", "",
     "Every organization-level table links to the others on `ein` (9 digits, no dash). Columns marked *Derived* are calculated from other columns; everything else is copied from the source file named for the table. Names of individual people are not included in any table.", "",
     "## Tables", "", "| Table | Rows | One row is | Source |", "|---|---:|---|---|"]
for t, m in D.items(): L.append(f"| [`{t}`](#{t}) | {rows[t]:,} | {m['grain']} | {m['source']} |")
L += ["", "## Sources", ""]
for s in SOURCES:
    L += [f"**{s['name']}** (`{s['id']}`)  ", f"Publisher: {s['publisher']}  ", (f"Link: <{s['url']}>  " if s['url'] else "Link: none (research product)  "),
          f"Files used: {s['file']}  ", f"Coverage: {s['coverage']}  ", f"Notes: {s['notes']}", ""]
for t, m in D.items():
    L += [f"## {t}", "", m["description"], "", "| Column | Meaning |", "|---|---|"] + [f"| `{a}` | {b} |" for a, b in m["columns"]] + [""]
open(REPO / "DATA_DICTIONARY.md", "w", encoding="utf-8").write("\n".join(L)); print("wrote DATA_DICTIONARY.md")
