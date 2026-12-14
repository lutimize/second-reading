"""Is this text really in the letter? Used by the tests and the evaluation."""
import re

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')).strip(" \"'").lower()

def find(quote: str | None, source: str) -> bool:
    return bool(quote) and len(norm(quote)) >= 3 and norm(quote) in norm(source)
