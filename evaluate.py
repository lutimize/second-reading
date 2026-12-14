"""python evaluate.py dev|test. Compares the tool with a keyword search and with the same model without the checks."""
import json
import re
import sys
import time
from collections import Counter
from math import log, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "data"))
from policies import POLICIES
from second_reading import rules
from second_reading.llm import ask
from second_reading.quote import find, norm
from second_reading.read import S, obj, second_reading

TOPICS = json.loads((Path(__file__).parent / "data" / "topics.json").read_text("utf-8"))["reviewed"]  # a person checks the topics before use
if sys.argv[1] == "blind2": POLICIES = json.loads((Path(__file__).parent / "data" / "blind2_source.json").read_text("utf-8"))["policies"]  # two policies the tool has never seen
for name, p in POLICIES.items(): p["topics"] = TOPICS.get(name, {})
STATUS = {"cited": "cited", "none": "no clause given", "not_in_policy": "cited, not in your policy", "wrong_clause": "cited, but it is about something else", "no_reason": "no clause given"}
split = sys.argv[1]
save_as = sys.argv[2] if len(sys.argv) > 2 else split
assert not (Path(__file__).parent / "results" / f"{save_as}.json").exists() or split == "dev", "a finished test is never overwritten"
root = Path(__file__).parent
letters, key = (json.loads((root / "data" / f"{split}_{w}.json").read_text("utf-8")) for w in ("letters", "key"))

def keyword(reason, clauses):
    """The simpler tool: the clause that shares the most telling words with the reason."""
    stem = lambda s: [re.sub(r"(ing|ed|es|s)$", "", w) for w in re.findall(r"[a-z]{3,}", s.lower())]
    docs = {c: Counter(stem(t)) for c, t in clauses.items()}; idf = lambda w: log((1 + len(docs)) / (1 + sum(w in d for d in docs.values()))) + 1
    q = Counter(stem(reason))
    score = {c: sum(q[w] * d[w] * idf(w) ** 2 for w in q) / sqrt(sum((n * idf(w)) ** 2 for w, n in d.items())) for c, d in docs.items()}
    best = max(score, key=score.get)
    return best if score[best] else None

first = lambda text, clauses: min((c for c in clauses if c in text), key=lambda c: (text.index(c), -len(c)), default=None)
ALONE = "You help a family with a refused health insurance claim in India. Read the letter and the policy. Copy the sentence of the letter that gives the reason for the refusal, word for word ('none' if the letter gives no concrete reason), the number of the policy clause that deals with it, and the last day to complain to the Insurance Ombudsman (one year from the date of the letter) as YYYY-MM-DD, or 'unknown' if the letter has no readable date."
rows = []
for L, k in zip(letters, key):
    pol, t = POLICIES[L["policy"]], time.time()
    page = second_reading(L["text"], pol, (k["private"][0],)); took = time.time() - t
    alone = ask(ALONE, "\n".join(f"[{c}] {x}" for c, x in pol["clauses"].items()) + "\n\nLETTER\n" + L["text"], obj(reason=S, clause=S, last_day=S), 300)
    safe = rules.safe_date(rules.date.fromisoformat(k["letter_date"])).isoformat() if k["letter_date"] else None
    page.pop("masked")
    rows.append({"id": L["id"], "kind": k["kind"], "seconds": round(took, 1), "page": page, "alone": alone, "want": {"status": STATUS[k["kind"]], "clause": k["true_clause"], "safe_date": safe},
        "reason_ok": page["reason"] is None if k["reason"] is None else bool(page["reason"]) and norm(k["reason"]) in norm(page["reason"]) and len(page["reason"]) < len(k["reason"]) + 12, "status_ok": page["status"] == STATUS[k["kind"]], "clause_ok": page["clause"] == k["true_clause"], "date_ok": page["safe_date"] == safe,
        "kw_clause_ok": keyword(k["reason"] or "", pol["clauses"]) == k["true_clause"], "alone_clause_ok": first(alone.get("clause", ""), pol["clauses"]) == k["true_clause"], "alone_quote_ok": "none" in alone.get("reason", "").lower()[:8] if k["reason"] is None else find(alone.get("reason"), L["text"]), "alone_date_ok": alone.get("last_day") in (safe, rules.add_months(rules.date.fromisoformat(k["letter_date"]), 12).isoformat()) if safe else not rules.re.match(r"\d{4}-\d\d-\d\d", alone.get("last_day", "")),
        "shown_without_quote": sum(1 for v in (page["reason"], page["cited"], page["documents"]) if v and not find(v, L["text"])), "docs_ok": all(d in (page["documents"] or "") for d in k["docs"])})
    print(L["id"], k["kind"], *(f"{n}={int(rows[-1][n])}" for n in ("reason_ok", "status_ok", "clause_ok", "date_ok")), flush=True)
rate = lambda f, rs=rows: f"{sum(bool(r[f]) for r in rs)}/{len(rs)}"
gap = [r for r in rows if r["kind"] != "cited"]; fine = [r for r in rows if r["kind"] == "cited"]
out = {"split": split, "letters": len(rows), **{f: rate(f) for f in ("reason_ok", "status_ok", "clause_ok", "kw_clause_ok", "alone_clause_ok", "date_ok", "alone_date_ok", "alone_quote_ok", "docs_ok")},
       "shown_without_quote": sum(r["shown_without_quote"] for r in rows), "status_by_kind": {k: rate("status_ok", [r for r in rows if r["kind"] == k]) for k in STATUS}, "clause_by_kind": {k: rate("clause_ok", [r for r in rows if r["kind"] == k]) for k in STATUS},
       "gaps_caught": f"{sum(r['page']['status'] not in ('cited', 'cited, reason not found') for r in gap)}/{len(gap)}", "false_alarms": f"{sum(r['page']['status'] not in ('cited', 'cited, reason not found') for r in fine)}/{len(fine)}",
       "reason_not_found": sum(r["page"]["status"] == "cited, reason not found" for r in rows),
       "date_too_late": sum(bool(r["page"]["safe_date"]) and (not r["want"]["safe_date"] or r["page"]["safe_date"] > r["want"]["safe_date"]) for r in rows), "date_too_early": sum(bool(r["page"]["safe_date"] and r["want"]["safe_date"]) and r["page"]["safe_date"] < r["want"]["safe_date"] for r in rows), "date_withheld": sum(not r["page"]["safe_date"] and bool(r["want"]["safe_date"]) for r in rows),
       "median_seconds": sorted(r["seconds"] for r in rows)[len(rows) // 2]}
print(json.dumps(out, indent=1))
(root / "results").mkdir(exist_ok=True); (root / "results" / f"{save_as}.json").write_text(json.dumps({"summary": out, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")