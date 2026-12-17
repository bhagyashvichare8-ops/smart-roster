"""Smart Roster Management System - Streamlit app.   Run:  py -m streamlit run app.py"""
import calendar
import json
from datetime import date

import pandas as pd
import streamlit as st

from roster.rules import load, month_days, holiday_dates, leave_map, required_staff, coverage
from roster.generator import generate
from roster.validator import validate, summary
from roster.changes import add_leave, clean_relief, suggest_backups, apply_backup

st.set_page_config(page_title="Smart Roster", layout="wide")
S = st.session_state


def new_plan(year, month):
    S.offs, S.relief = generate(S.data, year, month)
    S.year, S.month = year, month


if "data" not in S:
    S.data = load()
    new_plan(2027, 1)

# ----------------------------------------------------------------- helpers
LEGEND = "W working | WO weekly off | L leave | CO comp-off | B backup duty | PH holiday | SO Sunday off | dot = backup pool, standby"
COL = {"W": "#d9f2d9", "WO": "#ffe9a8", "L": "#f7b3b3", "CO": "#ffd0a0",
       "B": "#b9d7ff", "PH": "#dddddd", "SO": "#dddddd"}


def paint(df, fn):
    return df.style.map(fn) if hasattr(df.style, "map") else df.style.applymap(fn)


def emp_name(eid):
    return next(e["name"] for e in S.data["employees"] if e["id"] == eid)


def brand_name(bid):
    return next(b["name"] for b in S.data["brands"] if b["id"] == bid)


def proc_label(p):
    return f"{brand_name(p['brand'])} - {p['name']}"


def day_labels(days):
    return [f"{d.day:02d} {d.strftime('%a')[:2]}" for d in days]


def roster_grid(emp_ids, days):
    hol, leaves = holiday_dates(S.data), leave_map(S.data)
    procs_of = {}
    for a in S.data["assignments"]:
        p = next(x for x in S.data["processes"] if x["id"] == a["process"])
        procs_of.setdefault(a["employee"], []).append(p)
    on_backup = {(f, d) for (pid, d), people in S.relief.items() for f in people}
    rows = {}
    for e in emp_ids:
        row = []
        for d in days:
            lv = leaves.get(e, {}).get(d)
            if lv == "leave":
                c = "L"
            elif lv == "comp_off":
                c = "CO"
            elif d in S.offs.get(e, set()):
                c = "WO"
            elif (e, d) in on_backup:
                c = "B"
            elif not procs_of.get(e):
                c = "·"
            elif any(required_staff(p, d, hol) > 0 for p in procs_of[e]):
                c = "W"
            else:
                c = "PH" if d in hol else "SO"
            row.append(c)
        rows[f"{emp_name(e)} ({e})"] = row
    return pd.DataFrame(rows, index=day_labels(days)).T


def show_grid(emp_ids, days):
    df = roster_grid(emp_ids, days)
    st.dataframe(paint(df, lambda v: f"background-color: {COL.get(v, '#f3f3f3')}; color: #111"),
                 width="stretch")
    return df


def coverage_grid(procs, days):
    rows = {}
    for p in procs:
        row = []
        for d in days:
            c = coverage(S.data, p, d, S.offs, S.relief)
            row.append("-" if c["required"] == 0 else f"{len(c['working'])}/{c['required']}")
        rows[proc_label(p)] = row
    df = pd.DataFrame(rows, index=day_labels(days)).T

    def color(v):
        if v == "-":
            return "background-color: #eeeeee; color: #777"
        have, need = v.split("/")
        ok = int(have) >= int(need)
        return f"background-color: {'#d9f2d9' if ok else '#f7b3b3'}; color: #111"
    st.dataframe(paint(df, color), width="stretch")


# ----------------------------------------------------------------- sidebar
st.sidebar.title("Smart Roster")
y = st.sidebar.number_input("Year", 2026, 2035, S.year)
m = st.sidebar.selectbox("Month", list(range(1, 13)), index=S.month - 1,
                         format_func=lambda x: calendar.month_name[x])
if st.sidebar.button("Generate roster", type="primary"):
    new_plan(int(y), int(m))
    st.rerun()
if st.sidebar.button("Reset sample data"):
    S.data = load()
    new_plan(int(y), int(m))
    st.rerun()
st.sidebar.caption(LEGEND)

days = month_days(S.year, S.month)
issues = validate(S.data, S.year, S.month, S.offs, S.relief)
sm = summary(issues)
st.title(f"Roster - {calendar.month_name[S.month]} {S.year}")
c1, c2, c3 = st.columns(3)
c1.metric("Coverage errors", sm["errors"])
c2.metric("Preference warnings", sm["warnings"])
c3.metric("Status", "Ready to publish" if sm["publishable"] else "Fix errors first")

emps = S.data["employees"]
tabs = st.tabs(["Company", "Pod", "Brand", "Process", "Employee", "Problems",
                "Changes & edits", "Data setup"])

# ----------------------------------------------------------------- views
with tabs[0]:
    pods = st.multiselect("Pods", [p["name"] for p in S.data["pods"]],
                          default=[p["name"] for p in S.data["pods"]])
    pod_ids = {p["id"] for p in S.data["pods"] if p["name"] in pods}
    df = show_grid([e["id"] for e in emps if e["pod"] in pod_ids], days)
    st.download_button("Download roster as CSV", df.to_csv().encode(), "roster.csv")
    st.subheader("Coverage by process (working / required)")
    coverage_grid(S.data["processes"], days)

with tabs[1]:
    pod = st.selectbox("Pod", S.data["pods"], format_func=lambda p: p["name"])
    st.write(f"Pod lead: {emp_name(pod['lead'])}")
    ids = [e["id"] for e in emps if e["pod"] == pod["id"]]
    show_grid(ids, days)
    mine = [p for p in S.data["processes"]
            if any(a["process"] == p["id"] and a["employee"] in ids for a in S.data["assignments"])]
    st.subheader("Coverage of this pod's processes")
    coverage_grid(mine, days)

with tabs[2]:
    b = st.selectbox("Brand", S.data["brands"], format_func=lambda b: b["name"])
    bp = [p for p in S.data["processes"] if p["brand"] == b["id"]]
    st.table(pd.DataFrame([{"Process": p["name"], "Calendar": p["calendar"],
                            "Min staff": p["min_staff"],
                            "Assigned": ", ".join(emp_name(a["employee"]) for a in S.data["assignments"]
                                                  if a["process"] == p["id"])} for p in bp]))
    ids = sorted({a["employee"] for a in S.data["assignments"] if a["process"] in {p["id"] for p in bp}})
    backups = sorted({f for (pid, d), people in S.relief.items()
                      if pid in {p["id"] for p in bp} for f in people})
    show_grid(ids + [f for f in backups if f not in ids], days)
    coverage_grid(bp, days)

with tabs[3]:
    p = st.selectbox("Process", S.data["processes"], format_func=proc_label)
    st.write(f"Calendar: {p['calendar']}, minimum staff: {p['min_staff']}, "
             f"weekday overrides: {p['weekday_min'] or 'none'}")
    ids = [a["employee"] for a in S.data["assignments"] if a["process"] == p["id"]]
    backups = sorted({f for (pid, d), people in S.relief.items() if pid == p["id"] for f in people})
    show_grid(ids + [f for f in backups if f not in ids], days)
    coverage_grid([p], days)

with tabs[4]:
    e = st.selectbox("Employee", emps, format_func=lambda e: f"{e['name']} ({e['id']})")
    pod = next(x for x in S.data["pods"] if x["id"] == e["pod"])
    mine = [proc_label(next(q for q in S.data["processes"] if q["id"] == a["process"]))
            for a in S.data["assignments"] if a["employee"] == e["id"]]
    st.write(f"Pod: {pod['name']} (lead {emp_name(pod['lead'])}) | "
             f"Works on: {', '.join(mine) or 'backup pool'}")
    df = show_grid([e["id"]], days)
    counts = df.iloc[0].value_counts()
    st.write(" | ".join(f"{k}: {v}" for k, v in counts.items()))

with tabs[5]:
    only_err = st.checkbox("Errors only", value=False)
    shown = [i for i in issues if i["severity"] == "error" or not only_err]
    if not shown:
        st.success("No problems found.")
    for i in shown:
        (st.error if i["severity"] == "error" else st.warning)(i["message"])

# ----------------------------------------------------------------- changes
with tabs[6]:
    st.subheader("1. Someone books leave after the roster was generated")
    ce, cs, cn = st.columns(3)
    who = ce.selectbox("Employee", emps, format_func=lambda e: f"{e['name']} ({e['id']})", key="lv_e")
    d1 = cs.date_input("From", days[10], key="lv_1")
    d2 = cn.date_input("To", days[11], key="lv_2")
    if st.button("Apply leave and re-check"):
        S.data = add_leave(S.data, who["id"], d1, d2)
        S.relief = clean_relief(S.data, S.offs, S.relief)
        st.rerun()

    st.subheader("2. Suggested fixes for current coverage errors")
    errs = [i for i in issues if i["severity"] == "error"]
    if not errs:
        st.success("Nothing to fix.")
    procs = {p["id"]: p for p in S.data["processes"]}
    groups = {}
    for i in errs:
        groups.setdefault((i["brand"], i["date"]), []).append(procs[i["process"]])
    for n, ((bid, day), plist) in enumerate(list(groups.items())[:15]):
        ranked = None
        for p in plist:
            c = {x["emp"]: x for x in suggest_backups(S.data, p, day, S.offs, S.relief)}
            ranked = c if ranked is None else {k: v for k, v in ranked.items() if k in c}
        best = sorted(ranked.values(), key=lambda c: (c["tier"], not c["same_pod"], c["emp"]))[:3]
        st.write(f"{brand_name(bid)} on {day:%d %b} - {', '.join(p['name'] for p in plist)}")
        if not best:
            st.warning("No backup available. Swap a weekly off or add staff.")
        for k, c in enumerate(best):
            if st.button(f"Book {c['name']} ({c['why']})", key=f"bk{n}_{k}"):
                for p in plist:
                    apply_backup(S.relief, p["id"], day, c["emp"])
                st.rerun()
    if len(groups) > 15:
        st.caption(f"{len(groups) - 15} more problem groups not shown.")

    st.subheader("3. Move a weekly off")
    me = st.selectbox("Employee", emps, format_func=lambda e: f"{e['name']} ({e['id']})", key="mv_e")
    cur = sorted(S.offs.get(me["id"], set()))
    if cur:
        a, b2 = st.columns(2)
        old = a.selectbox("Current off", cur, format_func=lambda d: d.strftime("%d %b %a"))
        new = b2.selectbox("Move to", days, index=0, format_func=lambda d: d.strftime("%d %b %a"))
        if st.button("Move weekly off and re-check"):
            S.offs[me["id"]].discard(old)
            S.offs[me["id"]].add(new)
            st.rerun()
    else:
        st.info("This employee has no weekly offs in this month.")

# ----------------------------------------------------------------- data setup
with tabs[7]:
    st.caption("Edit the data here - no code changes needed. Click Save, then Generate roster.")
    pods_df = st.data_editor(pd.DataFrame(S.data["pods"]), num_rows="dynamic", key="e_pods")
    brands_df = st.data_editor(pd.DataFrame(S.data["brands"]), num_rows="dynamic", key="e_brands")
    ed = pd.DataFrame(S.data["employees"])
    ed["skills"] = ed["skills"].apply(lambda s: ",".join(s))
    ed["preferred_off"] = ed["preferred_off"].astype("Int64")
    emp_df = st.data_editor(ed, num_rows="dynamic", key="e_emps")
    pdf = pd.DataFrame(S.data["processes"])
    pdf["weekday_min"] = pdf["weekday_min"].apply(json.dumps)
    proc_df = st.data_editor(pdf, num_rows="dynamic", key="e_procs",
                             column_config={"calendar": st.column_config.SelectboxColumn(
                                 options=["365", "daily_except_holidays", "sun_holiday_off"])})
    asg_df = st.data_editor(pd.DataFrame(S.data["assignments"]), num_rows="dynamic", key="e_asg")
    hol_df = st.data_editor(pd.DataFrame(S.data["holidays"]), num_rows="dynamic", key="e_hol")
    lv_df = st.data_editor(pd.DataFrame(S.data["leaves"]), num_rows="dynamic", key="e_lv")

    if st.button("Save changes", type="primary"):
        try:
            new = dict(S.data)
            new["pods"] = pods_df.dropna(how="all").to_dict("records")
            new["brands"] = brands_df.dropna(how="all").to_dict("records")
            el = emp_df.dropna(how="all").to_dict("records")
            for r in el:
                r["skills"] = [x.strip() for x in str(r["skills"]).split(",") if x.strip()]
                r["preferred_off"] = None if pd.isna(r["preferred_off"]) else int(r["preferred_off"])
            new["employees"] = el
            pl = proc_df.dropna(how="all").to_dict("records")
            for r in pl:
                r["weekday_min"] = json.loads(r["weekday_min"] or "{}")
                r["min_staff"] = int(r["min_staff"])
            new["processes"] = pl
            new["assignments"] = asg_df.dropna(how="all").to_dict("records")
            new["holidays"] = hol_df.dropna(how="all").to_dict("records")
            new["leaves"] = lv_df.dropna(how="all").to_dict("records")
            eids, pids = {e["id"] for e in el}, {p["id"] for p in pl}
            bad = [a for a in new["assignments"] if a["employee"] not in eids or a["process"] not in pids]
            if bad:
                st.error(f"{len(bad)} assignment(s) point to an employee or process that does not exist.")
            else:
                S.data = new
                new_plan(S.year, S.month)
                st.success("Saved and roster regenerated.")
                st.rerun()
        except Exception as ex:
            st.error(f"Could not save: {ex}")