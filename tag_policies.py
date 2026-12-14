"""Gives each clause a topic, once for each policy. python tag_policies.py -> data/topics.json, checked against the hand-made key below."""
import json, sys
from pathlib import Path
root = Path(__file__).parent; sys.path.insert(0, str(root / "data"))
from policies import POLICIES
from second_reading.read import topic
KEY = {"AROGYA-CARE": "not_a_hospital short_stay amount_limit pre_existing waiting_list first_days tests_only excluded_treatment items papers late_notice not_told not_in_force",
       "SURAKSHA-PLUS": "short_stay not_necessary amount_limit place pre_existing waiting_list excluded_treatment excluded_treatment unproven excluded_treatment items amount_limit not_in_force",
       "JEEVAN-HEALTH": "amount_limit place excluded_treatment excluded_treatment excluded_treatment excluded_treatment excluded_treatment place first_days pre_existing papers two_insurers"}
got, good, n = {}, 0, 0
for name, p in POLICIES.items():
    got[name] = {}
    for (c, text), want in zip(p["clauses"].items(), KEY[name].split(), strict=True):
        got[name][c] = topic(text); n += 1; good += got[name][c] == want
        if got[name][c] != want: print(name, c, "model", got[name][c], "key", want)
print(f"model {good}/{n}")
json.dump({"model": got, "model_score": f"{good}/{n}", "reviewed": {name: dict(zip(p["clauses"], KEY[name].split())) for name, p in POLICIES.items()}}, open(root / "data" / "topics.json", "w", encoding="utf-8"), indent=1)