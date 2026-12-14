"""One letter and one policy in, one checked page out."""
import re
from datetime import date

from . import rules
from .llm import ask
from .mask import mask
from .topics import TOPICS

S = {"type": "string"}
obj = lambda **p: {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}
READ = ("You read a health insurance refusal letter. Its lines, dates and clause numbers are listed with labels. Answer with labels only. Answer \"none\" when the letter does not say it.\n"
        "why: first write, in a few words, what happened with this patient or this bill that made the insurer say no.\n"
        "reason: the label of the line that says this. It is the line with the concrete fact about this patient, this treatment or this bill because of which the claim is refused. Not a general line such as \"not admissible as per policy terms\", not a greeting, not a request for papers. Answer \"none\" when the letter only says that the claim is not admissible, without any fact.\n"
        "clause: the policy clause or section that the letter names as its ground.\n"
        "letter_date: the date on which the letter was written. Not the admission, not the discharge.\n"
        "documents: the line that asks for papers still missing.")
KINDS = {"stay": "says from when to when the patient was in hospital, or that the claim was looked at", "refusal": "only says that the claim is refused, rejected, closed or not admissible",
         "terms": "only says that policy terms, conditions or a clause apply", "papers_wanted": "asks for papers that are still missing", "papers_fault": "says that the papers sent were late, copies or wrong", "contact": "greeting, help, signature, contact",
         "reason": "says what is the matter with this patient, illness, treatment, bill, hospital, policy or with the papers sent"}
AGAIN = "Sort one line of a letter from a health insurer into one kind.\n" + "\n".join(f"{k}: {v}" for k, v in KINDS.items())
DATE = r"\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{1,2}(?:st|nd|rd|th)? [A-Z][a-z]+,? \d{4}|[A-Z][a-z]+ \d{1,2},? \d{4}"
CLAUSE = r"(?i:\b(?:clause|section|condition|exclusion)s?\.? )(?:no\.? )?[A-Z]?\.?\d+(?:\.\d+)*(?:\([a-z]+\))?"

def pieces(text: str) -> tuple[dict, dict, dict]:
    """Lines, dates and clause numbers of the letter, each with a label. The model points at a label. Code copies the words, so a quote cannot be invented."""
    lines = [s.strip() for s in re.split(r"\n+|(?<=[.!?]) +(?=[A-Z(])", text) if len(s.strip()) > 2]
    label = lambda tag, xs: {f"{tag}{i + 1}": x for i, x in enumerate(dict.fromkeys(xs))}
    return label("L", lines), label("D", re.findall(DATE, text)), label("C", re.findall(CLAUSE, text))

def point(text: str) -> dict:
    lines, dates, cites = pieces(text)
    reasons = {k: v for k, v in lines.items() if not re.search(CLAUSE, v) or len(re.findall(r"[A-Za-z]{4,}", re.sub(CLAUSE, "", v))) > 3}  # "Please refer to clause 4.1." is not a reason
    show = lambda title, d: f"{title}\n" + ("\n".join(f"{k}: {v}" for k, v in d.items()) or "(nothing)")
    around = {k: f"{v}   in: \"{next((s for s in text.splitlines() if v in s), '')[:140]}\"" for k, v in dates.items()}
    choose = lambda d: {"type": "string", "enum": [*d, "none"]}
    a = ask(READ, "\n\n".join([show("LINES", lines), show("DATES", around), show("CLAUSE NUMBERS", cites)]), obj(why={"type": "string", "maxLength": 160}, reason=choose(reasons), clause=choose(cites), letter_date=choose(dates), documents=choose(lines)), 200)
    reason = lines.get(a.get("reason"))
    if reason is None:  # "none" is checked line by line before the page says that the letter gives no reason
        yes = [v for v in reasons.values() if len(v.split()) > 3 and "[" not in v and v != lines.get(a.get("documents")) and ask(AGAIN, v, obj(kind={"type": "string", "enum": list(KINDS)}), 30).get("kind") in ("reason", "papers_fault")]
        reason = yes[0] if len(yes) == 1 else None
    return {"reason": reason, "cited": cites.get(a.get("clause")), "letter_date": dates.get(a.get("letter_date")), "documents": lines.get(a.get("documents"))}

PICK = "You match the reason for a refused health claim to the one clause of the policy that deals with it. Read every clause. First write in a few words what the reason is about, then the number of the clause. There is always a closest clause."
TOPIC = "Choose the topic that fits this clause of a health insurance policy."

def same(a: str, b: str) -> bool:
    key = lambda s: re.sub(r"(?i)\b(clause|section|no|number|of the policy)\b|[\s.:]+$|\s", "", s.replace("Section", "")).strip(".").lower()
    return key(a) == key(b)

def in_policy(cited: str, clauses: dict) -> str | None:
    return next((c for c in clauses if same(c, cited)), None)

def pick(reason: str, clauses: dict) -> str | None:
    listing = "\n".join(f"[{c}] {t}" for c, t in clauses.items())
    a = ask(PICK, f"POLICY\n{listing}\n\nREASON\n{reason}", obj(about={"type": "string", "maxLength": 160}, clause={"type": "string", "enum": list(clauses)}), 160)
    return a.get("clause") or ask(PICK, f"POLICY\n{listing}\n\nREASON\n{reason}", obj(clause={"type": "string", "enum": list(clauses)}), 30).get("clause")

def topic(clause: str) -> str | None:
    """Done once for each clause of a policy, so a person can check the result before any family sees it."""
    return ask(TOPIC, "TOPICS\n" + "\n".join(f"{k}: {v[0]}" for k, v in TOPICS.items()) + f"\n\nCLAUSE\n{clause}", obj(topic={"type": "string", "enum": list(TOPICS)}), 30).get("topic")

def second_reading(letter: str, policy: dict) -> dict:
    text, secret = mask(letter)
    clauses = policy["clauses"]
    facts = point(text)
    reason, cited = facts["reason"], facts["cited"]
    match = pick(reason, clauses) if reason else None
    real = in_policy(cited, clauses) if cited else None
    status = "no clause given" if not cited else "cited, not in your policy" if not real else "cited" if match in (real, None) else "cited, but it is about something else"
    refused = rules.read_date(facts["letter_date"] or "")
    shown = match or real
    about = TOPICS.get((policy.get("topics") or {}).get(shown))
    return {"reason": reason, "cited": cited, "status": status, "clause": shown, "clause_text": clauses.get(shown), "says": about and about[1], "check": about and about[2],
            "documents": facts["documents"], "letter_date": refused.isoformat() if refused else None,
            "safe_date": rules.safe_date(refused).isoformat() if refused else None, "masked": secret}