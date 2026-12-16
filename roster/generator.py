"""Weekly-off generator (rule based, no AI/optimiser).

1. Split the month into Monday-Sunday weeks; every employee gets ONE weekly off
   in each week that has at least 4 days in the month.
2. Most constrained employees (sole owners of long-running processes) pick first.
3. Each possible off day gets a penalty; the lowest wins:
     - breaks client coverage        -> huge (mandatory rule)
     - not the preferred weekday     -> small (soft preference)
     - many people already off then  -> small (fairness)
4. If an off cannot avoid a gap, a floater (backup person) covers that brand
   for the day. If no floater is free, the gap stays and the validator flags it.
"""
from collections import Counter, defaultdict
from roster.rules import (month_days, holiday_dates, leave_map,
                          required_staff, assigned_employees)

HARD, PREF, POD, ALL = 1000, 20, 4, 2


def _weeks(days):
    weeks, cur = [], []
    for d in days:
        if cur and d.weekday() == 0:
            weeks.append(cur)
            cur = []
        cur.append(d)
    if cur:
        weeks.append(cur)
    return weeks


def generate(data, year, month):
    days = month_days(year, month)
    holidays = holiday_dates(data)
    leaves = leave_map(data)
    emps = {e["id"]: e for e in data["employees"]}

    assign_map = {p["id"]: assigned_employees(data, p["id"]) for p in data["processes"]}
    emp_procs = defaultdict(list)
    for p in data["processes"]:
        for e in assign_map[p["id"]]:
            emp_procs[e].append(p)

    floaters = [e for e in emps if not emp_procs[e]]
    offs = {e: set() for e in emps}
    gap_demand, off_count, pod_count = Counter(), Counter(), Counter()

    def free(e, d):
        return d not in leaves.get(e, {}) and d not in offs[e]

    def shortages(e, d):
        """{brand: backups needed} if employee e is off on day d."""
        need = {}
        for p in emp_procs[e]:
            req = required_staff(p, d, holidays)
            if req == 0:
                continue
            others = [x for x in assign_map[p["id"]] if x != e and free(x, d)]
            if len(others) < req:
                need[p["brand"]] = max(need.get(p["brand"], 0), req - len(others))
        return need

    def penalty(e, d):
        need = shortages(e, d)
        pen = HARD * len(need)
        total = sum(need.values())
        if total:
            free_floaters = sum(1 for f in floaters if free(f, d))
            pen += 5000 if gap_demand[d] + total > free_floaters else 30 * gap_demand[d]
        pref = emps[e]["preferred_off"]
        if pref is not None and d.weekday() != pref:
            pen += PREF
        pen += POD * pod_count[(emps[e]["pod"], d)] + ALL * off_count[d]
        return pen, total

    def tightness(e):
        return sum(p["min_staff"] / len(assign_map[p["id"]]) + (0.5 if p["calendar"] == "365" else 0)
                   for p in emp_procs[e])

    order = sorted(emps, key=lambda e: (bool(emp_procs[e]), -tightness(e)))
    for e in order:
        for week in _weeks(days):
            if len(week) < 4:
                continue
            if any(leaves.get(e, {}).get(d) == "comp_off" for d in week):
                continue                          # a comp-off already is the off
            options = [d for d in week if d not in leaves.get(e, {})]
            if not options:
                continue
            best = min(options, key=lambda d: (penalty(e, d)[0], d))
            gap_demand[best] += penalty(e, best)[1]
            offs[e].add(best)
            off_count[best] += 1
            pod_count[(emps[e]["pod"], best)] += 1

    # ---- backups: a floater covers a whole brand for the day ---------------
    relief, load = {}, Counter()
    for d in days:
        used = {}                                    # floater -> brand today
        for b in data["brands"]:
            procs = [p for p in data["processes"] if p["brand"] == b["id"]]
            short = {}
            for p in procs:
                req = required_staff(p, d, holidays)
                have = sum(1 for x in assign_map[p["id"]] if free(x, d))
                if req > have:
                    short[p["id"]] = req - have
            for k in range(max(short.values(), default=0)):
                cands = [f for f in floaters if free(f, d) and f not in used]
                if not cands:
                    break
                f = min(cands, key=lambda f: (load[f], f))
                used[f] = b["id"]
                load[f] += 1
                for pid, n in short.items():
                    if n > k:
                        relief.setdefault((pid, d), []).append(f)
    return offs, relief
