"""Dates come from here, never from a model.

Insurance Ombudsman Rules, 2017 (as amended to 09.11.2023), rule 14(3):
 (a) write to the insurer first; go on when it rejects, when it does not reply within one month, or when the reply does not satisfy.
 (b) complain within one year after the insurer's rejection of that representation is received, after its unsatisfactory decision is received,
     or after one month from sending the representation when there is no reply.
The Ombudsman's own Procedure page counts the year from the rejection of the CLAIM, which is earlier. The safe date uses that earlier reading.
"""
import calendar
import re
from datetime import date, timedelta

VERSION = {"country": "India", "source": "Insurance Ombudsman Rules 2017, rule 14(3); cioins.co.in/Procedure", "read_on": "2026-12-14", "reviewer": None}
DATE = r"\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{1,2}(?:st|nd|rd|th)? [A-Z][a-z]+,? \d{4}|[A-Z][a-z]+ \d{1,2},? \d{4}"  # what the code takes for a date; read_date says which day, or None
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}

def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))

def read_date(text: str) -> date | None:
    """Indian order, day first. None when it is not a real date. Never a guess."""
    t = text.strip()
    if m := re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", t): day, month, year = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+),? (\d{4})", t): day, month, year = int(m[1]), MONTHS.get(m[2].lower(), 0), int(m[3])
    elif m := re.fullmatch(r"([A-Za-z]+) (\d{1,2}),? (\d{4})", t): day, month, year = int(m[2]), MONTHS.get(m[1].lower(), 0), int(m[3])
    else: return None
    try: return date(year, month, day)
    except ValueError: return None

def safe_date(refused: date) -> date:
    """Last safe day to be at the Ombudsman: one year from the refusal letter, one day early."""
    return add_months(refused, 12) - timedelta(days=1)

def rule_date(sent: date, reply: date | None) -> date:
    """Last day under rule 14(3)(b), once the person has written to the insurer."""
    return add_months(reply or add_months(sent, 1), 12) - timedelta(days=1)

def may_go_from(sent: date, reply: date | None) -> date:
    return reply or add_months(sent, 1) + timedelta(days=1)