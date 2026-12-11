# Saturday: 5-minute pitch, impact case and jury Q&A

## Deck (6 slides, plus a live demo)

| Time | Slide | Say this (roughly) |
|---|---|---|
| 0:00–0:40 | **1. Hook / Need** | "A tool library needs 2 kWh of backup power. A battery record says 3.2 kWh. The test report attached to the same record says 1.8. Which one do you trust? Today, a spreadsheet would say 'match', and the backup would fail in the first blackout. Used batteries could power our communities, but their paperwork is messy, and the people choosing them are not engineers." |
| 0:40–1:10 | **2. Approach** | "SecondCharge matches each used battery to the most demanding job it can do, and refuses to match when the evidence is weak. Every answer comes with a reason and the next check to make." |
| 1:10–3:00 | **LIVE DEMO** | ① Show the table: baseline vs improved on the same 6 records. ② Point at the counters: **review 2 → 4, matched on weak evidence 2 → 0**. ③ Open R-04: the conflict is quoted from the note, it plans on the safe 1.8 kWh, and the next step is "re-test, check for a weak module". ④ Move the ageing-buffer slider to 20%: both projects still served. At 35% the greenhouse loses R-01. "That's the trade-off, and the user owns it." |
| 3:00–3:40 | **3. Benefits and trade-off** | "Zero blind matches. Both projects still served, by the two batteries with full evidence. The cost: twice as many reviews. One capacity test is cheaper than a failed installation, a second truck trip or a fire risk." |
| 3:40–4:20 | **4. Competition and business** | "Analytics platforms like TWAICE serve OEMs with full sensor data. Integrators build their own products. Spreadsheets hide uncertainty. We serve the small buyer with messy records. The EU battery passport arrives in 2027: it gives the data, we give the decision. Model: a small fee per triaged battery, paid by the seller or refurbisher, because a trusted 'second-life ready' label raises resale value." |
| 4:20–5:00 | **5. Readiness map and next step** | "Tech level 4, customer and business level 2. Honest. Next: pilot with one bus operator's retiring batteries and one community energy project in Västerås/Eskilstuna." Close: **"Don't just give batteries a second life. Give them a second life they can actually survive."** |

**Rules:** one presenter talks while one drives the demo. Practise the demo with the laptop *disconnected from Wi-Fi*, because the app runs locally. Have screenshots in the deck as backup.

## Short impact case
- **Who pays:** sellers of used batteries (bus operators, fleet owners, refurbishers) want a trusted matching record that raises resale value. Community buyers use it free, which builds the demand side.
- **Why it matters:** each correct second-life placement delays recycling and avoids buying a new battery for that job. Each prevented wrong match avoids a failed installation and a potential safety incident.
- **What we measure in a pilot:** % of batteries placed, wrong matches found after installation (target 0), time from intake to decision, and review-queue size.
- **Mark all money figures as assumptions to validate.** Do not invent prices on stage.

## Hard questions the jury will ask, and answers

| Question | Answer |
|---|---|
| Six records is trivial. Does it scale? | The rules are plain code that runs on any CSV in milliseconds. Six is the brief's test set. Scaling problems are in data quality, not compute, and that is exactly what we handle. |
| Why not just use AI for everything? | AI is good at *reading* messy notes, so we use it to extract and quote values. Safety decisions must be explainable and repeatable, so rules decide. AI can't silently approve a battery. |
| Isn't sending 4 of 6 to review too cautious? | Two of those four (R-03, R-04) are exactly the risky ones. The other two had to be reviewed anyway. We add review *only* where evidence is missing or conflicting. The slider lets each user choose their risk level. |
| Why not combine R-06 (1.5 kWh) with another battery? | Mixing used packs of different ages is a balancing and safety risk. We recommend a smaller use or certified recycling instead. |
| What about power, chemistry and temperature? | Correct, kWh alone isn't enough. They're the next fields in our data model. The prototype covers what the brief's records contain. |
| Who is liable if a match fails? | The tool is decision support: it names the checks. Installation is approved by a qualified person after the safety check listed in the next step. |
| How are you different from the battery passport? | The passport is the data, we are the decision. We read passport data where it exists and stay useful where it doesn't (most of today's retired batteries). |
| Have you talked to users? | *(Have a real answer. Get one quote today.)* |

## Last things to do (by Saturday morning)
1. Submit the NABC in [NABC_submission.md](NABC_submission.md) **before 18:00 CET today** via the form link.
2. Attach or paste the readiness map ([readiness_map.md](readiness_map.md)).
3. Get **one real user quote**.
4. Build the 6 slides; drop in [demo-screenshot.png](demo-screenshot.png) as a backup.
5. Rehearse 3× with a timer. If you run over, cut words from slides 4 and 5, never from the demo.
