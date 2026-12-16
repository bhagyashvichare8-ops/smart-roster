"""Check a whole month.   Usage:  py check_month.py 2027 1"""
import sys
from roster.rules import load
from roster.validator import validate, summary

year = int(sys.argv[1]) if len(sys.argv) > 1 else 2027
month = int(sys.argv[2]) if len(sys.argv) > 2 else 1

data = load()
issues = validate(data, year, month)
for i in issues:
    print(f"[{i['severity'].upper()}] {i['message']}")

s = summary(issues)
print(f"\n{s['errors']} errors, {s['warnings']} warnings -> "
      f"{'OK to publish' if s['publishable'] else 'NOT ready to publish'}")