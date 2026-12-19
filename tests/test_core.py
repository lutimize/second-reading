import io
import json
from datetime import date
from pathlib import Path

import pytest

from second_reading import llm, read, rules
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
    assert page["reason"] is page["cited"] is page["clause"] is page["documents"] is None
    assert page["letter_date"] == "2026-02-04"  # the only date in the letter; code read it, not the model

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
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"why": "I made this up", "reason": "L2", "clause": "2.9" if system == read.PICK else "none", "letter_date": "D1", "documents": "none", "about": "also made up", "kind": "reason"})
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
    said = {"You sent photocopies of the bills.": "papers_fault", "The claim is rejected today.": "refusal"}  # "today" is one word of its own: not enough for a refusal line
    monkeypatch.setattr(read, "ask", lambda system, user, *a, **k: {"kind": said[user]} if system == read.AGAIN else {"reason": "none", "clause": "none", "letter_date": "none", "documents": "none"})
    assert read.point("You sent photocopies of the bills. The claim is rejected today.")["reason"] == "You sent photocopies of the bills."
    assert read.point("The claim is rejected today.")["reason"] is None

def test_a_line_that_is_not_a_reason_is_never_shown_as_one(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, user, *a, **k: {"kind": "stay"} if system == read.AGAIN else {"reason": "L1", "clause": "none", "letter_date": "none", "documents": "none"})
    assert read.point("Your papers were looked at by our team.")["reason"] is None

@pytest.mark.parametrize("text, chosen, want", [
    ("Letter dated: 12-02-2025\nTreatment taken from 31-12-2024 to 01-01-2025.", "31-12-2024", "12-02-2025"),  # the mistake of the first test
    ("Date of admission: 1 May 2025\nDate of discharge: 3 May 2025", "1 May 2025", None),
    ("Pune, 9 June 2025. Claim received on 1 June 2025.", "9 June 2025", "9 June 2025"),
    ("Date: 9 June 2025. Please reply by 30 June 2025.", "9 June 2025", "9 June 2025"),
    ("Date: 9 June 2025. Claim registered on 11 June 2025.", "9 June 2025", None),  # a letter cannot be older than what it reports
    ("No date at all.", None, None)])
def test_the_letter_date_is_checked_in_code(text, chosen, want):
    dates = read.pieces(text)[1]
    label = next((k for k, v in dates.items() if v == chosen), "none")
    assert read.letter_date(text, label, dates) == want

def test_no_reason_found_is_not_called_fine(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "refusal"} if system == read.AGAIN else {"reason": "none", "clause": "C1", "letter_date": "none", "documents": "none"})
    assert read.second_reading("Refused under clause 2.9 of the policy today.", {"clauses": {"2.9": "24 hours"}})["status"] == "cited, reason not found"

def test_names_typed_by_the_family_are_hidden():
    text, found = mask("Insured person: Meera Pillai, ward 3", ("Meera Pillai",))
    assert "Meera" not in text and found == {"[PERSON 1]": "Meera Pillai"}

@pytest.mark.parametrize("line, own", [("The claim does not fall within the purview of the policy.", False), ("Your documents were scrutinised by our medical team.", False), ("We regret to inform you that the request for the treatment taken from 1 May 2025 to 3 May 2025 could not be approved for the reason below.", False),
    ("The insured was treated at a hospital in Dubai.", True), ("You sent photocopies of the bills.", True)])
def test_a_line_that_every_letter_has_is_not_a_reason(line, own):
    assert bool(read.own_words(line)) == own

def test_the_page_shows_the_real_words_not_the_mask(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "reason", "reason": "L1", "clause": "2.9" if system == read.PICK else "none", "letter_date": "none", "documents": "none"})
    assert read.second_reading("Meera Pillai went home on the same evening.", {"clauses": {"2.9": "24 hours"}}, ("Meera Pillai",))["reason"] == "Meera Pillai went home on the same evening."

@pytest.mark.parametrize("line, want", [("Assessor's note        | The child was operated for a split lip.", "The child was operated for a split lip."), ("Remarks               : The stay was six hours.", "The stay was six hours."),
    ("| Reason for decision | The stay was six hours. |", "The stay was six hours."), ("The following items are not payable: gloves and masks.", "The following items are not payable: gloves and masks.")])
def test_a_table_cell_label_is_not_part_of_the_reason(line, want):
    assert read.body(line) == want

def test_the_reason_in_a_table_row_is_copied_without_its_label(monkeypatch):  # blind2 layout 4: 7 of 9 reasons came with "Assessor's note |" in front
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "reason"} if system == read.AGAIN else {"why": "the child was operated for a split lip", "reason": "L2", "clause": "none", "letter_date": "none", "documents": "none"})
    text = "Outcome                | Repudiated\nAssessor's note        | The child was operated for a split in the upper lip.\nTerms applied          | Hence claim stands repudiated as per policy."
    assert read.point(text)["reason"] == "The child was operated for a split in the upper lip."

def test_a_general_sentence_is_not_shown_when_the_letter_gives_no_reason(monkeypatch):  # blind2-008: the model said "none", a second question then called a general sentence a reason
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "reason"} if system == read.AGAIN else {"why": "The stay was deemed not covered under the policy terms", "reason": "none", "clause": "none", "letter_date": "none", "documents": "none"})
    text = "We regret to inform you that the claim is not payable.\nLiability of the company does not arise under the captioned policy.\nYours faithfully,"
    assert read.point(text)["reason"] is None

def test_the_models_own_words_find_the_line_it_did_not_point_to(monkeypatch):  # blind2-010: its "why" named the village clinic, its answer was "none"
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "refusal"} if system == read.AGAIN else {"why": "Treatment at an unlicensed village clinic", "reason": "none", "clause": "C1", "letter_date": "none", "documents": "none"})
    text = "Your claim is rejected.\nOn checking the register, no licence could be traced for the doctor at the village clinic.\nKindly go through Section 1(iii) of policy booklet for the applicable condition."
    assert read.point(text)["reason"] == "On checking the register, no licence could be traced for the doctor at the village clinic."

def test_every_question_is_read_from_the_start_and_answered_in_the_format(monkeypatch):  # blind2-096 changed with the prompt cache; 15 answers in blind2 were empty "thinking"
    sent = []
    class Reply:
        def __enter__(self): return io.BytesIO(json.dumps({"choices": [{"message": {"content": "{\"kind\": \"reason\"}"}}]}).encode())
        def __exit__(self, *a): return False
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda request, timeout: sent.append(json.loads(request.data)) or Reply())
    assert llm.ask("system", "user", {}) == {"kind": "reason"}
    assert sent[0]["cache_prompt"] is False and sent[0]["reasoning_format"] == "none" and sent[0]["temperature"] == 0 and sent[0]["seed"] == 1

def test_a_sentence_in_brackets_ends_a_line():  # first blind test layout: the reason came after "(clause 4.23 of the policy wording refers.)" on the same line
    lines = read.pieces("After careful consideration we have to advise that (clause 4.23 of the policy wording refers.) The amounts for calcium tablets stand disallowed.")[0]
    assert "The amounts for calcium tablets stand disallowed." in lines.values()

def test_a_line_the_model_calls_both_the_reason_and_the_papers_is_kept(monkeypatch):  # test-004: "Only scanned bills were submitted" is both
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "papers_fault"} if system == read.AGAIN else {"why": "Missing original documents", "reason": "L2", "clause": "none", "letter_date": "none", "documents": "L2"})
    assert read.point("Your documents were scrutinised.\nOnly scanned bills were submitted and originals were not produced.")["reason"] == "Only scanned bills were submitted and originals were not produced."
