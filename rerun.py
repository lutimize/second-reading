"""python rerun.py <split> results/<run>.json -> results/<run>_second_run.json

Runs the tool a second time on the same letters, with the same code, model and settings, and lists the letters whose page
differs from the first run. Every question goes to the model again. It measures how far a second run gives the same pages;
it is not a new test of the tool.
"""
import json
import sys
from pathlib import Path

root = Path(__file__).parent
sys.path.insert(0, str(root / "data"))
from policies import POLICIES  # noqa: E402
from second_reading.read import second_reading  # noqa: E402

split, first = sys.argv[1], Path(sys.argv[2])
out = root / "results" / f"{first.stem}_second_run.json"
assert not out.exists(), "a finished result is never overwritten"
TOPICS = json.loads((root / "data" / "topics.json").read_text("utf-8"))["reviewed"]  # as in evaluate.py
if split.startswith("blind"): POLICIES = json.loads((root / "data" / f"{split}_source.json").read_text("utf-8"))["policies"]
for name, p in POLICIES.items(): p["topics"] = TOPICS.get(name, {})
letters, key = (json.loads((root / "data" / f"{split}_{w}.json").read_text("utf-8")) for w in ("letters", "key"))
was = {r["id"]: r["page"] for r in json.loads(first.read_text("utf-8"))["rows"]}
rows = []
for L, k in zip(letters, key):
    page = second_reading(L["text"], POLICIES[L["policy"]], (k["private"][0],))
    page.pop("masked")
    rows.append({"id": L["id"], "page": page, "same": page == was[L["id"]]})
    print(L["id"], "same" if rows[-1]["same"] else "DIFFERENT", flush=True)
summary = {"split": split, "first_run": first.name, "letters": len(rows), "same_page": f"{sum(r['same'] for r in rows)}/{len(rows)}", "differs": [r["id"] for r in rows if not r["same"]]}
print(json.dumps(summary, indent=1))
out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
