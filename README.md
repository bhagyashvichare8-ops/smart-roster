# Smart Roster Management System

A rule-based monthly roster planner for a team of 39 employees across 25 brands and 5 pods. It generates weekly offs, checks client coverage, explains every problem in plain English, and suggests backups when a leave arrives after the roster is made.

Live app: https://smart-roster-bhagyash.streamlit.app
Built with Python, Streamlit and pandas. Built with AI assistance (Claude), and I can explain every part of it.

## Run locally

    pip install -r requirements.txt
    py make_seed.py
    py -m streamlit run app.py

Other scripts: run_month.py (generate and validate a month), change_demo.py (leave added after publishing), check_month.py (validate with leaves only).

## Project structure

- data/seed.json: sample data (employees, brands, processes, assignments, holidays, leaves)
- roster/rules.py: operating calendars and coverage calculation
- roster/generator.py: weekly-off generator and backup booking
- roster/validator.py: finds coverage gaps and preference misses
- roster/changes.py: add leave, rank backups, apply a fix
- app.py: Streamlit screens

## Assumptions

- A week runs Monday to Sunday. Every employee gets one weekly off in each week that has at least 4 days in the month. Shorter edge weeks get none.
- A comp-off in a week counts as that week's off. Planned leave does not.
- Three calendar types: 365 (every day), daily except holidays (Sundays work), and Sundays and holidays off.
- Each process has a minimum staff count, with optional weekday overrides (for example 2 people on Saturdays).
- Backup staff form a pool of 6 employees with no fixed brand. One backup can cover a whole brand for a day.
- No shifts or time-of-day slots. Availability is per day.
- On Streamlit Cloud, edits live in the session and reset on refresh. Data is not saved to a database.
- All names, brands and holidays are fictional.

## Tell us how you think

### 1. How did you model employees, brands, processes, pods and their relationships?

Plain JSON tables. A pod has a lead (an employee). An employee belongs to one pod and has a skills list and an optional preferred weekly-off weekday. A brand is just a name. The important object is the process: it belongs to a brand and has a calendar type, a minimum staff count and optional weekday overrides. An assignment links an employee to a process, so the employee-to-brand link is derived through processes. This lets one employee hold several processes, several employees share one process, and anyone work across brands, with no code changes. Employees with no assignments form the backup pool.

### 2. How does the system generate a roster and check that it satisfies the constraints?

The generator splits the month into weeks and gives each employee one off per week. Employees who are hardest to cover pick first. For each candidate day it adds a penalty: a very large one if the off would break client coverage, a small one if it is not the preferred day, and small ones to spread offs fairly across the company and pod. The lowest penalty wins. If an off cannot avoid a gap, a backup person is booked for that brand and day. The validator then checks every process on every day: required staff from the calendar rules versus people actually working. Anything short is reported with the brand, date, and who is unavailable and why.

### 3. How did you handle single-resource brands versus brands with several employees?

Both use the same model. A single-owner brand has one employee assigned to all its processes, so any day that employee is off is a gap by definition. That is what drives backup bookings. Multi-employee brands split processes or share them. For a shared process such as one needing 2 people, the system counts how many remain after one person is off, and only flags a gap if that falls below the minimum.

### 4. What happens when an employee manages all processes for a brand but is unavailable on a required day?

The validator reports every affected process on that day, naming the employee and the reason. The Changes tab then ranks possible backups in three tiers: a free backup-pool person, then an employee whose own brands are closed that day, then someone on a weekly off (which would need a comp-off). Same-pod people rank higher within a tier. The manager picks one and the roster is re-checked. If nobody is available, the tool says so and the gap stays visible.

### 5. How does the system handle conflicting requirements or insufficient staffing?

Client coverage is mandatory and shows as an error. Preferred weekly-off days are soft and show as warnings. When they conflict, coverage wins. The tool never hides a gap to make a roster look valid. A real finding while building it: with only 3 backup staff, the sample company could not cover 25 sole-owner brands (26 errors), so I increased the backup pool and the data now shows a realistic staffing level. An under-resourced company would see those errors and know it needs more staff.

### 6. What is automated and what stays with a human?

Automated: weekly-off placement, backup booking for gaps, validation, and ranked suggestions. Human: approving leave, choosing which backup to book, moving an off, editing the data, and deciding to publish. Rosters affect real people and client commitments, so the tool recommends and explains and a person decides.

### 7. If the company doubled its team and brands, what would you change?

Store data in a database (such as PostgreSQL) with proper indexes instead of a JSON file. Index assignments by process so coverage checks do not scan the full list. Generate per pod and in the background. Replace the greedy generator with a constraint solver (such as OR-Tools CP-SAT) to optimise fairness across the whole company. Add user roles for pod leads and the operations manager.

### 8. With one more week, what would you improve first?

Automated tests for the calendar and coverage rules, since everything depends on them. Then persistence with an audit log of changes, a pod lead to operations manager approval flow, limits on consecutive working days and fairer weekend rotation, a side-by-side comparison of alternative rosters, and notifications when a published roster changes.