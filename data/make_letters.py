"""Builds the letters and their answer keys. The answer is known by construction: python data/make_letters.py"""
import json, random
from datetime import date, timedelta
from pathlib import Path
from policies import POLICIES
from reasons import REASONS

HERE = Path(__file__).parent
NAMES = ["Ramesh Kulkarni", "Fatima Sheikh", "Gurpreet Singh", "Lakshmi Narayanan", "Anita Deshmukh", "Joseph Mathew", "Bilal Wani", "Sunita Yadav"]  # invented
FMT = [lambda d: d.strftime("%d/%m/%Y"), lambda d: f"{d.day} {d:%B} {d.year}", lambda d: d.strftime("%d-%m-%Y"), lambda d: d.strftime("%d.%m.%Y"), lambda d: f"{d:%b} {d.day}, {d.year}"]
CITE = {"dev": ["This is as per clause {c} of the policy.", "Please refer to clause {c}."],
        "test": ["Accordingly the claim falls under {c} of the policy conditions.", "Your attention is drawn to {c}.", "Hence, in terms of {c}, we are unable to admit liability.", "({c} of the policy wording refers.)"]}
BARE = {"dev": ["This is as per policy terms."], "test": ["Hence the claim is not admissible as per policy terms and conditions.", "The claim does not fall within the purview of the policy.", "We therefore regret our inability to entertain the claim.", "The file is accordingly closed as No Claim."]}
DOCS = ["the original discharge summary", "a cancelled cheque", "the indoor case papers", "the first consultation note", "the pre-numbered payment receipt"]
BODY = {"dev": ["{date}\nTo {name}\nPolicy No. {pol}\n\nSub: Claim {claim}\n\nWe have examined your claim for admission from {adm} to {dis}. {reason} {basis} The claim is rejected.\n{docs}\nClaims Team"],
 "test": ["CLAIMS DEPARTMENT\nRef: {claim}\nDate: {date}\n\nDear {name},\n\nThis has reference to your claim under policy {pol} for hospitalisation between {adm} and {dis}. Your documents were scrutinised by our medical team. {reason} {basis}\n\n{docs}\nAssuring you of our best services,\nAuthorised Signatory",
  "To,\n{name}\n\nSubject: Repudiation of claim no. {claim}\n\nSir/Madam,\n\nWe write regarding the admission dated {adm} (discharge {dis}) under policy number {pol}.\n\n{basis}\n\nObservation: {reason}\n\n{docs}\nDated {date}\nFor and on behalf of the Company",
  "{name} | {pol} | {claim}\nLetter dated: {date}\n\nGREETINGS FROM YOUR INSURER!\nWe value your relationship with us. We regret to inform you that the reimbursement request for the treatment taken from {adm} to {dis} could not be approved for the reason below.\n- {reason}\n{basis}\n{docs}\nThis is a system generated letter and needs no signature.",
  "INTERNAL REF {claim}\n\nDear Policyholder {name},\nPolicy: {pol}\nDate of admission: {adm}\nDate of discharge: {dis}\nDate of this letter: {date}\n\nAfter careful consideration we have to advise that {basis_l} {reason}\n\n{docs}\nYou may write to our grievance cell in case of any clarification.\nManager (Health Claims)"]}

def build(split, plan, seed):
    rnd, out, rows = random.Random(seed), [], []
    pool = [(p, c, i) for p, cs in REASONS.items() for c in cs for i in ([0] if split == "dev" else [1, 2])]
    rnd.shuffle(pool)
    kinds = [k for k, n in plan.items() for _ in range(n)]; rnd.shuffle(kinds)
    for n, kind in enumerate(kinds):
        p, c, i = pool[n % len(pool)]
        ids = list(POLICIES[p]["clauses"])
        label = lambda x: x if x.startswith("Section") else (f"clause {x}" if split == "test" else x)
        if kind == "cited": cite = c
        elif kind == "wrong_clause": cite = rnd.choice([x for x in ids if x != c and x.split("(")[0].split(".")[0] != c.split("(")[0].split(".")[0]])
        elif kind == "not_in_policy": cite = {"AROGYA-CARE": ["9.4", "4.23", "11.2"], "SURAKSHA-PLUS": ["F.3", "C.26", "G.1"], "JEEVAN-HEALTH": ["Section 8(b)", "Section 3(z)", "Section 9(a)"]}[p][rnd.randrange(3)]
        else: cite = None
        basis = rnd.choice(CITE[split]).format(c=label(cite)) if cite else rnd.choice(BARE[split])
        sent = date(2025, 1, 5) + timedelta(days=rnd.randrange(600)); dis = sent - timedelta(days=rnd.randrange(20, 90)); adm = dis - timedelta(days=rnd.randrange(1, 8)); f = rnd.choice(FMT)
        dated = rnd.random() > 0.1
        docs = rnd.sample(DOCS, rnd.choice([0, 0, 1, 2]))
        name, pol, claim = rnd.choice(NAMES), f"P/{rnd.randrange(10**5,10**6)}/{rnd.randrange(10,99)}", f"CLM{rnd.randrange(10**7,10**8)}"
        text = rnd.choice(BODY[split]).replace("Observation: {reason}\n\n" if kind == "no_reason" else "\0", "").replace("- {reason}\n" if kind == "no_reason" else "\0", "").format(date=f(sent) if dated else "[illegible]", name=name, pol=pol, claim=claim, adm=f(adm), dis=f(dis), reason="" if kind == "no_reason" else REASONS[p][c][i], basis=basis, basis_l=basis[0].lower() + basis[1:], docs=("Documents awaited: " + " and ".join(docs) + "." if docs else ""))
        out.append({"id": f"{split}-{n+1:03d}", "policy": p, "text": text})
        rows.append({"id": f"{split}-{n+1:03d}", "kind": kind, "reason": None if kind == "no_reason" else REASONS[p][c][i], "true_clause": None if kind == "no_reason" else c, "cited": cite, "letter_date": sent.isoformat() if dated else None, "docs": docs, "private": [name, pol, claim]})
    for what, data in (("letters", out), ("key", rows)):
        (HERE / f"{split}_{what}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    build("dev", {"cited": 12, "none": 8, "not_in_policy": 6, "wrong_clause": 4, "no_reason": 6}, 11)
    build("test", {"cited": 35, "none": 20, "not_in_policy": 15, "wrong_clause": 15, "no_reason": 15}, 2026)