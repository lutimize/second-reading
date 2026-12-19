"""Checks the recorded runs and adds what the page draws. No model is asked.
python demo/build.py

For every run in demo/runs: the tool's code is run again with only the recorded answers (demo/replay.py). It must ask exactly the
recorded questions, in the same order, and give the same page. Then the numbered lines are stored, so the page can draw a letter
before Python has loaded in the browser.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "demo")]
import replay  # noqa: E402

def main():
    letters = {L["id"]: L for L in json.loads((ROOT / "data" / "blind2_letters.json").read_text("utf-8"))}
    policies = json.loads((ROOT / "data" / "blind2_source.json").read_text("utf-8"))["policies"]
    for p in policies.values(): p["topics"] = {}
    runs = ROOT / "demo" / "runs"
    index = json.loads((runs / "index.json").read_text("utf-8"))
    for row in index["letters"]:
        path = runs / f"{row['id']}.json"
        run = json.loads(path.read_text("utf-8"))
        answers = {c["key"]: c["answer"] for c in run["calls"]}
        again = replay.replay(letters[row["id"]]["text"], policies[run["policy"]], run["names"], answers)
        assert again["page"] == run["page"], row["id"]
        assert again["asked"] == [c["key"] for c in run["calls"]], row["id"]
        run["view"] = again["view"]
        path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(index["letters"]), "runs replayed, same pages")

if __name__ == "__main__":
    main()
