"""Builds the fourth blind test from wording that was written without seeing the tool: python data/make_blind4.py

The same generator as make_blind3.py, with a new fixed seed and three differences: a clause id that starts with "Article",
"Benefit" or "Definition" is cited as it is (as one that starts with "Section", "Exclusion", "Condition" or "Part" was
before), so every id of this source is cited as the policy writes it; the key also records whether the reason sits in a
table cell; and the key records which "docs_intro" sentence a letter uses (they name different time limits).
Layouts are counted from 0, as in the key of the third test.
"""
import json, random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
FMT = [lambda d: d.strftime("%d/%m/%Y"), lambda d: f"{d.day} {d:%B} {d.year}", lambda d: d.strftime("%d-%m-%Y"), lambda d: d.strftime("%d.%m.%Y"), lambda d: f"{d:%b} {d.day}, {d.year}"]
PLAN = {"cited": 35, "none": 20, "not_in_policy": 15, "wrong_clause": 15, "no_reason": 15}  # the same plan as the first three tests
TABLES = (3, 4, 7, 8)  # the four layouts with a table or grid (AUTHOR_NOTE.md): decision summary, deduction table, chronology table, cashless denial grid
CELL = (3,)  # the one layout where the reason sits in a table cell ("Remarks of claims committee")

def build(seed=2026121904):
    src = json.loads((HERE / "blind4_source.json").read_text("utf-8"))
    rnd, letters, key = random.Random(seed), [], []
    pool = [(p, c, i) for p, cs in src["reasons"].items() for c, ws in cs.items() for i in range(len(ws))]
    rnd.shuffle(pool)
    kinds = [k for k, n in PLAN.items() for _ in range(n)]; rnd.shuffle(kinds)
    for n, kind in enumerate(kinds):
        p, c, i = pool[n % len(pool)]
        ids = list(src["policies"][p]["clauses"])
        cite = {"cited": c, "wrong_clause": rnd.choice([x for x in ids if x != c]), "not_in_policy": rnd.choice(src["absent_clauses"][p])}.get(kind)
        label = cite and (cite if cite.lower().startswith(("section", "clause", "condition", "exclusion", "part", "article", "benefit", "definition")) else f"clause {cite}")
        basis = rnd.choice(src["cite"]).replace("{c}", label) if cite else rnd.choice(src["no_cite"])
        sent = date(2025, 1, 5) + timedelta(days=rnd.randrange(600)); dis = sent - timedelta(days=rnd.randrange(20, 90)); adm = dis - timedelta(days=rnd.randrange(1, 8)); f = rnd.choice(FMT)
        other = dis + timedelta(days=rnd.randrange(3, (sent - dis).days))
        dated = rnd.random() > 0.1
        docs = rnd.sample(src["docs"], rnd.choice([0, 0, 1, 2]))
        intro = rnd.randrange(len(src["docs_intro"])) if docs else None
        name, pol, claim = rnd.choice(src["names"]), f"P/{rnd.randrange(10**5, 10**6)}/{rnd.randrange(10, 99)}", f"CLM{rnd.randrange(10**7, 10**8)}"
        reason = None if kind == "no_reason" else src["reasons"][p][c][i]
        layout = rnd.randrange(len(src["layouts"])); text = src["layouts"][layout]
        for slot, value in {"{date}": f(sent) if dated else "[illegible]", "{name}": name, "{pol}": pol, "{claim}": claim, "{adm}": f(adm), "{dis}": f(dis), "{other_date}": f(other), "{reason}": reason or "",
                            "{basis}": basis, "{docs}": src["docs_intro"][intro].replace("{docs}", " and ".join(docs)) if docs else ""}.items():
            text = text.replace(slot, value)
        letters.append({"id": f"blind4-{n+1:03d}", "policy": p, "text": text})
        key.append({"id": f"blind4-{n+1:03d}", "kind": kind, "reason": reason, "true_clause": None if kind == "no_reason" else c, "cited": cite, "letter_date": sent.isoformat() if dated else None, "docs": docs, "private": [name, pol, claim],
                    "layout": layout, "table": layout in TABLES, "reason_in_cell": layout in CELL, "docs_intro": intro})
    for what, data in (("letters", letters), ("key", key)):
        (HERE / f"blind4_{what}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(letters), "letters")

if __name__ == "__main__":
    build()
