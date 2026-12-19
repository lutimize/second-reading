"""Runs the tool on the 100 letters of the second blind test and keeps every question to the model and every answer.
python demo/record.py -> demo/runs/<id>.json and demo/runs/index.json

The page in demo/ replays these answers. It never asks a model. Each answer is stored under a hash of the exact question
(system text, user text, schema, token limit), so the code in the browser can only get an answer when it asks the same question.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demo"))
from blind2_code import llm, read  # noqa: E402  the code as it ran in the second blind test

def key(system: str, user: str, schema: dict, max_tokens: int) -> str:
    """The same function runs in the browser (demo/replay.py)."""
    return hashlib.sha256(json.dumps([system, user, schema, max_tokens], ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def layout_of(text: str, layouts: list) -> int:
    """Which of the 10 layouts a letter was filled into: every fixed piece of the layout is in the letter."""
    for n, layout in enumerate(layouts):
        if all(part.strip() in text for part in re.split(r"\{\w+\}", layout) if part.strip()):
            return n
    return -1

def main():
    letters = json.loads((ROOT / "data" / "blind2_letters.json").read_text("utf-8"))
    keys = json.loads((ROOT / "data" / "blind2_key.json").read_text("utf-8"))
    source = json.loads((ROOT / "data" / "blind2_source.json").read_text("utf-8"))
    tested = {r["id"]: r for r in json.loads((ROOT / "results" / "blind2.json").read_text("utf-8"))["rows"]}
    policies = source["policies"]
    for p in policies.values(): p["topics"] = {}  # as in evaluate.py: these two policies have no reviewed topics
    out = ROOT / "demo" / "runs"; out.mkdir(parents=True, exist_ok=True)
    calls = []
    def recording(system, user, schema, max_tokens=400):
        answer = llm.ask(system, user, schema, max_tokens)
        calls.append({"key": key(system, user, schema, max_tokens), "system": system, "user": user, "schema": schema, "max_tokens": max_tokens, "answer": answer})
        return answer
    read.ask = recording
    index, same = [], 0
    for L, k in zip(letters, keys):
        calls.clear(); t = time.time()
        page = read.second_reading(L["text"], policies[L["policy"]], (k["private"][0],))
        took = round(time.time() - t, 1)
        masked = page.pop("masked")
        was = tested[L["id"]]["page"]
        identical = page == was
        same += identical
        run = {"id": L["id"], "policy": L["policy"], "names": [k["private"][0]], "page": page, "masked": masked, "calls": list(calls), "seconds": took,
               "same_as_results_blind2": identical}
        (out / f"{L['id']}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        row = tested[L["id"]]
        index.append({"id": L["id"], "policy": L["policy"], "layout": layout_of(L["text"], source["layouts"]), "kind": k["kind"], "status": page["status"],
                      "reason_ok": row["reason_ok"], "status_ok": row["status_ok"], "clause_ok": row["clause_ok"], "date_ok": row["date_ok"], "same": identical})
        print(L["id"], "same" if identical else "DIFFERENT", took, flush=True)
    server = json.load(__import__("urllib.request").request.urlopen(llm.URL + "/props", timeout=30))
    meta = {"recorded": time.strftime("%Y-%m-%d"), "model": Path(server.get("model_path", "")).name, "server": server.get("build_info"),
            "letters": len(index), "same_as_results_blind2": same}
    (out / "index.json").write_text(json.dumps({"meta": meta, "letters": index}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, indent=1))

if __name__ == "__main__":
    main()
