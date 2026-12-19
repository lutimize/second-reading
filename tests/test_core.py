import io
import json
import sys
from datetime import date
from pathlib import Path

import pytest

from second_reading import cite, llm, own_date, read, rules
from second_reading.mask import mask
from second_reading.quote import find

DATA = Path(__file__).parent.parent / "data"
sys.path.insert(0, str(DATA))
from policies import POLICIES  # noqa: E402

def spent(split):
    """Letters, key and policies of a set that has been used up. The code was changed with them in view: they guard against going back, they prove nothing."""
    policies = json.loads((DATA / "blind2_source.json").read_text("utf-8"))["policies"] if split == "blind2" else POLICIES
    letters, key = (json.loads((DATA / f"{split}_{w}.json").read_text("utf-8")) for w in ("letters", "key"))
    return [(L, k, policies[L["policy"]]["clauses"]) for L, k in zip(letters, key)]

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
    ("Date: 9 June 2025. Claim registered on 11 June 2025.", "9 June 2025", "9 June 2025"),  # the date the letter gives as its own stands: the earlier of two days can only make the safe date earlier
    ("We write on 9 June 2025. Claim registered on 11 June 2025.", "9 June 2025", None),  # not marked as the letter's own: a letter cannot be older than what it reports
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

# The third blind test: a policy that numbers its clauses "Part II(b)" was read as "no clause given" in all 34 letters that cite one. A clause number is now read against the policy.
@pytest.mark.parametrize("ids, sentence, cited, clause", [
    (["4.2", "4.2.11"], "Hence the claim is denied under clause 4.2.11.", "clause 4.2.11", "4.2.11"),
    (["Part II(b)", "Part III(a)"], "This decision has been taken as per Part II(b) of the policy issued to you.", "Part II(b)", "Part II(b)"),
    (["Part II(b)", "Part III(a)"], "Applicable condition: Part III(a) (refer policy wording).", "Part III(a)", "Part III(a)"),
    (["Part II(b)"], "CLAIM REPUDIATED UNDER PART II (B) OF THE POLICY.", "PART II (B)", "Part II(b)"),
    (["Part II(b)"], "The claim is not payable under Section II(b).", "Section II(b)", "Part II(b)"),
    (["Article 9(2)(c)"], "We are unable to pay in terms of Article 9 (2) (c) of the policy wording.", "Article 9 (2) (c)", "Article 9(2)(c)"),
    (["Exclusion E-14", "Exclusion E-4"], "The treatment falls under Exclusion E-14.", "Exclusion E-14", "Exclusion E-14"),
    (["Exclusion E-14"], "The treatment falls under exclusion no. E-14 of the policy.", "exclusion no. E-14", "Exclusion E-14"),
    (["§ 12(a)(ii)"], "Kindly refer §12(a)(ii) of the policy.", "§12(a)(ii)", "§ 12(a)(ii)"),
    (["§ 12(a)(ii)"], "Kindly refer Section 12(a)(ii) of the policy.", "Section 12(a)(ii)", "§ 12(a)(ii)"),
    (["Schedule 2, para 4", "Schedule 2, para 5"], "This is as per Schedule 2, para 4 of your policy.", "Schedule 2, para 4", "Schedule 2, para 4"),
    (["Benefit B3.1"], "Hence the claim is denied under clause Benefit B3.1.", "Benefit B3.1", "Benefit B3.1"),
    (["Code Excl07"], "Exclusion Code Excl07 applies to this claim.", "Code Excl07", "Code Excl07"),
    (["Condition C-5(iii)"], "The claim stands repudiated vide Condition C-5 (iii).", "Condition C-5 (iii)", "Condition C-5(iii)"),
    (["Rule 14A"], "The claim is rejected under Rule 14A of the policy.", "Rule 14A", "Rule 14A"),
    (["B.2", "C.14"], "Please refer to Cl. C.14.", "Cl. C.14", "C.14"),
    (["IV.3", "IV.4"], "Your attention is drawn to clause IV.3.", "clause IV.3", "IV.3"),
    (["7", "12"], "The claim falls under exclusion 12 of the policy.", "exclusion 12", "12"),
    (["2.3(a)(iv)"], "Not payable as per clause 2.3[a][iv].", "clause 2.3[a][iv]", "2.3(a)(iv)"),
    (["4.1"], "The claim is repudiated under 4.1 of the policy.", "4.1", "4.1"),
    (["3.1.2"], "As per 3.1.2 the waiting period has not passed.", "3.1.2", "3.1.2"),
    (["4.1", "4.2"], "Clauses 4.1 and 4.3 apply to this claim.", "Clauses 4.1", "4.1"),
    (["Section 3(b)"], "Dental treatment is excluded under clause 3(b).", "clause 3(b)", "Section 3(b)")])
def test_a_clause_number_is_read_however_the_policy_writes_it(ids, sentence, cited, clause):
    assert read.pieces("Dear Sir, your claim is refused. " + sentence, ids)[2] == {"C1": cited}
    assert read.in_policy(cited, dict.fromkeys(ids)) == clause

@pytest.mark.parametrize("ids, sentence, cited", [
    (["Part II(b)", "Part III(a)"], "This decision has been taken as per Part IV(c) of the policy issued to you.", "Part IV(c)"),
    (["Part II(b)"], "Reference: Policy terms and conditions, Part VII.", "Part VII"),
    (["4.2.11"], "Hence the claim is denied under clause 4.2.9.", "clause 4.2.9"),
    (["4.2.11"], "The treatment falls under 4.2.9 and is not payable.", "4.2.9"),
    (["4.1"], "The claim is not payable under Section 12(c).", "Section 12(c)"),
    (["4.1"], "The claim is not payable under clause 4.1(a).", "clause 4.1(a)"),  # a sub-item that the policy does not have is not clause 4.1
    (["Exclusion E-14"], "The treatment falls under Exclusion E-22.", "Exclusion E-22"),
    (["Article 9(2)(c)"], "We are unable to pay in terms of Article 11(4)(a).", "Article 11(4)(a)"),
    (["Rule 14A"], "The claim is rejected under Rule 22B of the policy.", "Rule 22B"),
    (["Schedule 2, para 4"], "This is as per Schedule 3, para 9 of your policy.", "Schedule 3, para 9"),
    (["§ 12(a)(ii)"], "Kindly refer § 15(c)(i).", "§ 15(c)(i)"),
    (["Benefit B3.1"], "Hence the claim is denied under Benefit B9.2.", "Benefit B9.2"),
    (["Code Excl07"], "Exclusion Code Excl18 applies to this claim.", "Code Excl18")])
def test_a_clause_that_the_policy_does_not_have_is_still_seen(ids, sentence, cited):
    assert cite.find("Dear Sir, your claim is refused. " + sentence, ids) == [cited]
    assert read.in_policy(cited, dict.fromkeys(ids)) is None

@pytest.mark.parametrize("ids, sentence", [
    (["4.1"], "The claim has been scrutinised in accordance with Regulation 17 of the IRDAI (Protection of Policyholders' Interests) Regulations, 2017 and the policy contract."),
    (["Rule 14A"], "You may approach the Insurance Ombudsman under Rule 13 of the Insurance Ombudsman Rules, 2017, within one year."),
    (["Rule 14A"], "You may approach the Ombudsman as per the Insurance Ombudsman Rules, 2017 (Rule 14)."),
    (["Section 3(b)"], "Non-disclosure makes the contract void under Section 45 of the Insurance Act, 1938."),
    (["4.1"], "As stated in para 3 above, the papers were examined."),
    (["3", "4"], "The insured was treated for the same condition 3 years before the policy started."),
    (["Part II(b)"], "Part A of the claim form was not signed."),
    (["4.1"], "An amount of Rs 4.1 lakh was claimed and the room rent was 4.1 percent of the sum insured."),
    (["4.2.11", "4.2.2"], "The patient was admitted on 4.2.2026 and discharged on 11.2.2026."),
    (["11", "22"], "Health Claims Hub, 4th Floor, Sector 11, Navi Mumbai 400614, and 22 Residency Road."),
    ([], "The policy is void in this condition and no part of the premium is refunded.")])
def test_a_number_of_a_law_or_an_amount_is_not_a_clause_of_the_policy(ids, sentence):
    assert cite.find(sentence, ids) == []
    assert cite.find(sentence + " Hence the claim is denied under clause 9.9.", ids) == ["clause 9.9"]

@pytest.mark.parametrize("cited, want", [("Part II(b)", "Part II(b)"), ("part ii (b)", "Part II(b)"), ("clause Part II(b)", "Part II(b)"), ("Part II[b]", "Part II(b)"), ("Part II(b) of the policy", "Part II(b)"),
    ("Part II(c)", None), ("Part III(b)", None), ("Part II", None), ("Section 2", None), ("exclusion 14A", "Rule 14A"), ("14", None)])  # "Section 2" could be Part 2 or Schedule 2: no guess
def test_clause_lookup_does_not_depend_on_the_style_and_never_guesses(cited, want):
    assert read.in_policy(cited, dict.fromkeys(["Part II(b)", "Part 2", "Schedule 2", "Rule 14A"])) == want

@pytest.mark.parametrize("basis, status", [("This decision has been taken as per Part II(b) of the policy issued to you.", "cited"), ("Hence the claim is denied under Part V(b).", "cited, not in your policy"),
    ("Applicable condition: Part IV(a) (refer policy wording).", "cited, but it is about something else")])
def test_a_policy_numbered_in_parts_gets_the_same_page(monkeypatch, basis, status):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"clause": "Part II(b)"} if system == read.PICK else {"kind": "reason"} if system == read.AGAIN else {"why": "cataract cost above the limit", "reason": "L2", "clause": "C1", "letter_date": "none", "documents": "none"})
    page = read.second_reading("Dated: 4 May 2026\nThe amount claimed for the cataract operation is above the limit for one eye.\n" + basis, {"clauses": {"Part II(b)": "Cataract up to Rs 40,000 per eye.", "Part IV(a)": "Excluded providers."}})
    assert page["status"] == status and page["cited"] in basis and page["clause"] == "Part II(b)"

def test_a_clause_number_is_not_a_word_of_the_reason(monkeypatch):  # "Part II(b)" has letters; the old pattern left "part" and "ii" in the line as words of its own
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "refusal"} if system == read.AGAIN else {"reason": "L2", "clause": "C1", "letter_date": "none", "documents": "none"})
    text = "We regret that the claim is not payable.\nHence the claim is denied under Part II(b)."
    assert read.point(text, ["Part II(b)"])["reason"] is None

@pytest.mark.parametrize("split", ["dev", "test", "blind2", "blind3"])
def test_the_clause_numbers_of_the_spent_letters_are_found(split):
    for letter, k, clauses in spent(split):
        found = read.pieces(mask(letter["text"], (k["private"][0],))[0], clauses)[2]
        assert len(found) == bool(k["cited"]), letter["id"]
        if k["cited"]: assert cite.key(found["C1"], True) == cite.key(k["cited"], True) and read.in_policy(found["C1"], clauses) == (k["cited"] if k["kind"] != "not_in_policy" else None), letter["id"]

# The third blind test: 3 safe dates were too late and 4 were withheld. The letter date is now read by code alone, from how the letter presents it.
@pytest.mark.parametrize("text, chosen, want", [
    ("Claims Review Committee\n\n[illegible]\n\nTo: A\nRe: Your request for reconsideration of our decision dated 20/05/2026\nThe committee upholds it.", "20/05/2026", None),  # blind3-028
    ("Letter No. TG/HLT/1/R2                                    [illegible]\n\nDecision: Your claim has been examined along with the opinion of our medical referee dated Dec 18, 2024.", "Dec 18, 2024", None),  # blind3-064
    ("[illegible] 18:42 | BMHA-CLM\nDear A, your claim for admission on 3 May 2026 has been rejected. The surgery was done on 5 May 2026.", "5 May 2026", None),
    ("Msg sent [illegible]. The file was closed on 5 May 2026.", "5 May 2026", None),
    ("Date of letter: (not legible)\nThe file was closed on 5 May 2026.", "5 May 2026", None),
    ("Date: 2O/O5/2O26\nThe committee met on 3 May 2026.", "3 May 2026", None),  # a letter typed in or read by a machine: the place of the date holds something else
    ("Date: 31.02.2026\nThe committee met on 3 May 2026.", "3 May 2026", None),
    ("Dated at Mumbai\nThe committee met on 3 May 2026.", "3 May 2026", None),
    ("Date:\n\nDear Sir, the committee met on 3 May 2026.", "3 May 2026", None),
    ("Date of letter: Mar 19, 2026\nDecision: The policy commenced on 02-09-2026 and the first symptoms of dengue fever were noted on 19-09-2026.", "19-09-2026", "Mar 19, 2026"),  # blind3-048
    ("Dated: Apr 2, 2026\n3. The date of admission, 21-10-2026, falls within 30 days of commencement of the first policy on 29-09-2026.", "Apr 2, 2026", "Apr 2, 2026"),  # blind3-004 was withheld
    ("Claims Review Committee\n\n18-06-2026\n\nTo: A\nThe hospitalisation was intimated on 14-11-2026.", "18-06-2026", "18-06-2026"),  # blind3-082 was withheld
    ("Dear Sir,\nWe refer to our decision dated 20/05/2026, which stands.", "20/05/2026", None),  # no date of its own at all
    ("Generated on: 4 May 2026\nClaim registered on 1 May 2026.", "none", "4 May 2026"),
    ("Date of issue : 04.05.2026", "none", "04.05.2026"),
    ("Sent: Monday, 4 May 2026 10:42\nSubject: Your claim", "none", "4 May 2026"),
    ("Hyderabad, 4 May 2026\n\nDear Sir,", "none", "4 May 2026"),
    ("4 May 2026, Hyderabad\n\nDear Sir,", "none", "4 May 2026"),
    ("| Letter date | 4 May 2026 |\n| Date of admission | 1 May 2026 |", "none", "4 May 2026"),
    ("Date of letter\n4 May 2026\nDate of discharge\n2 May 2026", "none", "4 May 2026"),
    ("Statement Date\t04/05/2026\nDate of Admission\t01/05/2026", "none", "04/05/2026"),
    ("| Request | Date | Amount |\n| Initial pre-authorisation | 15.03.2026 | Rs 85,000 |", "15.03.2026", None),
    ("| Claim No | DOA | DOD |\n| 771 | 26.05.2026 | 27.05.2026 |", "27.05.2026", None),
    ("| Claim No | Discharged |\n| 771 | 27.05.2026 |", "27.05.2026", None),  # a cell of a table is not the head of a letter
    ("CLM771      26.05.2026      27.05.2026      Repudiated", "27.05.2026", None),
    ("26.05.2026      27.05.2026", "27.05.2026", None),  # two bare dates on a line are a row of a table or a period, not the head of a letter
    ("Date of discharge\n12-05-2025", "12-05-2025", None),
    ("Valid until\n31-12-2027", "31-12-2027", None),
    ("12-05-2025      Pharmacy      1,200", "12-05-2025", None),
    ("The next premium is due on 1 January 2027.", "1 January 2027", None),
    ("Date: 1 May 2026\nLetter issued on 3 May 2026", "3 May 2026", None),  # two different dates marked as the letter's own
    ("Date: 4 May 2026\nDear Sir,\nReceived by: ________   Date: ________", "none", "4 May 2026"),  # a line to fill in on a slip is not an unreadable date
    ("Date: ________\nThe committee met on 3 May 2026.", "3 May 2026", None),
    ("Authorised Signatory\n[illegible]\nDate: 4 May 2026", "none", "4 May 2026"),  # what cannot be read is a signature; the date has its label
    ("Date of discharge: [illegible]\nDate: 4 May 2026", "none", "4 May 2026"),
    ("We write on 9 June 2025 about your claim.", "9 June 2025", "9 June 2025"),  # in a sentence: only when the model points at it
    ("We write on 9 June 2025 about your claim.", "none", None),
    ("[date illegible]\n\nDear Sir,\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),  # a part of the letter cannot be read, in whatever words: no date from a sentence
    ("(date not legible)\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),
    ("Date illegible\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),
    ("__/__/2026\n\nDear Sir,\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),
    ("1_ March 2027\n\nDear Sir,\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),
    ("?? June 2026\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", None),
    ("Dear Sir,\nThe committee met on 3 May 2026 and looked at the file again.", "3 May 2026", "3 May 2026"),
    ("Date: 4 May 2026\nThe discharge summary sent to us is illegible.", "none", "4 May 2026")])  # the date has its label: what else cannot be read does not matter
def test_the_letter_date_is_the_one_the_letter_marks_as_its_own(text, chosen, want):
    dates = read.pieces(text)[1]
    assert read.letter_date(text, next((k for k, v in dates.items() if v == chosen), "none"), dates) == want

def test_a_date_in_the_reason_sentence_is_never_the_letter_date():  # blind3-048: "noted on 19-09-2026" was taken as the date of the letter
    text = "Your claim is refused. The file was read again on 19-09-2026."
    assert read.letter_date(text, "D1", {"D1": "19-09-2026"}) == "19-09-2026"
    assert read.letter_date(text, "D1", {"D1": "19-09-2026"}, "The file was read again on 19-09-2026.") is None

def test_an_unreadable_letter_date_gives_no_safe_date(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "reason"} if system == read.AGAIN else {"reason": "none", "clause": "none", "letter_date": "D1", "documents": "none"})
    page = read.second_reading("Claims Review Committee\n\n[illegible]\n\nRe: Your request for reconsideration of our decision dated 20/05/2026", {"clauses": {"2.9": "24 hours"}})
    assert page["letter_date"] is None and page["safe_date"] is None

@pytest.mark.parametrize("split", ["dev", "test", "blind2", "blind3"])
def test_code_alone_reads_the_letter_date_of_the_spent_letters(split):
    for letter, k, _ in spent(split):
        got = rules.read_date(own_date.letter_date(mask(letter["text"], (k["private"][0],))[0], None, {}) or "")
        assert (got and got.isoformat()) == k["letter_date"], letter["id"]

# The third blind test, layout 1: the reason sat in a cell of a table row, and the whole row was shown (0 of 10).
@pytest.mark.parametrize("line, want", [
    ("| CLM771 | 26.05.2026 | 27.05.2026 | 1,46,250 | 0 | Repudiated | The stay in hospital was less than 24 hours. |", "The stay in hospital was less than 24 hours."),
    ("CLM771\t26.05.2026\tRepudiated\tThe stay in hospital was less than 24 hours.", "The stay in hospital was less than 24 hours."),
    ("Remarks          The stay in hospital was less than 24 hours.", "The stay in hospital was less than 24 hours."),
    ("| Knee replacement at a hospital in Nashik | Repudiated | The waiting period of two years has not passed. | Papers were sent in time |", "The waiting period of two years has not passed."),
    ("| Claim No | DOA | DOD | Status | Remarks |", "DOA | DOD | Status | Remarks"),  # no cell says anything: as before
    ("The stay in hospital was less than 24 hours.", "The stay in hospital was less than 24 hours.")])
def test_of_a_table_row_only_the_cell_that_says_something_is_the_reason(line, want):
    assert read.body(line) == want and want in line

def test_the_reason_in_a_cell_of_a_table_row_is_shown_without_the_row(monkeypatch):
    monkeypatch.setattr(read, "ask", lambda system, *a, **k: {"kind": "reason"} if system == read.AGAIN else {"why": "co-payment for age above 60", "reason": "L3", "clause": "none", "letter_date": "none", "documents": "none"})
    text = "Documents received : 22-06-2026\n| Claim No | DOA | DOD | Amount Claimed (Rs) | Status | Remarks |\n| CLM1 | 18-06-2026 | 19-06-2026 | 1,46,250 | Repudiated | Co-payment for insured persons above 60 years of age has been deducted and the balance is not payable. |"
    page = read.point(text)
    assert page["reason"] == "Co-payment for insured persons above 60 years of age has been deducted and the balance is not payable." and find(page["reason"], text)

# Development after the third blind test: on the spent sets 4 correctly cited letters were called "about something else" because, among all clauses, a near one won. Asked again with just the two, the model kept 46 of 47 true alarms and dropped 3 of the 4 false ones (spent letters: this proves nothing).
@pytest.mark.parametrize("among_two, status, clause", [("6.5", "cited", "6.5"), ("7.3", "cited, but it is about something else", "7.3"), (None, "cited, but it is about something else", "7.3")])
def test_about_something_else_is_said_only_after_the_two_clauses_are_compared(monkeypatch, among_two, status, clause):
    asked = []
    def ask(system, user, *a, **k):
        if system == read.PICK:
            asked.append(user)
            return {"clause": "7.3"} if "[4.1]" in user else {"clause": among_two} if among_two else {}
        return {"kind": "reason"} if system == read.AGAIN else {"why": "told too late about the admission", "reason": "L1", "clause": "C1", "letter_date": "none", "documents": "none"}
    monkeypatch.setattr(read, "ask", ask)
    page = read.second_reading("No intimation of the urgent hospitalisation was received by our desk until after discharge.\nHence the claim is denied under clause 6.5.",
                               {"clauses": {"4.1": "Room rent up to 1% of the sum insured.", "6.5": "Emergency admissions must be notified within 24 hours.", "7.3": "Claim papers must reach us within 30 days of discharge."}})
    assert page["status"] == status and page["clause"] == clause
    assert "[6.5]" in asked[-1] and "[7.3]" in asked[-1] and "[4.1]" not in asked[-1] and len(asked) == (2 if among_two else 3)

def test_a_right_pick_is_not_asked_again(monkeypatch):
    asked = []
    monkeypatch.setattr(read, "ask", lambda system, user, *a, **k: (asked.append(user), {"clause": "6.5"})[1] if system == read.PICK else {"kind": "reason"} if system == read.AGAIN else {"why": "told too late about the admission", "reason": "L1", "clause": "C1", "letter_date": "none", "documents": "none"})
    page = read.second_reading("No intimation of the urgent hospitalisation was received by our desk until after discharge.\nHence the claim is denied under clause 6.5.", {"clauses": {"6.5": "Emergency admissions must be notified within 24 hours.", "7.3": "Claim papers must reach us within 30 days of discharge."}})
    assert page["status"] == "cited" and len(asked) == 1
