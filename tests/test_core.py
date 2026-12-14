import json
from datetime import date
from pathlib import Path

import pytest

from second_reading import read, rules
from second_reading.mask import mask
from second_reading.quote import find

DATA = Path(__file__).parent.parent / "data"

@pytest.mark.parametrize("text, want", [("04/02/2026", date(2026, 2, 4)), ("4 February 2026", date(2026, 2, 4)), ("Feb 4, 2026", date(2026, 2, 4)), ("31.02.2026", None), ("[illegible]", None), ("2026", None)])
def test_dates_are_day_first_and_never_guessed(text, want):
    assert rules.read_date(text) == want

def test_the_safe_date_is_never_later_than_the_rule():
    refused = date(2025, 3, 10)
    assert rules.safe_date(refused) == date(2026, 3, 9)
    assert rules.safe_date(date(2024, 2, 29)) == date(2025, 2, 27)
    for sent, reply in [(date(2025, 3, 12), None), (date(2025, 3, 12), date(2025, 3, 30))]:
        assert rules.safe_date(refused) < rules.rule_date(sent, reply)
    assert rules.rule_date(date(2025, 1, 31), None) == date(2026, 2, 27)
    assert rules.may_go_from(date(2025, 1, 31), None) == date(2025, 3, 1)

@pytest.mark.parametrize("split", ["dev", "test"])
def test_no_private_value_reaches_the_model(split):
    key = json.loads((DATA / f"{split}_key.json").read_text("utf-8"))
    for letter, k in zip(json.loads((DATA / f"{split}_letters.json").read_text("utf-8")), key):
        text, found = mask(letter["text"])
        assert not [v for v in k["private"] if v in text], text
        assert set(k["private"]) <= set(found.values())

def test_quotes():
    assert find("too  SHORT", "The stay was too\nshort.") and not find("too long", "too short") and not find("", "x") and not find(None, "x")

def test_a_label_that_does_not_exist_gives_nothing(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda *a, **k: {"reason": "L99", "clause": "clause 9.9", "letter_date": "1 May 2026", "documents": "Send your card."})
    page = read.second_reading("Dated 04/02/2026. Too short a stay, clause 2.9.", {"clauses": {"2.9": "24 hours"}})
    assert page["reason"] is page["cited"] is page["safe_date"] is page["clause"] is page["documents"] is None

def test_pieces_are_word_for_word():
    for split in ("dev", "test"):
        for letter, k in zip(json.loads((DATA / f"{split}_letters.json").read_text("utf-8")), json.loads((DATA / f"{split}_key.json").read_text("utf-8"))):
            lines, dates, cites = read.pieces(letter["text"])
            assert all(v in letter["text"] for d in (lines, dates, cites) for v in d.values())
            assert bool(cites) == bool(k["cited"])

@pytest.mark.parametrize("cited, want", [("clause 4.1", "4.1"), ("Clause 4.11", "4.11"), ("4.1.", "4.1"), ("clause 4.23", None), ("Section 3(b)", "Section 3(b)"), ("section 3 (b)", "Section 3(b)")])
def test_clause_lookup_is_exact(cited, want):
    assert read.in_policy(cited, {"4.1": "", "4.11": "", "Section 3(b)": ""}) == want
def test_every_sentence_is_written_by_people(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"why": "I made this up", "reason": "L2", "clause": "2.9" if system == read.PICK else "none", "letter_date": "D1", "documents": "none", "about": "also made up"})
    text, policy = "Dated 04/02/2026.\nToo short a stay.", {"clauses": {"2.9": "24 hours in hospital"}, "topics": {"2.9": "short_stay"}}
    page = read.second_reading(text, policy)
    known = text + policy["clauses"]["2.9"] + str(read.TOPICS) + "2.9 no clause given 2026-02-04 2027-02-03"
    for v in page.values():
        for s in ([v] if isinstance(v, str) else v if isinstance(v, list) else []): assert s in known
    assert page["says"] and page["reason"] == "Too short a stay."

def test_no_explanation_promises_or_judges():
    for _, says, check in read.TOPICS.values():
        assert says.startswith("The insurer") and len(check) == 2
        assert not any(w in (says + " ".join(check)).lower() for w in ("wrong", "unfair", "win", "illegal", "should", "entitled"))

def test_no_reason_is_checked_line_by_line(monkeypatch):
    said = {"You sent photocopies of the bills.": "papers_fault", "The claim is rejected today.": "refusal"}
    monkeypatch.setattr(read, "ask", lambda system, user, *a, **k: {"kind": said[user]} if system == read.AGAIN else {"reason": "none", "clause": "none", "letter_date": "none", "documents": "none"})
    assert read.point("You sent photocopies of the bills. The claim is rejected today.")["reason"] == "You sent photocopies of the bills."
    assert read.point("The claim is rejected today.")["reason"] is None
