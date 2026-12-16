"""Validator: scans a whole month and lists every problem with a reason.

Severity:
  error   = a MANDATORY rule is broken (client coverage). Must be fixed.
  warning = a PREFERENCE is not met (e.g. preferred weekly off). Nice to fix.
"""
from roster.rules import (month_days, holiday_dates, leave_map, coverage)

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _name(data, emp_id):
    return next(e["name"] for e in data["employees"] if e["id"] == emp_id)


def _why(data, unavailable):
    """Turn {'E24': 'leave'} into 'Riya Patil (leave)'."""
    labels = {"leave": "on leave", "comp_off": "on comp-off", "weekly_off": "on weekly off"}
    return ", ".join(f"{_name(data, e)} ({labels.get(r, r)})" for e, r in unavailable.items())


def validate(data, year, month, weekly_offs=None, relief=None):
    issues = []
    brand_name = {b["id"]: b["name"] for b in data["brands"]}

    # ---- Rule 1 (mandatory): every required process-day must be covered ----
    for day in month_days(year, month):
        for p in data["processes"]:
            c = coverage(data, p, day, weekly_offs, relief)
            if c["status"] != "GAP":
                continue
            who = _why(data, c["unavailable"])
            if not c["working"]:
                code, text = "NO_COVERAGE", "nobody is available"
            else:
                code, text = "UNDERSTAFFED", f"only {len(c['working'])} of {c['required']} needed"
            issues.append({
                "severity": "error", "code": code, "date": day,
                "brand": p["brand"], "process": p["id"],
                "message": (f"{brand_name[p['brand']]} {p['name']} on {day:%d %b} "
                            f"({WEEKDAYS[day.weekday()][:3]}): {text}. "
                            f"Unavailable: {who or 'no one assigned'}."),
            })

    # ---- Rule 2 (preference): weekly off on the preferred weekday ----------
    if weekly_offs:
        for e in data["employees"]:
            pref = e.get("preferred_off")
            offs = weekly_offs.get(e["id"], set())
            if pref is None or not offs:
                continue
            missed = [d for d in sorted(offs) if d.weekday() != pref]
            if missed:
                issues.append({
                    "severity": "warning", "code": "PREFERENCE", "date": missed[0],
                    "brand": None, "process": None,
                    "message": (f"{e['name']} prefers {WEEKDAYS[pref]} off, but {len(missed)} "
                                f"weekly off(s) fall on other days."),
                })

    issues.sort(key=lambda i: (i["severity"] != "error", i["date"]))
    return issues


def summary(issues):
    errors = sum(1 for i in issues if i["severity"] == "error")
    return {"errors": errors, "warnings": len(issues) - errors,
            "publishable": errors == 0}