"""One letter and one policy in, one checked page out."""
import re
from datetime import date

from . import rules
from .cite import find as clause_numbers, in_policy
from .llm import ask
from .mask import mask
from .rules import DATE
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
CLAUSE = r"(?i:\b(?:clause|section|condition|exclusion)s?\.? )(?:no\.? )?[A-Z]?\.?\d+(?:\.\d+)*(?:\([a-z]+\))?"  # the plain forms, for a line read without its letter; cite.py finds the clause numbers of a letter

def pieces(text: str, ids=()) -> tuple[dict, dict, dict]:
    """Lines, dates and clause numbers of the letter, each with a label. The model points at a label. Code copies the words, so a quote cannot be invented.
    ids: the clause numbers of the policy, so that a number is found however the policy writes it."""
    lines = [s.strip() for s in re.split(r"\n+|(?<=[.!?]) +(?=[A-Z(])|(?<=[.!?]\)) +(?=[A-Z])", text) if len(s.strip()) > 2]
    label = lambda tag, xs: {f"{tag}{i + 1}": x for i, x in enumerate(dict.fromkeys(xs))}
    return label("L", lines), label("D", re.findall(DATE, text)), label("C", clause_numbers(text, ids))

COMMON = set("""a about accordance according accordingly admissible admission admit admitted advise after against all am an and any apply approve approved are as assess assessed assuring at attention basis
be been below best between by can cannot careful carefully case claim claims close closed company concerned condition conditions consider consideration considered contact could cover coverage customer date dated dear decision decline declined deny denied department desk detail details did
discharge discharged do document documents does drawn due during enquiry entertain entertained examined examination fall falls file find following for found from further given grievance has have health help hence hereby hospital hospitalisation hospitalization if in inability inform information insurance insured insurer internal
into is it its kindly letter liability may medical member mentioned need no not note of office on online or other our out outside papers pay payable payment per please policy process processed provision provisions purview query reason reasons received ref reference refer refers refuse refused regard regarding regret reject rejected
reimbursement repudiate repudiated repudiation request response review reviewed said same sanction scope scrutinised scrutiny section services settle settled shall sir madam so stands stated stay subject submitted such taken team terms that the their them therefore these this those thank to treated treatment
under unable unfortunately up upon us valued verified was we were which will wish with within without wording would write you your yours""".split())

def own_words(line: str) -> int:
    """How many words of the line are not in every refusal letter. A line with none of its own can never be shown as the reason."""
    left = re.sub(r"\[[^\]]*\]", " ", re.sub(CLAUSE, " ", re.sub(DATE, " ", line)))
    return len({w for w in re.findall(r"[a-z]{2,}", left.lower()) if w not in COMMON})

LABEL = r"[A-Z][A-Za-z'\u2019/().&-]*(?: [A-Za-z'\u2019/().&-]+){0,3}"  # at most four words: "Remarks", "Assessor's note", "Date of admission"

def body(line: str) -> str:
    """Without a label in front ("Observation:", or a table cell "Remarks   |") and without a closing table bar."""
    return re.sub(r"\s*\|\s*$", "", re.sub(rf"^(?:\|\s*)?(?:[-*\u2022] *)?(?:{LABEL}\s*[:|]\s+)?", "", line))

WHY_COMMON = set("cover covered deemed denied deny due lack non not patient rejection refusal".split())  # words the model uses to say that any claim was refused
stem = lambda w: re.sub(r"(?:ing|ed|es|s)$", "", w) if len(w) > 4 else w
STEMS = {stem(w) for w in COMMON | WHY_COMMON}

def said(text: str) -> set:
    """The telling words of a text, roughly stemmed: not dates, clause numbers, hidden values or words that every refusal has."""
    left = re.sub(r"\[[^\]]*\]", " ", re.sub(CLAUSE, " ", re.sub(DATE, " ", text)))
    return {stem(w) for w in re.findall(r"[a-z]{3,}", left.lower())} - STEMS

EVENT = r"(?i)admi(?:ssion|tted)|discharg|hospitali[sz]|treat(?:ment|ed)|stay|birth|\bdob\b|recei[pv]|regist|submi|intimat|lodged|inception|commenc|expir|renew|valid|\bfrom\b|\bto\b|between"
LATER = r"(?i)\b(?:before|by|until|till|within|latest|expir\w*|valid\w*|renew\w*)\W*(?:\w+\W+){0,2}$"

def letter_date(text: str, chosen: str | None, dates: dict) -> str | None:
    """The date the model picked must pass two checks in code: the words before it do not name another event, and no past event in the letter is later. Otherwise the page gives no date."""
    seen = []
    for m in re.finditer(DATE, text):
        if day := rules.read_date(m[0]):
            before = re.split(r"[\n|;]|(?<=[.!?]) ", text[:m.start()])[-1]
            seen.append((m[0], day, before[-60:]))
    past = [d for _, d, b in seen if not re.search(LATER, b)]
    fits = {s for s, d, b in seen if not re.search(EVENT, b) and not re.search(LATER, b) and d == max(past)}
    picked = dates.get(chosen)
    return picked if picked in fits else next(iter(fits)) if len(fits) == 1 else None

def point(text: str, ids=()) -> dict:
    lines, dates, cites = pieces(text, ids)
    named = "|".join([*map(re.escape, sorted(cites.values(), key=len, reverse=True)), CLAUSE])
    plain = lambda v: re.sub(named, " ", v)  # without the clause numbers of this letter, however its policy writes them: "Part II(b)" is not a word of the reason
    reasons = {k: v for k, v in lines.items() if plain(v) == v or len(re.findall(r"[A-Za-z]{4,}", plain(v))) > 3}  # "Please refer to clause 4.1." is not a reason
    show = lambda title, d: f"{title}\n" + ("\n".join(f"{k}: {v}" for k, v in d.items()) or "(nothing)")
    around = {k: f"{v}   in: \"{next((s for s in text.splitlines() if v in s), '')[:140]}\"" for k, v in dates.items()}
    choose = lambda d: {"type": "string", "enum": [*d, "none"]}
    request = lambda d: ask(READ, "\n\n".join([show("LINES", d), show("DATES", around), show("CLAUSE NUMBERS", cites)]), obj(why={"type": "string", "maxLength": 160}, reason=choose([k for k in d if k in reasons]), clause=choose(cites), letter_date=choose(dates), documents=choose(d)), 200)
    a = request(lines)
    bare = lambda v: re.sub(rf"\([^()]*(?:{named})[^()]*\) *", "", v)
    kinds = {}
    def kind(v):
        if v not in kinds: kinds[v] = ask(AGAIN, bare(v), obj(kind={"type": "string", "enum": list(KINDS)}), 30).get("kind")
        return kinds[v]
    def is_reason(v):
        own = own_words(plain(body(v)))
        if not own or len(body(v).split()) < 4: return False
        return kind(v) in ("reason", "papers_fault") or own > 1 and kind(v) in ("refusal", "terms", None)  # with words of its own, a refusing sentence also says why
    docs = lines.get(a.get("documents"))
    reason = lines.get(a.get("reason"))
    if "why" not in a:  # nothing of the model's own to compare with (an empty answer): the second question alone decides, as before
        if reason is None or not is_reason(reason):
            left = {k: v for k, v in reasons.items() if v not in (reason, docs) and is_reason(v)}
            reason = next(iter(left.values())) if len(left) == 1 else left.get(request(left).get("reason")) if left else None
    else:
        can = [v for k, v in lines.items() if k in reasons and (v != docs or v == reason) and own_words(plain(body(v))) and len(body(v).split()) >= 4]  # the line asking for papers only when the model calls it the reason too
        why = said(plain(a["why"]))  # the model's own words are never shown; code only compares them with the lines
        agree = lambda v: len(why & said(plain(body(v))))
        strong = lambda v: kind(v) in ("reason", "papers_fault")
        best = max(map(agree, can), default=0)
        top = [v for v in can if agree(v) == best]
        if reason in can and (agree(reason) or strong(reason)): pass  # the model's line, backed by its own words or by a second question
        elif best >= 2 and len(top) == 1 and kind(top[0]) not in ("stay", "contact", "papers_wanted"): reason = top[0]  # the one line that says what the model wrote in its own words
        elif reason in can and is_reason(reason): pass
        else:  # one line that the second question calls a reason and that shares a word with the model's own; otherwise "no reason given"
            backed = [v for v in can if v != reason and agree(v) and strong(v)]
            reason = backed[0] if len(backed) == 1 else None
    reason = reason and body(reason)
    return {"reason": reason, "cited": cites.get(a.get("clause")), "letter_date": letter_date(text, a.get("letter_date"), dates), "documents": lines.get(a.get("documents"))}

PICK = "You match the reason for a refused health claim to the one clause of the policy that deals with it. Read every clause. First write in a few words what the reason is about, then the number of the clause. There is always a closest clause."
TOPIC = "Choose the topic that fits this clause of a health insurance policy."

def pick(reason: str, clauses: dict) -> str | None:
    listing = "\n".join(f"[{c}] {t}" for c, t in clauses.items())
    a = ask(PICK, f"POLICY\n{listing}\n\nREASON\n{reason}", obj(about={"type": "string", "maxLength": 160}, clause={"type": "string", "enum": list(clauses)}), 160)
    return a.get("clause") or ask(PICK, f"POLICY\n{listing}\n\nREASON\n{reason}", obj(clause={"type": "string", "enum": list(clauses)}), 30).get("clause")

def topic(clause: str) -> str | None:
    """Done once for each clause of a policy, so a person can check the result before any family sees it."""
    return ask(TOPIC, "TOPICS\n" + "\n".join(f"{k}: {v[0]}" for k, v in TOPICS.items()) + f"\n\nCLAUSE\n{clause}", obj(topic={"type": "string", "enum": list(TOPICS)}), 30).get("topic")

def second_reading(letter: str, policy: dict, names: tuple = ()) -> dict:
    text, secret = mask(letter, names)
    clauses = policy["clauses"]
    facts = point(text, list(clauses))
    reason, cited = facts["reason"], facts["cited"]
    match = pick(reason, clauses) if reason else None
    real = in_policy(cited, clauses) if cited else None
    status = "no clause given" if not cited else "cited, not in your policy" if not real else "cited, reason not found" if match is None else "cited" if match == real else "cited, but it is about something else"
    refused = rules.read_date(facts["letter_date"] or "")
    shown = match or real
    about = TOPICS.get((policy.get("topics") or {}).get(shown))
    def unmask(v):
        for token, value in secret.items(): v = v and v.replace(token, value)
        return v
    return {"reason": unmask(reason), "cited": cited, "status": status, "clause": shown, "clause_text": clauses.get(shown), "says": about and about[1], "check": about and about[2],
            "documents": unmask(facts["documents"]), "letter_date": refused.isoformat() if refused else None,
            "safe_date": rules.safe_date(refused).isoformat() if refused else None, "masked": secret}