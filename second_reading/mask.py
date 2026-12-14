"""Hides names and numbers before any model reads the text. The map stays with the caller."""
import re

NAME = r"[A-Z][a-z]+(?: [A-Z][a-z]+){1,2}"
PATTERNS = [("CLAIM", r"\bCLM\d+\b"), ("POLICY", r"\bP/\d+/\d+\b"), ("PHONE", r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)"), ("EMAIL", r"\S+@\S+\.\w+"), ("ID", r"(?<!\d)\d{4} \d{4} \d{4}(?!\d)"),
            ("NAME", rf"(?!Policyholder )(?:(?<=Dear )|(?<=To )|(?<=To,\n)|(?<=Policyholder )){NAME}"), ("NAME", rf"(?m)^{NAME}(?= \|)")]

def mask(text: str) -> tuple[str, dict]:
    found = {}
    for tag, pattern in PATTERNS:
        for value in dict.fromkeys(re.findall(pattern, text)):
            token = f"[{tag} {sum(k.startswith('[' + tag) for k in found) + 1}]"
            found[token] = value
            text = text.replace(value, token)
    return text, found