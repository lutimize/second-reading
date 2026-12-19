"""The code of the tool, run with recorded model answers or with no model at all. The page runs this file in the browser (Pyodide).

replay():  the whole tool. Every question to the model must be one that was recorded (demo/record.py), word for word, or it stops.
code_only(): only the parts that are code: numbered lines, dates, clause numbers, hidden names, the letter date when code alone
             can tell, and the safe date. No reason, no clause match.
"""
import hashlib
import json
import re

from blind2_code import read, rules  # the code as it ran in the second blind test; second_reading/ has been changed since

class NotRecorded(Exception):
    """The code asked the model a question that was never recorded, so the page has no answer to show."""

def key(system: str, user: str, schema: dict, max_tokens: int) -> str:
    return hashlib.sha256(json.dumps([system, user, schema, max_tokens], ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def _unmask(value, secret):
    for token, real in secret.items():
        value = value and value.replace(token, real)
    return value

def _view(letter: str, names, page: dict | None, clauses: dict | None = None) -> dict:
    """The letter as the code cut it: numbered lines, dates and clause numbers, each with the label the model sees."""
    text, secret = read.mask(letter, names)
    lines, dates, cites = read.pieces(text)
    marks = {}
    if page:
        for label, line in lines.items():
            shown = _unmask(read.body(line), secret)
            if page["reason"] and shown == page["reason"]: marks.setdefault("reason", label)
            if page["documents"] and _unmask(line, secret) == page["documents"]: marks.setdefault("documents", label)
            if page["cited"] and page["cited"] in line: marks.setdefault("cited", label)
        if page["letter_date"]:
            for label, d in dates.items():
                if (day := rules.read_date(d)) and day.isoformat() == page["letter_date"]: marks.setdefault("letter_date", label); break
    cited = read.in_policy(page["cited"], clauses) if page and page["cited"] and clauses else None  # which clause of the policy the cited number is
    return {"lines": [[k, _unmask(v, secret), v] for k, v in lines.items()], "dates": dates, "cites": cites, "masked_text": text, "hidden": len(secret), "marks": marks, "cited_clause": cited}

def replay(letter: str, policy: dict, names, answers: dict) -> dict:
    asked = []
    def ask(system, user, schema, max_tokens=400):
        k = key(system, user, schema, max_tokens)
        if k not in answers:
            raise NotRecorded(user[:200])
        asked.append(k)
        return answers[k]
    read.ask = ask
    page = read.second_reading(letter, policy, tuple(names))
    page.pop("masked")
    return {"page": page, "view": _view(letter, tuple(names), page, policy["clauses"]), "asked": asked}

def live(letter: str, policy: dict, names, url: str) -> dict:
    """The whole tool with a model that the visitor runs on their own computer (llama.cpp server). Browser only.
    llm.ask is used as it is; only the network call under it goes through the browser, because Pyodide has no sockets."""
    import io
    from js import XMLHttpRequest
    from blind2_code import llm
    def urlopen(request, timeout=None):
        xhr = XMLHttpRequest.new()
        xhr.open("POST", request.full_url, False)  # a synchronous request is allowed in a worker
        xhr.setRequestHeader("Content-Type", "application/json")
        xhr.send(request.data.decode())
        if xhr.status != 200:
            raise ConnectionError(f"the model server answered {xhr.status}")
        return io.BytesIO(xhr.responseText.encode())
    llm.urllib.request.urlopen = urlopen
    llm.URL = url.rstrip("/")
    read.ask = llm.ask
    page = read.second_reading(letter, policy, tuple(names))
    page.pop("masked")
    return {"page": page, "view": _view(letter, tuple(names), page, policy["clauses"])}

def code_only(letter: str, policy: dict | None, names) -> dict:
    text, secret = read.mask(letter, tuple(names))
    lines, dates, cites = read.pieces(text)
    day = read.letter_date(text, None, dates)  # with no answer from a model, a date is given only when the checks leave exactly one
    refused = rules.read_date(day or "")
    clauses = (policy or {}).get("clauses", {})
    return {"view": _view(letter, tuple(names), None),
            "cites": [{"cited": c, "in_policy": read.in_policy(c, clauses) if clauses else None} for c in cites.values()],
            "letter_date": refused.isoformat() if refused else None, "safe_date": rules.safe_date(refused).isoformat() if refused else None,
            "candidates": [d for d in dates.values() if rules.read_date(d)]}
