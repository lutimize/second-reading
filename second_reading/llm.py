"""A small open model on the same computer (llama.cpp server). No letter leaves the machine."""
import json
import os
import urllib.request

URL = os.environ.get("SECOND_READING_LLM", "http://127.0.0.1:8096")

def ask(system: str, user: str, schema: dict, max_tokens: int = 400) -> dict:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "temperature": 0, "seed": 1, "max_tokens": max_tokens, "cache_prompt": True,
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}}
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    try: return json.loads(text)
    except json.JSONDecodeError: return {}