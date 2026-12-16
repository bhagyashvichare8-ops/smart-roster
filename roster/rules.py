"""Calendar + coverage rules.

Key idea: separate WHEN a process needs coverage (the operating calendar)
from WHO is available (employee schedule). Everything else builds on this.
"""
import calendar as pycal
import json
from datetime import date, timedelta
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "seed.json"


def load(path=DATA_FILE):
    with open(path) as f:
        return json.load(f)


def month_days(year, month):
    return [date(year, month, d) for d in range(1, pycal.monthrange(year, month)[1] + 1)]


def holiday_dates(data):
    return {date.fromisoformat(h["date"]) for h in data["holidays"]}


# ---- 1. Operating calendar: does this process need coverage on this day? ---
def needs_coverage(process, day, holidays):
    cal = process["calendar"]
    if cal == "365":                      # every day incl. Sundays and holidays
        return True
    if cal == "daily_except_holidays":    # Sundays are working days
        return day not in holidays
    if cal == "sun_holiday_off":          # closed on Sundays and public holidays
        return day.weekday() != 6 and day not in holidays
    raise ValueError(f"Unknown calendar type: {cal}")


def required_staff(process, day, holidays):
    """How many people must work this process on this day (0 if closed)."""
    if not needs_coverage(process, day, holidays):
        return 0
    base = process.get("min_staff", 1)
    override = process.get("weekday_min", {}).get(str(day.weekday()), 0)
    return max(base, override)


# ---- 2. Employee side: who is unavailable? --------------------------------
def leave_map(data):
    """{employee_id: {date: 'leave' | 'comp_off'}}"""
    out = {}
    for l in data["leaves"]:
        out.setdefault(l["employee"], {})[date.fromisoformat(l["date"])] = l["type"]
    return out


def assigned_employees(data, process_id):
    return [a["employee"] for a in data["assignments"] if a["process"] == process_id]


def is_available(emp_id, day, leaves, weekly_offs=None):
    """Not on leave/comp-off and not on a weekly off (once offs are planned)."""
    if day in leaves.get(emp_id, {}):
        return False
    if weekly_offs and day in weekly_offs.get(emp_id, set()):
        return False
    return True


# ---- 3. Coverage: put the two sides together -------------------------------
def coverage(data, process, day, weekly_offs=None, relief=None):
    """relief = {(process_id, date): [backup employee ids]} (set by the generator)."""
    holidays = holiday_dates(data)
    leaves = leave_map(data)
    required = required_staff(process, day, holidays)
    assigned = assigned_employees(data, process["id"])
    working = [e for e in assigned if is_available(e, day, leaves, weekly_offs)]
    unavailable = {e: leaves.get(e, {}).get(day, "weekly_off")
                   for e in assigned if e not in working}
    backups = list((relief or {}).get((process["id"], day), []))
    working = working + backups
    return {
        "process": process["id"], "date": day, "required": required,
        "working": working, "backups": backups, "unavailable": unavailable,
        "gap": max(0, required - len(working)),
        "status": "closed" if required == 0 else ("OK" if len(working) >= required else "GAP"),
    }
