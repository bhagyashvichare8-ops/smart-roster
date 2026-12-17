"""Handling changes AFTER a roster exists: new leave -> gaps -> backup suggestions.

The roster (weekly offs + backup bookings) is treated as already published.
We add the change, re-validate WITHOUT rebuilding, and help the manager fix it.
"""
import copy
from collections import defaultdict
from datetime import timedelta
from roster.rules import holiday_dates, leave_map, required_staff, assigned_employees


def add_leave(data, emp_id, start, end, kind="leave"):
    """Return a COPY of the data with extra leave days (original untouched)."""
    new = copy.deepcopy(data)
    d = start
    while d <= end:
        new["leaves"].append({"employee": emp_id, "date": d.isoformat(), "type": kind})
        d += timedelta(days=1)
    return new


def clean_relief(data, offs, relief):
    """Drop backup bookings for people who are now on leave / weekly off."""
    leaves = leave_map(data)
    out = {}
    for (pid, day), people in relief.items():
        ok = [f for f in people if day not in leaves.get(f, {}) and day not in offs.get(f, set())]
        if ok:
            out[(pid, day)] = ok
    return out


def suggest_backups(data, process, day, offs, relief):
    """Rank people who could cover process on day (best first).

    tier 1: backup-pool person who is free that day
    tier 2: employee with the skill whose own brands are closed that day
    tier 3: employee with the skill who is on a weekly off (needs a comp-off)
    Same pod as the process owner ranks higher within a tier.
    """
    holidays, leaves = holiday_dates(data), leave_map(data)
    emps = {e["id"]: e for e in data["employees"]}
    procs_of = defaultdict(list)
    for p in data["processes"]:
        for e in assigned_employees(data, p["id"]):
            procs_of[e].append(p)
    booked = {f for (pid, d), people in relief.items() if d == day for f in people}
    owners = assigned_employees(data, process["id"])
    owner_pods = {emps[o]["pod"] for o in owners}

    out = []
    for e in data["employees"]:
        eid = e["id"]
        if eid in owners or eid in booked or process["name"] not in e["skills"]:
            continue
        if day in leaves.get(eid, {}):
            continue
        mine = procs_of[eid]
        busy = any(required_staff(p, day, holidays) > 0 for p in mine)
        on_off = day in offs.get(eid, set())
        if not mine and not on_off:
            tier, why = 1, "backup pool, free that day"
        elif not busy and not on_off:
            tier, why = 2, "own brands are closed that day"
        elif on_off:
            tier, why = 3, "on weekly off - would need a comp-off"
        else:
            continue
        same_pod = e["pod"] in owner_pods
        out.append({"emp": eid, "name": e["name"], "tier": tier, "same_pod": same_pod,
                    "why": why + (", same pod" if same_pod else "")})
    out.sort(key=lambda c: (c["tier"], not c["same_pod"], c["emp"]))
    return out


def apply_backup(relief, process_id, day, emp_id):
    relief.setdefault((process_id, day), []).append(emp_id)