"""The demo page must show what the tested code gives. No model is needed: the page and these tests use the recorded answers."""
import json
import sys
from pathlib import Path

import pytest

from second_reading import rules
from second_reading.quote import find

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "demo"))
import replay  # noqa: E402

RUNS = ROOT / "demo" / "runs"
INDEX = json.loads((RUNS / "index.json").read_text("utf-8"))
LETTERS = {L["id"]: L for L in json.loads((ROOT / "data" / "blind2_letters.json").read_text("utf-8"))}
KEYS = {k["id"]: k for k in json.loads((ROOT / "data" / "blind2_key.json").read_text("utf-8"))}
POLICIES = json.loads((ROOT / "data" / "blind2_source.json").read_text("utf-8"))["policies"]
for p in POLICIES.values(): p["topics"] = {}
TESTED = {r["id"]: r for r in json.loads((ROOT / "results" / "blind2.json").read_text("utf-8"))["rows"]}
IDS = [r["id"] for r in INDEX["letters"]]

def load(i): return json.loads((RUNS / f"{i}.json").read_text("utf-8"))

def test_every_letter_of_the_second_blind_test_was_recorded():
    assert IDS == list(TESTED) and len(IDS) == 100

@pytest.mark.parametrize("i", IDS)
def test_replay_asks_the_recorded_questions_and_gives_the_recorded_page(i):
    run = load(i)
    got = replay.replay(LETTERS[i]["text"], POLICIES[run["policy"]], run["names"], {c["key"]: c["answer"] for c in run["calls"]})
    assert got["asked"] == [c["key"] for c in run["calls"]]
    assert got["page"] == run["page"] and got["view"] == run["view"]

@pytest.mark.parametrize("i", IDS)
def test_the_page_says_truly_whether_the_recording_equals_the_blind_test(i):
    run = load(i)
    assert run["same_as_results_blind2"] == (run["page"] == TESTED[i]["page"])
    assert next(r for r in INDEX["letters"] if r["id"] == i)["same"] == run["same_as_results_blind2"]

def test_the_letters_that_differ_are_the_ones_reported():
    differ = [i for i in IDS if not load(i)["same_as_results_blind2"]]
    rerun = json.loads((ROOT / "results" / "stage4_rerun_blind2.json").read_text("utf-8"))["summary"]
    assert INDEX["meta"]["same_as_results_blind2"] == 100 - len(differ) == 96
    assert differ == rerun["differs"] == ["blind2-011", "blind2-089", "blind2-095", "blind2-096"]

def test_a_question_that_was_not_recorded_stops_the_replay():
    run = load(IDS[0])
    answers = {c["key"]: c["answer"] for c in run["calls"][1:]}
    with pytest.raises(replay.NotRecorded):
        replay.replay(LETTERS[IDS[0]]["text"], POLICIES[run["policy"]], run["names"], answers)

def test_a_changed_letter_does_not_get_the_recorded_answers():
    run = load(IDS[0])
    with pytest.raises(replay.NotRecorded):
        replay.replay(LETTERS[IDS[0]]["text"].replace("Hello", "Hello again"), POLICIES[run["policy"]], run["names"], {c["key"]: c["answer"] for c in run["calls"]})

@pytest.mark.parametrize("i", IDS)
def test_every_line_the_page_marks_is_in_the_letter(i):
    run, text = load(i), LETTERS[i]["text"]
    lines = {k: plain for k, plain, _ in run["view"]["lines"]}
    for what, label in run["view"]["marks"].items():
        assert label in (lines if what != "letter_date" else run["view"]["dates"])
    for _, plain, _ in run["view"]["lines"]:
        assert find(plain, text)
    if run["page"]["reason"]:
        assert "reason" in run["view"]["marks"] and run["page"]["reason"] in lines[run["view"]["marks"]["reason"]]

@pytest.mark.parametrize("i", IDS)
def test_without_a_model_the_page_never_shows_a_wrong_date(i):
    got = replay.code_only(LETTERS[i]["text"], POLICIES[LETTERS[i]["policy"]], [KEYS[i]["private"][0]])
    if got["safe_date"]:
        assert KEYS[i]["letter_date"] and got["safe_date"] == rules.safe_date(rules.date.fromisoformat(KEYS[i]["letter_date"])).isoformat()

def test_without_a_model_names_are_still_hidden():
    for i in IDS:
        got = replay.code_only(LETTERS[i]["text"], None, [KEYS[i]["private"][0]])
        assert not [v for v in KEYS[i]["private"] if v in got["view"]["masked_text"]], i
