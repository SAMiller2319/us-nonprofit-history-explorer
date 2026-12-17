"""Record where the full dataset is published, so the web page links to it.

Usage:  python build/set_dataset_link.py username/us-nonprofit-history
Writes hf_dataset.txt and updates site-data/meta.json in place (no rebuild needed).
"""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__))
from config import *
if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", sys.argv[1]):
    sys.exit("Give the dataset as username/dataset-name, for example: sarahmiller/us-nonprofit-history")
HF_FILE.write_text(sys.argv[1] + "\n")
m = json.load(open(SITE / "meta.json")); m["hf_dataset"] = sys.argv[1]
json.dump(m, open(SITE / "meta.json", "w"), separators=(",", ":"), ensure_ascii=False)
print("The page now links to https://huggingface.co/datasets/" + sys.argv[1])
