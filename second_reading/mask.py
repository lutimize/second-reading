"""Hides names and numbers before any model reads the text. The map stays with the caller."""
import re

NAME = r"[A-Z][a-z]+(?: [A-Z][a-z]+){1,2}"
PATTERNS = [("CLAIM", r"\bCLM\d+\b"), ("POLICY", r"\bP/\d+/\d+\b"), ("PHONE", r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)"), ("EMAIL", r"\S+@\S+\.\w+"), ("ID", r"(?<!\d)\d{4} \d{4} \d{4}(?!\d)"),
            ("NAME", rf"(?!Policyholder )(?:(?<=Dear )|(?<=To )|(?<=To,\n)|(?<=Policyholder )){NAME}"), ("NAME", rf"(?m)^{NAME}(?= \|)")]

def mask(text: str, names: tuple = ()) -> tuple[str, dict]:
    """names: what the family typed in as the names on the letter. Patterns alone miss names in unusual places."""
    found = {}
    for n, value in enumerate(v for v in names if v in text):
        found[f"[PERSON {n + 1}]"] = value
        text = text.replace(value, f"[PERSON {n + 1}]")
    for tag, pattern in PATTERNS:
        for value in dict.fromkeys(re.findall(pattern, text)):
            token = f"[{tag} {sum(k.startswith('[' + tag) for k in found) + 1}]"
            found[token] = value
            text = text.replace(value, token)
    return text, found