"""Generates data/seed.json (36 employees, 25 brands, 5 pods).
Re-run any time:  py make_seed.py
Weekdays use Python's convention: Monday=0 ... Sunday=6
"""
import json
import random

random.seed(7)

FIRST = ["Aarav", "Priya", "Rohan", "Sneha", "Karan", "Neha", "Vikram", "Anjali", "Rahul", "Pooja",
         "Amit", "Divya", "Sanjay", "Meera", "Nikhil", "Kavya", "Arjun", "Isha", "Manish", "Tanvi",
         "Yash", "Riya", "Deepak", "Shruti", "Varun", "Nisha", "Akash", "Swati", "Harsh", "Komal",
         "Siddharth", "Payal", "Mohit", "Ritu", "Tushar", "Aditi", "Nitin", "Sonal", "Jay"]
LAST = ["Sharma", "Patil", "Iyer", "Khan", "Desai", "Nair", "Gupta", "Joshi", "Shaikh", "Mehta", "Rao", "Kulkarni"]

BRANDS = ["Veda Naturals", "UrbanNest", "Bloom & Co", "TrailMate", "PureRoots", "Kiddo Kart", "Zenfit",
          "SilkSutra", "BrewBox", "PetPals", "GadgetGully", "Ayuraa", "Stitch & Story", "Nutrify",
          "Glowberry", "DesiDen", "FreshCrate", "LuxeLoom", "Spicery", "HomeHaven", "SnapGear",
          "Mintly", "Cuddle Cove", "Harvest Hub", "Wanderly"]

PODS = ["Pod Alpha", "Pod Beta", "Pod Gamma", "Pod Delta", "Pod Epsilon"]
ALL_PROCS = ["CS", "ACC", "RET", "NDR"]

# ---- employees -------------------------------------------------------------
employees = []
for i in range(39):
    pod_idx = i % 5
    employees.append({
        "id": f"E{i+1:02d}",
        "name": f"{FIRST[i]} {LAST[i % len(LAST)]}",
        "pod": f"P{pod_idx+1}",
        "preferred_off": random.choice([None, None, 5, 6, 0, 1, 2, 3, 4]),
        "skills": [],
    })

pods = [{"id": f"P{i+1}", "name": PODS[i], "lead": f"E{i+1:02d}"} for i in range(5)]

brands = [{"id": f"B{i+1:02d}", "name": BRANDS[i]} for i in range(25)]
processes, assignments = [], []


def add_process(brand_id, name, calendar, min_staff=1, weekday_min=None):
    pid = f"{brand_id}-{name}"
    processes.append({"id": pid, "brand": brand_id, "name": name, "calendar": calendar,
                      "min_staff": min_staff, "weekday_min": weekday_min or {}})
    return pid


def assign(emp_idx, pid):
    assignments.append({"employee": employees[emp_idx]["id"], "process": pid})


# ---- 20 single-owner brands (one employee handles every process) ----------
for b in range(20):
    bid = brands[b]["id"]
    procs = ["CS"] + random.sample(["ACC", "RET", "NDR"], random.choice([0, 1, 2]))
    for p in procs:
        if p == "CS":
            cal = random.choices(["365", "daily_except_holidays", "sun_holiday_off"], [0.15, 0.25, 0.6])[0]
        else:
            cal = random.choices(["daily_except_holidays", "sun_holiday_off"], [0.2, 0.8])[0]
        assign(b, add_process(bid, p, cal))

# ---- 5 multi-employee brands ----------------------------------------------
# B21: 3 people, one process each
assign(20, add_process("B21", "CS", "365"))
assign(21, add_process("B21", "ACC", "daily_except_holidays"))
assign(22, add_process("B21", "NDR", "sun_holiday_off"))
# B22: CS needs 2 people every day (shared by E24+E25), NDR has one owner
pid = add_process("B22", "CS", "365", min_staff=2)
assign(23, pid); assign(24, pid)
assign(25, add_process("B22", "NDR", "daily_except_holidays"))
# B23: two people share CS (min 1); one also does ACC
pid = add_process("B23", "CS", "365")
assign(26, pid); assign(27, pid)
assign(27, add_process("B23", "ACC", "sun_holiday_off"))
# B24: Saturdays need 2 people on ACC; one person does RET and ACC (overlap)
assign(28, add_process("B24", "CS", "daily_except_holidays"))
assign(29, add_process("B24", "RET", "365"))
pid = add_process("B24", "ACC", "daily_except_holidays", weekday_min={"5": 2})
assign(29, pid); assign(30, pid)
# B25: CS owner, NDR shared with CS owner
assign(30 + 1, add_process("B25", "CS", "365"))
pid = add_process("B25", "NDR", "sun_holiday_off")
assign(31, pid); assign(32, pid)

# ---- 3 floaters: no fixed brand, usable as backup for any process ----------
for e in range(33, 39):
    employees[e]["skills"] = list(ALL_PROCS)

proc_by_id = {p["id"]: p for p in processes}
for a in assignments:
    emp = next(e for e in employees if e["id"] == a["employee"])
    name = proc_by_id[a["process"]]["name"]
    if name not in emp["skills"]:
        emp["skills"].append(name)

holidays = [
    {"date": "2026-12-25", "name": "Christmas"},
    {"date": "2027-01-01", "name": "New Year's Day"},
    {"date": "2027-01-14", "name": "Makar Sankranti"},
    {"date": "2027-01-26", "name": "Republic Day"},
]

leaves = [
    {"employee": "E24", "date": "2027-01-18", "type": "leave"},
    {"employee": "E24", "date": "2027-01-19", "type": "leave"},
    {"employee": "E28", "date": "2027-01-06", "type": "leave"},
    {"employee": "E34", "date": "2027-01-20", "type": "leave"},
    {"employee": "E34", "date": "2027-01-21", "type": "leave"},
    {"employee": "E28", "date": "2027-01-10", "type": "comp_off"},
]

data = {
    "meta": {"calendar_types": ["365", "daily_except_holidays", "sun_holiday_off"],
             "weekday_note": "Monday=0 ... Sunday=6"},
    "pods": pods, "employees": employees, "brands": brands, "processes": processes,
    "assignments": assignments, "holidays": holidays, "leaves": leaves,
}

with open("data/seed.json", "w") as f:
    json.dump(data, f, indent=2)

print(f"{len(employees)} employees, {len(brands)} brands, {len(processes)} processes, "
      f"{len(assignments)} assignments written to data/seed.json")