"""Change demo: someone books leave AFTER the roster was generated.
Usage:  py change_demo.py E01 2027-01-12 2027-01-13
"""
import sys
from collections import defaultdict
from datetime import date
from roster.rules import load
from roster.generator import generate
from roster.validator import validate, summary
from roster.changes import add_leave, clean_relief, suggest_backups, apply_backup

emp_id = sys.argv[1] if len(sys.argv) > 1 else "E01"
start = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2027, 1, 12)
end = date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else date(2027, 1, 13)
Y, M = start.year, start.month

data = load()
offs, relief = generate(data, Y, M)
name = next(e["name"] for e in data["employees"] if e["id"] == emp_id)

print("STEP 1 - Published roster")
s = summary(validate(data, Y, M, offs, relief))
print(f"  {s['errors']} errors, {s['warnings']} warnings\n")

print(f"STEP 2 - {name} ({emp_id}) requests leave {start:%d %b} to {end:%d %b}")
new_data = add_leave(data, emp_id, start, end)
relief2 = clean_relief(new_data, offs, relief)
issues = [i for i in validate(new_data, Y, M, offs, relief2) if i["severity"] == "error"]
print(f"  Roster NOT rebuilt - re-checked: {len(issues)} new coverage problem(s)\n")
for i in issues:
    print("  [ERROR]", i["message"])

print("\nSTEP 3 - Suggested backups (best first)")
procs = {p["id"]: p for p in new_data["processes"]}
groups = defaultdict(list)
for i in issues:
    groups[(i["brand"], i["date"])].append(procs[i["process"]])

for (brand, day), plist in groups.items():
    names = ", ".join(p["name"] for p in plist)
    print(f"  {brand} on {day:%d %b} ({names})")
    ranked = None
    for p in plist:                       # one person must be able to cover ALL of them
        c = {x["emp"]: x for x in suggest_backups(new_data, p, day, offs, relief2)}
        ranked = c if ranked is None else {k: v for k, v in ranked.items() if k in c}
    best = sorted(ranked.values(), key=lambda c: (c["tier"], not c["same_pod"], c["emp"]))
    for c in best[:3]:
        print(f"     - {c['name']} ({c['emp']}): {c['why']}")
    if best:
        for p in plist:
            apply_backup(relief2, p["id"], day, best[0]["emp"])
        print(f"     -> booked {best[0]['name']}")
    else:
        print("     -> NO backup available: manager must decide (swap an off or add staff)")

print("\nSTEP 4 - Re-check after fixes")
s = summary(validate(new_data, Y, M, offs, relief2))
print(f"  {s['errors']} errors, {s['warnings']} warnings -> "
      f"{'OK to publish' if s['publishable'] else 'NOT ready to publish'}")