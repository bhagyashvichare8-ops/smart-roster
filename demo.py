import sys
from datetime import date
from roster.rules import load, coverage

data = load()
brand_id = sys.argv[1] if len(sys.argv) > 1 else "B21"
day = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2027, 1, 3)

brand = next(b for b in data["brands"] if b["id"] == brand_id)
print(f"{brand['name']} ({brand_id}) on {day} ({day.strftime('%A')})")
for p in (p for p in data["processes"] if p["brand"] == brand_id):
    c = coverage(data, p, day)
    print(f"  {p['name']:4} calendar={p['calendar']:22} required={c['required']} "
          f"working={c['working']} unavailable={c['unavailable']} -> {c['status']}")