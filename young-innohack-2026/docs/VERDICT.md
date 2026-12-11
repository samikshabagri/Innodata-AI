# Judge's verdict: which challenge to pick

I scored all four briefs you sent the way a jury would, then added the question a jury never asks out loud: **can a small team finish this well in about 30 hours, and stand out?**

## Scorecard (out of 10)

| | RENEW: Second Life for Batteries | Embassy of India: Newcomer + Community | Smart School Screen | MDU: Circular Batteries (Ch. 1 / Ch. 2) |
|---|---|---|---|---|
| Clear definition of "done" | **10**: three numbered tasks, fixed data, a correct answer you can check | 5: two modules, 11 info areas, 6 event stages | 8: five-step journey | 3: "a product, service or business idea" |
| Can be finished well in about 30 h | **9** | 4 | 8 | 7 (slides), 3 (real demo) |
| Room to stand out | 7: the rules are fixed, so you stand out through reasoning and the business case | 6 | 5: everyone builds the same login → dashboard | 6 |
| Likely competition from other teams | Medium | **High**: it has an embassy partner and appeals to many international students | Medium | High: it is the event's headline theme |
| Demo strength | 8: a live "the tool changed its mind" moment | 6: lots of screens, thin depth | **9**: very visual | 3 |
| Pitch time | **5 min** | 3 min with the demo included | 3 min | not stated |
| Fit with the event theme (circular batteries) | **10** | 2 | 2 | 10 |
| Hidden traps | Over-engineering; skipping the trade-off | Promising legal or official accuracy; scope explosion | Face recognition and privacy; the brief says *"children's own understanding"*, so it may target school pupils | No way to prove anything works |
| **Total** | **8.6** | 5.4 | 6.6 | 5.3 |

## Verdict: pick RENEW, "A Second Life for Batteries"

1. **The jury can check you're right.** RENEW has a correct answer: baseline 2 sent to review and 2 matched on weak evidence; improved 4 and 0. A team that gets those numbers, explains them and shows the trade-off has met every requirement. Most teams will drop at least one of the three numbered tasks. The commonest miss will be "show one case where your tool changes the recommendation and explain the trade-off".
2. **It is the event's own theme.** The whole hackathon is about circular batteries. RENEW is a concrete, buildable piece of MDU Challenge 2 ("a shared battery collection and testing centre"). You can pitch it as the decision engine for that idea, which earns points with both the RENEW and MDU judges.
3. **You get 5 minutes, not 3.** That is enough for a real demo and a business case.
4. **The scope is small enough to polish.** Judges reward finished work more than ambitious unfinished work.

### Why the others lose
- **Embassy of India:** it has the clearest published rubric (100 points), and that is its one strength. The scope is huge: two modules and a full event lifecycle, in 3 minutes *including* the demo. Expect the most teams here, and the incumbents are strong (government portals, Meetup and Facebook groups). It is winnable only with a very narrow, very polished slice. The odds are high-variance.
- **Smart School:** this is the easiest to demo. But the brief says *"Focus on the children's own understanding, creativity"*, which suggests it is meant for school-age participants. If you are university-level, judges may see your build as out of category. Also, every team builds the same flow. **Ask the organisers before choosing it.**
- **MDU open challenges:** these are open-ended business ideas such as a "battery health app". Every team says the same thing, and you have nothing a judge can verify.

> **Caveat:** the welcome email says *"your selected company challenge"*. If your team is already locked into one, tell me which and I'll rebuild everything for that one. Everything below assumes RENEW.

---

## Criticism of our own RENEW solution (fix these before the jury finds them)

| Weakness | Severity | What we do about it |
|---|---|---|
| **Six records** make it a toy. "Would this work on 600?" is the obvious jury question. | High | The rules are pure Python and run on any CSV. Say: "Six records here, the same code on a fleet export." Next step on the roadmap: a CSV upload. |
| **Note parsing is keyword-based.** "History not available" would slip through. | High | We say so openly. The optional AI step (an LLM extracts values *and quotes the words*) is the upgrade, and the rules still make the final decision. We tested the extraction on R-04: it pulls "1.8 kWh" with the quote. |
| **kWh only, no kW.** The greenhouse needs evening *power* as well as energy, and a 5 kWh pack that can only deliver 0.5 kW is useless. | Medium | Listed as the next data field: max continuous power, chemistry, cycle count, temperature log. |
| **One battery per project.** Two smaller batteries could serve the greenhouse. | Medium | It's deliberate: mixing used packs with different ageing is a known safety and balancing risk. Say this. It shows domain knowledge. |
| **"Highest requirement met" wastes capacity.** R-01 at 5.0 kWh goes to a 4 kWh need. | Low | It's the brief's rule. Our headroom figure (+25%) turns the waste into a feature: a reserve for ageing. |
| **The improved version doubles the review queue** (2 → 4). | It's the trade-off | Don't hide it, *lead* with it: "We trade a little speed for zero blind matches." |
| **There's no real customer evidence.** | High for the Need score | **Today:** message or call 2–3 people (a community energy group, a municipal energy person, a solar installer). One quote is worth more than any slide. |
| The ageing buffer of 0–40% is a guess. | Low | It's a slider, so the user owns the risk choice. At 20% both projects are still served; at 35% the greenhouse loses R-01. That is the trade-off, live. |

## Win conditions (the checklist the jury will effectively use)
- [x] Baseline built exactly to the brief's rule
- [x] Improved version explains each recommendation and names the next question
- [x] Both versions run on the same records, with counts: **review 2 → 4, matched on weak evidence 2 → 0**
- [x] At least one changed case with its trade-off explained (**R-04**, plus R-03)
- [x] Optional AI exercise: R-04 conflict extracted and quoted ("Attached report says 1.8 kWh"), then the rules flag it
- [x] NABC summary for Friday
- [x] Innovation readiness map for Friday (to be updated Saturday)
- [ ] **You:** one real user quote before Saturday
- [ ] **You:** rehearse the 5-minute pitch three times with a timer
- [ ] **You:** keep a backup video or screenshots plus the Google Sheets version in case the Wi-Fi or laptop fails
