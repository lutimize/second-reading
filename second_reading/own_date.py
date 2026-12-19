"""Which date is the letter's own. The safe date is counted from it, so a mistake here must never make the safe date later than the true last day.

A date is the letter's own only when the letter marks it: a label in front ("Date:", "Dated", "Letter issued on", "Sent:"), or the date
standing by itself, as in the head of a letter. When that place holds something that cannot be read, the page gives no date, whatever
other dates the letter has: an earlier decision or a doctor's opinion has a date too. A date that the letter marks as its own stands even when
a sentence names a later day, because the earlier of two days can only make the safe date earlier. A date inside a sentence is taken only
when nothing in the letter is marked, no part of the letter is said to be unreadable, the model points at it, no past event in the letter is later,
and it is not in the reason sentence."""
import re

from . import rules
from .rules import DATE

UNREAD = r"[\[(<]\s*(?i:illegible|unreadable|not (?:legible|readable|clear)|unclear|smudged|blurred|faded|torn|cut off|missing)\s*[\])>]"  # how a person who types a letter in marks what cannot be read
DAYS = "monday tuesday wednesday thursday friday saturday sunday mon tue tues wed thu thur thurs fri sat sun"
OWN = set(f"date dated dt dtd of the this on at letter notice memo memorandum communication statement sheet mail email e message msg sms decision repudiation rejection denial issue issued issuance sent generated printed print written dispatch dispatched despatch despatched posted time timestamp and is was {DAYS}".split())  # words that name the letter itself, or its sending
MARK = set("date dated dt dtd issued sent generated printed written dispatched despatched posted timestamp".split())  # one of these must be there: "Decision:" alone is no date label
EVENT = r"(?i)admi(?:ssion|tted)|discharg|hospitali[sz]|treat(?:ment|ed)|stay|birth|\bdo[abd]\b|recei[pv]|regist|submi|intimat|lodged|inception|commenc|expir|renew|valid|diagnos|symptom|operat|surger|consult|opinion|earlier|previous|\byour\b|\bour\b|\bfrom\b|\bto\b|between"
LATER = r"(?i)\b(?:before|by|until|till|within|latest|due|next|expir\w*|valid\w*|renew\w*)\W*(?:\w+\W+){0,2}$"
DOUBT = r"(?i:illegible|unreadable|not (?:legible|readable|clear|visible)|smudge|blurr|faded|\btorn\b|cut off)|[?_#*\u2588]{2}\s*[./-]|[./-]\s*[?_#*\u2588]{2}|[?_#*\u2588]+ (?:of )?[A-Z][a-z]{2,8},? \d{4}"  # the letter says somewhere, in any words, that a part cannot be read, or shows a gap where a date would be: "[date not legible]", "__/__/2026", "1_ March 2026"
CELL = r"\s*\|\s*|\t+| {3,}"  # the bar of a table, a tab, or the wide gap of a form
TIME = r"^[\s,]*(?:at\s+)?\d{1,2}[:.]\d{2}(?::\d{2})?\s*(?i:hrs?|hours|am|pm|ist)?"
words = lambda s: re.findall(r"[a-z]+", s.lower())
names_it = lambda s: bool(words(s)) and set(words(s)) <= OWN and bool(set(words(s)) & MARK)
other = lambda s: "later" if re.search(LATER, s + " ") else "event" if re.search(EVENT, s) else None

def standing(text: str, s: int, e: int) -> str:
    """How the letter presents what stands at text[s:e]: "own" (a label says it is the date of the letter), "alone" (by itself, no label, not in a sentence),
    "event" or "later" (the words before it name something else), "cell" (in a table, under a label that says nothing), or "plain" (inside a sentence, with nothing to tell)."""
    a = text.rfind("\n", 0, s) + 1
    line = text[a:text.find("\n", e) if "\n" in text[e:] else len(text)]
    cuts = [0] + [x for m in re.finditer(CELL, line) for x in m.span()] + [len(line)]
    cells = [line[cuts[i]:cuts[i + 1]] for i in range(0, len(cuts), 2) if line[cuts[i]:cuts[i + 1]].strip()]
    n = sum(cuts[i + 1] <= s - a for i in range(0, len(cuts), 2) if line[cuts[i]:cuts[i + 1]].strip())  # the cell it stands in
    before = line[max(c for c in cuts[::2] if c <= s - a):s - a]  # what the cell has before it
    front = re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", re.split(r"(?<=[.!?]) +|;", before)[-1])  # of that, the sentence it stands in
    back = re.split(r"(?<=[.!?])(?: |$)|;", line[e - a:min(c for c in cuts[1::2] if c >= e - a)])[0]
    bare = lambda v: not re.search(r"\d|:\s*\S", v)  # a label and nothing else
    if names_it(front): return "own"
    if words(before):
        if not (n == 0 and len(words(before)) <= 3 and before.rstrip().endswith(",") and bare(before)): return words(front) and other(front[-60:]) or "plain"  # a place may stand in front: "Pune, 9 June 2025"
    elif n and bare(cells[n - 1]): return "own" if names_it(cells[n - 1]) else other(cells[n - 1]) or "cell"  # the cell before is the label of this date
    elif not n:  # a form may put the label on the line above
        above = next((x for x in reversed(text[:a].split("\n")) if x.strip()), "")
        if len(words(above)) <= 5 and bare(above) and (names_it(above) or other(above)): return "own" if names_it(above) else other(above)
    rest = re.sub(TIME, "", back)
    if words(rest) and not (len(words(rest)) <= 3 and rest.lstrip().startswith(",") and bare(rest)): return other(rest) and "event" or "plain"  # a sentence goes on after it; a place may follow: "9 June 2025, Pune"
    if "|" in line and (n or line.lstrip().startswith("|")): return "cell"
    if cells[n + 1:] and other(cells[n + 1]): return "event"
    if n and cells[n + 1:] or any(re.search(r"\d", c) for c in cells[n + 1:]) or any(re.search(DATE, c) for c in cells[:n]): return "cell"  # in the middle of a row, or in a row of figures or of dates
    return "alone"

SLOT = rf"(?m)(?:^|\||\t| {{3,}}|(?<=[.!?]) )[ \t]*((?:[A-Za-z&-]+\.?[ \t]*){{1,5}}?)[ \t]*:[ \t]*(?=([^\n|]*))|(?:^|\||\t| {{3,}})[ \t]*((?i:Letter\s+)?(?i:Dated|Dtd?\.?))[ \t]+(?=([^\n|]*))"

def unread(text: str) -> str | None:
    """A date label of the letter itself with no date behind it. "bad": something stands there that is no date ("Date: 2O/O5/2O26", "Dated at Mumbai").
    "empty": nothing, or a line to fill in ("Date: ________"), as on a slip that the reader is to sign."""
    found = set()
    for m in re.finditer(SLOT, text):
        label, value = (m[1], re.split(CELL, m[2].strip())[0] or next((x.strip() for x in text[m.end():].split("\n")[1:] if x.strip()), "")) if m[1] is not None else (m[3], m[4])
        value = re.sub(rf"^(?i:(?:{'|'.join(DAYS.split())})\b[\s,.]*)?", "", value.strip())
        got = re.match(DATE, value)
        if names_it(label) and not (got and rules.read_date(got[0])): found.add("empty" if m[1] is not None and not m[2].strip(" _.-\t") else "bad")
    return "bad" if "bad" in found else "empty" if found else None

def letter_date(text: str, chosen: str | None, dates: dict, reason: str | None = None) -> str | None:
    seen = [(m[0], rules.read_date(m[0]), standing(text, *m.span())) for m in re.finditer(f"{DATE}|{UNREAD}", text)]
    gap = unread(text)
    for rank in ("own", "alone", "plain"):
        days = {day: s for s, day, how in reversed(seen) if how == rank}
        if None in days or rank == "own" and (gap == "bad" or gap and not days): return None  # what stands in the place of the date cannot be read: no date, never another one
        if days and rank != "plain": return next(iter(days.values())) if len(days) == 1 else None  # two different dates marked as the letter's own: no date
    if re.search(DOUBT, text): return None  # nothing is marked as the letter's own date and a part of the letter cannot be read: a date from a sentence could stand in for the one that is lost
    past = [day for _, day, how in seen if day and how != "later"]
    fits = {s for s, day, how in seen if how == "plain" and day == max(past) and s not in (reason or "")}
    return dates.get(chosen) if dates.get(chosen) in fits else None
