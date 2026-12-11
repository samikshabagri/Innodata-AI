"""SecondCharge demo. Run:  streamlit run app.py"""

import streamlit as st

from renew.matcher import PROJECTS, RECORDS, REVIEW, Project, Record, compare, read_note

st.set_page_config(page_title="SecondCharge: second-life battery matcher", layout="wide")

st.title("SecondCharge")
st.caption("Match used batteries to second-life jobs, and say what to check before trusting the match. "
           "Fictional data from the RENEW brief; software-only simulation.")

# ---------------- sidebar: projects and buffer ----------------
with st.sidebar:
    st.header("Projects")
    projects = []
    for p in PROJECTS:
        need = st.number_input(f"{p.name} need (kWh)", 0.5, 20.0, p.need_kwh, 0.5)
        projects.append(Project(p.name, need, p.use))
    st.header("Safety")
    buffer_pct = st.slider("Ageing buffer (improved version only)", 0, 40, 0, 5,
                           help="Extra capacity kept in reserve because a used battery "
                                "keeps losing capacity during its second life.")
    buffer = buffer_pct / 100

out = compare(RECORDS, projects, buffer)
s = out["summary"]

# ---------------- headline numbers ----------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Baseline: sent to review", s["Baseline"]["to_review"])
c2.metric("Baseline: matched on weak evidence", s["Baseline"]["matched_despite_gap"])
c3.metric("Improved: sent to review", s["Improved"]["to_review"],
          s["Improved"]["to_review"] - s["Baseline"]["to_review"], delta_color="off")
c4.metric("Improved: matched on weak evidence", s["Improved"]["matched_despite_gap"],
          s["Improved"]["matched_despite_gap"] - s["Baseline"]["matched_despite_gap"],
          delta_color="inverse")

# ---------------- side-by-side table ----------------
st.subheader("Both versions on the same records")
rows = []
for rec, b, i in zip(RECORDS, out["baseline"], out["improved"]):
    rows.append({
        "Record": rec.id,
        "Reported kWh": "missing" if rec.reported_kwh is None else rec.reported_kwh,
        "Intake note": rec.note,
        "Baseline": b.match,
        "Improved": i.status if i.match == REVIEW else f"{i.match}",
        "Changed": "⚠️ yes" if b.match != i.match else "",
    })
st.dataframe(rows, hide_index=True, use_container_width=True)

# ---------------- record detail ----------------
st.subheader("Inspect a record")
rid = st.selectbox("Record", [r.id for r in RECORDS], index=3)
idx = [r.id for r in RECORDS].index(rid)
rec, b, i = RECORDS[idx], out["baseline"][idx], out["improved"][idx]
ev = read_note(rec.note)

left, right = st.columns(2)
with left:
    st.markdown("**Baseline** (trusts the reported number)")
    st.write(f"Suggestion: **{b.match}**")
    st.write(b.reason)
    if b.evidence_gap:
        st.error("Matched although the evidence is missing or conflicting.")
with right:
    st.markdown("**Improved** (reads the evidence)")
    label = i.match if i.match == REVIEW else f"{i.match} ({i.status})"
    (st.success if i.status == "Match" else st.warning)(f"Suggestion: **{label}**")
    st.write(i.reason)
    st.info(f"Next step: {i.next_step}")

with st.expander("Evidence read from the intake note"):
    st.write({
        "test report": "missing" if not ev.has_test_report else "on file / attached",
        "usage history": "missing" if not ev.has_usage_history else "not reported missing",
        "energy value in note": ev.note_kwh,
        "exact words": ev.note_quote,
    })
    if ev.note_kwh is not None and rec.reported_kwh is not None and ev.note_kwh != rec.reported_kwh:
        st.error(f"Discrepancy: record says {rec.reported_kwh} kWh, note says {ev.note_kwh} kWh "
                 f"(quoted: \"{ev.note_quote}\").")

# ---------------- trade-off ----------------
st.subheader("Where the tool changes its mind, and what that costs")
if out["changed"]:
    for b2, i2 in out["changed"]:
        st.markdown(f"- **{b2.record_id}**: {b2.match} → **{i2.match}**. {i2.reason}")
    st.markdown(
        "**Trade-off.** The improved version matches fewer batteries and creates more "
        "review work (a capacity test costs time and money). In return, no project receives "
        "a battery the evidence cannot back up. For R-04 the baseline would give the tool "
        "library a 'backup' battery that may hold only 1.8 kWh, so it would fail during the "
        "outage it exists for. Both projects are still served, by R-01 and R-02, the two "
        "batteries with full evidence.")
else:
    st.write("No differences with the current settings.")

# ---------------- try your own ----------------
with st.expander("Try a new record"):
    nid = st.text_input("ID", "R-07")
    nk = st.text_input("Reported kWh (blank if missing)", "3.0")
    nn = st.text_input("Intake note", "Attached report says 2.9 kWh")
    try:
        kwh = float(nk) if nk.strip() else None
        r = Record(nid, kwh, nn)
        o = compare([r], projects, buffer)
        st.write(f"Baseline: **{o['baseline'][0].match}**. Improved: **{o['improved'][0].match}**. "
                 f"{o['improved'][0].reason} Next: {o['improved'][0].next_step}")
    except ValueError:
        st.error("Reported kWh must be a number.")
