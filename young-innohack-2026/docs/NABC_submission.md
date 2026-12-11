# NABC: SecondCharge (RENEW challenge: A Second Life for Batteries)

*Paste-ready for the form, due Friday 11 December, 18:00 CET. Each section is kept short on purpose.*

---

**Need**
Used EV and bus batteries could power community projects (backup power, solar storage) instead of going straight to recycling. But the people choosing them, such as community energy groups, tool libraries and small municipalities, get **records that are incomplete or contradict each other**. In our test batch, 1 of 6 batteries has no energy value, 1 has no usage history and 1 has a test report saying 1.8 kWh while the record says 3.2 kWh. A simple "does the number fit?" check would give the tool library a backup battery that may fail during the outage it exists for. Buyers have no engineers. They need a fast, explainable answer to two questions: *where could this battery be useful, and what must I check first?*

**Approach**
SecondCharge is a decision-support tool that matches each used battery to the most demanding project it can serve, and **refuses to match on weak evidence**.
1. **Baseline:** uses the reported energy and picks the project with the highest requirement the battery meets.
2. **Evidence-aware version:** reads the intake note, detects missing or conflicting information, plans on the lowest credible value, applies an optional ageing buffer and writes a **plain-language reason and next step** (e.g. "Which value is newer? Re-test capacity").
3. Both versions run side by side on the same records, so the user sees what changed and why.

The prototype is a working Python and Streamlit web app (plus a Google Sheets version), tested automatically. An optional AI step extracts values from free-text notes *with the exact quoted words*, and the rules, not the AI, make the decision.

**Benefits**
- **Zero matches on missing or conflicting evidence** (baseline: 2 of 6; ours: 0), and both projects are still served by the two fully documented batteries.
- **Every decision is explained**, with the exact next check, so non-experts can act and auditors can trace it.
- **Trade-off made visible:** review cases rise from 2 to 4. We spend a little testing time to avoid failed installations, wasted transport and safety risk.
- **Circular impact:** more batteries get a safe second life before recycling, which saves materials and CO₂ from new batteries.
- Users: community energy projects, municipalities, bus or fleet operators retiring batteries, and refurbishers.

**Competition**
- **Spreadsheets and expert judgement** (today's default): slow, inconsistent, and they hide uncertainty.
- **Battery analytics platforms** (e.g. TWAICE, ACCURE, volytica): powerful, but built for OEMs and large fleets with full sensor data, and priced for them. They do not handle incomplete paper records for small buyers.
- **Second-life integrators** (e.g. Connected Energy, BeePlanet Factory): build their own storage products, not a neutral matching tool for third parties.
- **EU Digital Battery Passport** (required from 2027 for EV and industrial batteries over 2 kWh): it will *provide* the data, but not the decision. SecondCharge is designed to read passport data when it exists and to cope when it doesn't.

**Our difference:** we treat **missing and conflicting evidence as a first-class result**, explain every recommendation in plain language and serve small, non-expert buyers.
