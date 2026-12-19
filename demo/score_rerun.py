"""Scores the recording of 19 December 2026 (demo/runs) the way evaluate.py scored the second blind test.
python demo/score_rerun.py -> results/stage4_rerun_blind2.json

The recording runs the same code with the same model and settings on the same 100 letters. It is not a new test of the tool:
it shows how far a second run of the model gives the same pages. It was not planned before the run.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from second_reading import rules  # noqa: E402
from second_reading.quote import find, norm  # noqa: E402

STATUS = {"cited": "cited", "none": "no clause given", "not_in_policy": "cited, not in your policy", "wrong_clause": "cited, but it is about something else", "no_reason": "no clause given"}  # as in evaluate.py

def main():
    out = ROOT / "results" / "stage4_rerun_blind2.json"
    assert not out.exists(), "a finished result is never overwritten"
    letters = {L["id"]: L for L in json.loads((ROOT / "data" / "blind2_letters.json").read_text("utf-8"))}
    keys = json.loads((ROOT / "data" / "blind2_key.json").read_text("utf-8"))
    tested = {r["id"]: r for r in json.loads((ROOT / "results" / "blind2.json").read_text("utf-8"))["rows"]}
    meta = json.loads((ROOT / "demo" / "runs" / "index.json").read_text("utf-8"))["meta"]
    rows = []
    for k in keys:
        page = json.loads((ROOT / "demo" / "runs" / f"{k['id']}.json").read_text("utf-8"))["page"]
        safe = rules.safe_date(rules.date.fromisoformat(k["letter_date"])).isoformat() if k["letter_date"] else None
        row = {"id": k["id"], "kind": k["kind"], "page": page, "same_page_as_blind2": page == tested[k["id"]]["page"],
               "reason_ok": page["reason"] is None if k["reason"] is None else bool(page["reason"]) and norm(k["reason"]) in norm(page["reason"]) and len(page["reason"]) < len(k["reason"]) + 12,
               "status_ok": page["status"] == STATUS[k["kind"]], "clause_ok": page["clause"] == k["true_clause"], "date_ok": page["safe_date"] == safe,
               "shown_without_quote": sum(1 for v in (page["reason"], page["cited"], page["documents"]) if v and not find(v, letters[k["id"]]["text"]))}
        if row["same_page_as_blind2"]:  # the same page must get the same marks as in the blind test
            assert all(row[f] == tested[k["id"]][f] for f in ("reason_ok", "status_ok", "clause_ok", "date_ok", "shown_without_quote")), k["id"]
        rows.append(row)
    rate = lambda f, rs=rows: f"{sum(bool(r[f]) for r in rs)}/{len(rs)}"
    gap = [r for r in rows if r["kind"] != "cited"]; fine = [r for r in rows if r["kind"] == "cited"]
    summary = {"recorded": meta["recorded"], "model": meta["model"], "server": meta["server"], "letters": len(rows),
               "same_page_as_blind2": rate("same_page_as_blind2"), "differs": [r["id"] for r in rows if not r["same_page_as_blind2"]],
               **{f: rate(f) for f in ("reason_ok", "status_ok", "clause_ok", "date_ok")}, "shown_without_quote": sum(r["shown_without_quote"] for r in rows),
               "gaps_caught": f"{sum(r['page']['status'] not in ('cited', 'cited, reason not found') for r in gap)}/{len(gap)}",
               "false_alarms": f"{sum(r['page']['status'] not in ('cited', 'cited, reason not found') for r in fine)}/{len(fine)}",
               "reason_not_found": sum(r["page"]["status"] == "cited, reason not found" for r in rows)}
    print(json.dumps(summary, indent=1))
    out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
