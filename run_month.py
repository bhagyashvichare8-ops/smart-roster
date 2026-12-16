"""Generate a roster for a month and validate it.   Usage:  py run_month.py 2027 1"""
import sys
from roster.rules import load
from roster.generator import generate
from roster.validator import validate, summary

year = int(sys.argv[1]) if len(sys.argv) > 1 else 2027
month = int(sys.argv[2]) if len(sys.argv) > 2 else 1

data = load()
offs, relief = generate(data, year, month)
issues = validate(data, year, month, offs, relief)

print(f"Weekly offs given: {sum(len(v) for v in offs.values())}")
print(f"Backup bookings (floaters covering a gap): {len(relief)}\n")
for i in issues:
    print(f"[{i['severity'].upper()}] {i['message']}")

s = summary(issues)
print(f"\n{s['errors']} errors, {s['warnings']} warnings -> "
      f"{'OK to publish' if s['publishable'] else 'NOT ready to publish'}")
