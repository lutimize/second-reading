"""Which clause the letter names. The numbers are read against the clause numbers of the policy that is loaded, so the way a policy
numbers its clauses does not have to be guessed: 4.2.11, Part II(b), Article 9(2)(c), Exclusion E-14, § 12(a)(ii), "Schedule 2, para 4".
A number that looks like a clause but is not in the policy is still found, so that the page can say "not in your policy".
A number of a law, a regulation or the Ombudsman rules is not a clause of the policy."""
import re

from .rules import DATE

CITING = "clause|cl|sub-?clause"  # a letter puts these in front of any number
NAMING = "section|sec|sect|sub-?section|article|art|exclusion|excl|condition|cond|para|paragraph"  # these are often part of the number itself
OTHER = "part|schedule|benefit|code|rule|item"  # counted only when the policy numbers its own clauses with the word: "Part A of the claim form" is no clause
NO = r"(?:(?i:no|nos|number)\b\.?\s*|#\s*)?"
SUB = r"(?:\s?\((?:[A-Za-z]{1,4}|\d{1,2})\))"  # (b), (iii), (2)
NUMBER = rf"(?:(?:[A-Za-z]{{1,5}}[.\-]?)?\d+[A-Za-z]?(?:[.\-](?:\d+[A-Za-z]?|[A-Za-z]\b))*{SUB}*|(?=[IVX]{{2,}}\b)X{{0,3}}(?:IX|IV|V?I{{0,3}})\b{SUB}*|[A-Z]{SUB}+)"  # what follows "clause" when the policy is not known
BEFORE, AFTER = r"(?<![\w§])(?<!\d[./\-])", rf"(?!\w)(?![./\-]\d)(?!{SUB})"  # not a piece of a longer number, of a date or of a sub-item that the policy does not have
LAW_AFTER = r"\s*,?\s*(?i:of)\s+(?i:the\s+)?(?:(?!Policy\b|Policies\b)(?:[A-Z(][\w'\u2019&().-]*|of|and|for|on)\s+)*(?:Act|Rules|Regulations?|Ordinance|Circular|Guidelines)\b"  # "of the Insurance Ombudsman Rules"
LAW_BEFORE = r"\b(?:Act|Rules|Regulations?|Ordinance|Circular|Guidelines)\b[,\s]*(?:\d{4})?[,\s(]*$"
ELSEWHERE = r"\s*(?i:above|below|overleaf|of this (?:letter|notice|memorandum|communication|statement)|of the (?:claim |proposal )?form|of the bill)\b"  # "para 3 above" points into the letter
AMOUNT = r"\s*(?i:%|per ?cent|days?|weeks?|months?|years?|hours?|hrs|times|rupees|lakhs?|crores?|beds?)\b"  # "the same condition 3 years ago"
lead = lambda words: rf"(?i)^(?:(?:{words})s?\b\.?\s*)+(?=\S)"
parts = lambda s: len(re.findall(r"[A-Za-z]+|\d+", s))

def key(s: str, loose: bool = False) -> str:
    """One spelling for every way of writing the same number: case, spaces, kind of bracket, "clause" or "no." in front, "of the policy" behind.
    loose: also without the word the number is called by, so "Section II(b)" in a letter can be "Part II(b)" of the policy."""
    s = re.sub(r"(?i)\s+of (?:the|your|this|said) policy\b.*$", "", s.strip())
    s = re.sub(lead(f"{CITING}|no|nos|number"), "", s)
    if loose: s = re.sub(lead(f"{CITING}|{NAMING}|{OTHER}|no|nos|number") + r"|^[§#]\s*(?=\S)", "", s)
    return re.sub(r"\s+", "", s.translate(str.maketrans("[]{}", "()()"))).strip(".,:;").casefold()

def in_policy(cited: str, clauses) -> str | None:
    """The clause of the policy that the letter's words name: the same number, or the one clause with that number under another word. Never a near miss: 4.1 is not 4.11."""
    exact = [c for c in clauses if key(c) == key(cited)]
    loose = [c for c in clauses if key(c, True) == key(cited, True)]
    return exact[0] if exact else loose[0] if len(loose) == 1 else None

def written(cid: str, any_number: bool = False) -> str:
    """A clause number of the policy as a letter may write it: any case, spaces or none at a bracket. any_number: the same build with other numbers and letters, for a clause that the policy does not have."""
    out = []
    for p in re.findall(r"[A-Za-z]+|\d+|\s+|.", cid):
        if p.isspace(): out.append(r"\s*")
        elif p.isdigit(): out.append(r"\d+" if any_number else p)
        elif p.isalpha() and any_number and (len(p) == 1 or re.fullmatch(r"(?i)[ivxlc]+", p)): out.append("[A-Za-z]" if len(p) == 1 else "[IVXLCivxlc]{1,6}")
        elif p in "([{": out.append(r"\s*[(\[]\s*")
        elif p in ")]}": out.append(r"\s*[)\]]")
        elif p == ",": out.append(r"\s*,\s*")
        else: out.append(re.escape(p))
    return "(?i:" + "".join(out) + ")"

def find(text: str, ids=()) -> list[str]:
    """Every clause number the letter names, word for word, in the order of the letter. ids: the clause numbers of the policy."""
    blank = re.sub(DATE, lambda m: " " * len(m[0]), text)  # a date is not a clause number
    own = {m[0].lower() for c in ids if (m := re.match(r"[A-Za-z]{3,}(?=[ .])", c)) and not re.fullmatch(r"(?i)[ivxlc]+", m[0])}  # the words this policy numbers its clauses with
    word = rf"(?:(?i:\b(?:{'|'.join([CITING, NAMING, *map(re.escape, sorted(own))])})s?\b\.?)|§)\s*{NO}:?\s*"
    spans = []
    def take(s, e, named):
        """named: the number carries its own word ("Part II(b)") and needs no "clause" in front. So does a number of three parts or more, or one followed by "of the policy". "4.1" alone can be an amount."""
        led = re.search(word + "$", blank[:s])
        if led and not named: s = led.start()
        elif not (named or parts(blank[s:e]) >= 3 or re.match(r"\s+(?i:of\s+(?:the|your|this|said)\s+polic)", blank[e:])): return
        spans.append((s, e))
    for cid in ids:
        named = bool(re.match(r"[A-Za-z]{3,}[ .]|§", cid))
        bare = re.sub(lead(f"{CITING}|{NAMING}|{OTHER}|no|nos|number") + r"|^[§#]\s*(?=\S)", "", cid)
        for form, has_word in [(cid, named)] + [(bare, False)] * (bare != cid):
            for any_number in (False, True):
                if any_number and not (has_word or parts(form) >= 3): continue  # "4.1" with other digits is any decimal number
                for m in re.finditer(BEFORE + written(form, any_number) + AFTER, blank): take(m.start(), m.end(), has_word)
    spans += [m.span() for m in re.finditer(BEFORE + word + NUMBER + AFTER, blank)]
    kept = []
    for s, e in sorted(set(spans), key=lambda x: (x[0] - x[1], x[0])):  # the longest reading of a place wins: "Schedule 2, para 4", not "para 4"
        if all(e <= a or s >= b for a, b in kept): kept.append((s, e))
    out = []
    for s, e in sorted(kept):
        if re.match(LAW_AFTER, blank[e:]) or re.search(LAW_BEFORE, blank[:s].split("\n")[-1]) or re.match(ELSEWHERE, blank[e:]): continue
        if re.search(r"(?<![\w.(\-])\d+(?:\.\d+)?$", blank[s:e]) and re.match(AMOUNT, blank[e:]): continue
        out.append(text[s:e])
    return list(dict.fromkeys(out))
