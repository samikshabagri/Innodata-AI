# Crucible: walkthrough video script (about 4 minutes)

Read the **SAY** lines word for word, at a calm pace of about 140 words a minute.
**SHOW** is what's on screen. **DO** is what you click or type.
Clip names refer to your existing recordings in `Downloads`:
- **Clip A:** `20261203-2059-02.mp4` (generation ends, Harbor starts)
- **Clip B:** `20261203-2120-30.mp4` (all Harbor checks passed, tasks reproduced byte-for-byte)
- **Clip C:** `20261204-0926-37.mp4` (dashboard scroll)

Tip: record the voice-over separately, after you've cut the video, and lay it on top.
Then you never have to talk and click at the same time.

---

## Scene 1: 0:00 – 0:20 · Hook

**SHOW:** A title card (plain slide, white text on dark):
`Crucible: a factory for validated coding-agent tasks · Team Crucible · Innodata AI Hackathon, Track 1`
At 0:08, switch to the GitHub repo page (README top).

**SAY:**
> "Coding agents are only as good as the tasks we test them on. If a task's tests pass
> without the feature, or a cheat can pass them, the benchmark is quietly broken.
> Crucible is a pipeline that turns a real open-source repo into coding tasks that are
> validated, mutation-tested, cheat-resistant, and reproducible with one command, with no API key."

---

## Scene 2: 0:20 – 0:50 · Architecture

**SHOW:** The architecture diagram (the gitdiagram image). Zoom or pan slowly from top to bottom:
yellow box (Task generation), then green (Validation and selection), then pink (Task evaluation),
then blue (Shared services, Replay response cache).

**SAY:**
> "Here's the architecture. One command runs four stages. First, generation: we prepare
> click at version 8.5.1, map the repository, and the model proposes feature ideas and
> writes a spec, a reference solution and hidden tests for each one.
> Second, validation and selection: every candidate is run in Docker, mutation-tested,
> hardened if it's too easy, and checked for diversity.
> Third, packaging and evaluation: the chosen tasks are written as Harbor tasks and
> graded by the official Harbor verifier.
> Underneath, every model response is stored in a replay cache, keyed by a hash of the prompt.
> That's why a judge can reproduce everything without an API key."

---

## Scene 3: 0:50 – 1:15 · One command (NEW recording needed)

**SHOW:** PowerShell in an empty folder.
**DO:** Type each line, press Enter:
```powershell
git clone https://github.com/samikshabagri/Innodata-AI.git crucible
cd crucible
powershell -ExecutionPolicy Bypass -File .\run.ps1
```
Let the **doctor** checklist appear (all `[OK]`) and the first pipeline lines
(`prepare`, `baseline`) scroll by, then stop recording. Speed this part up 2–4× in editing.

**SAY:**
> "This is all a judge needs to do: clone the repo and run one script. It first runs a
> preflight check covering Python, Docker, Harbor, the replay cache and line endings, and prints a fix
> for anything missing. Then the pipeline starts: it checks out click at a pinned
> commit and runs all 2,434 existing tests three times, to make sure the baseline is stable."

---

## Scene 4: 1:15 – 1:45 · The funnel: ideas and gates

**SHOW:** `validation\VALIDATION_REPORT.md` open in VS Code (or on GitHub), scrolled to
**Factory funnel** (30 → 18 → 10 → 5), then the **rejected candidates** table just below it.

**SAY:**
> "The model proposed thirty ideas across five categories. Automatic gates threw out
> twelve: features that already exist in click, on upstream main or in the changelog, bug fixes
> disguised as features, ideas that need the network, and ideas built on deprecated APIs.
> Eighteen survived, ten were fully built and validated, and the final set is five tasks,
> one per category."

---

## Scene 5: 1:45 – 2:25 · What a task looks like

**SHOW:** In VS Code, open `tasks\click-duration-type-with-iso-and-formatting\`:
1. `instruction.md` (scroll the Motivation and Public API part), about 12 s
2. the `tests\` folder listing: `test.sh`, `fail_to_pass.json`, `pass_to_pass.json`, about 8 s
3. `task.toml`, highlighting `base_commit = "cf19179e…"`, about 8 s

**SAY:**
> "Here's one of the five tasks: add a Duration parameter type to click, accepting inputs
> like ninety seconds, or ISO 8601 durations like P-T-one-H-thirty-M. The instruction reads like a real
> feature request: motivation, the exact public API, and edge cases.
> The hidden tests are split into fail-to-pass: 104 tests that must fail on today's click and
> pass with the feature. And pass-to-pass: all 2,434 existing tests, which must stay green.
> The task is pinned to an exact commit, so it's the same environment every time."

---

## Scene 6: 2:25 – 2:55 · Validation: mutation, anti-cheat, alignment

**SHOW:** `VALIDATION_REPORT.md`, the main **task table** (F2P, P2P, nop, oracle, Mutation kill,
Cheater reward), then scroll to the Duration section: the "Anti-cheat … 0.3654" line and the
"alignment reviewer rejected … repaired" line.

**SAY:**
> "Every task has to earn its place. We break the reference solution twelve different ways
> (flipped comparisons, deleted branches, off-by-one errors), and the hidden tests must catch at least ninety
> percent. They catch ninety-five percent on average.
> A red-team model writes the laziest possible cheat that hard-codes the examples. It never
> gets full marks; on Duration it scores 0.37.
> And a reviewer checks every test against the spec. Here it caught a test that
> contradicted the request, and the pipeline repaired it automatically."

---

## Scene 7: 2:55 – 3:20 · Real Harbor, reproducible

**SHOW:** **Clip A**, but cut the frozen part (keep the last ~10 s: "5 tasks written", the first
`harbor run … nop` lines). Then **Clip B** without its last second
(cut before the mistyped `-SkipHarborpowershell…` line). Freeze on
**"tasks/ reproduced byte-for-byte"** for 3 s.

**SAY:**
> "Grading uses the official Harbor 0.25 verifier, in a separate container with no network.
> For every task, the do-nothing agent scores zero, and the reference solution scores one,
> three times in a row, so there's no flakiness.
> And the last line is the one we care about most: the regenerated tasks are byte-for-byte
> identical to the ones in the repo."

---

## Scene 8: 3:20 – 3:50 · Dashboard and difficulty

**SHOW:** **Clip C**, the dashboard. Start on the top tiles (5 tasks · all pass · 95% · 2,434 ·
$1.08), slow scroll through the Tasks table, pause on the **Difficulty** column and the
**agent calibration** section, end on **Cost**.

**SAY:**
> "Everything lands in one dashboard. Five validated tasks, all passing Harbor, ninety-five
> percent mutation kill, 2,434 existing tests guarded, at about a dollar per task.
> We also gave each instruction to real coding agents, blind, and graded them through Harbor.
> Duration is medium: solved half the time. The other four are still solved every time, and we
> report that honestly: making tasks harder is the next step."

---

## Scene 9: 3:50 – 4:05 · Close

**SHOW:** Back to the title card, now with the repo URL:
`github.com/samikshabagri/Innodata-AI`

**SAY:**
> "Crucible: one command, five validated feature tasks, reproducible byte-for-byte.
> The code, the tasks and all the evidence are in the repo. Thank you."

---

## Recording checklist

- [ ] Title card (2 versions: plain, and with the repo URL)
- [ ] Architecture diagram image
- [ ] NEW: clone + `run.ps1` + doctor (about 1 minute of raw footage, sped up)
- [ ] NEW: VS Code: `VALIDATION_REPORT.md` funnel and table, the Duration task folder
- [ ] Clip A (trimmed to last ~10 s) and Clip B (cut the final typo)
- [ ] Clip C (dashboard)
- [ ] Voice-over recorded and synced; check that the audio is audible
- [ ] Export 1080p MP4, upload (YouTube *unlisted* or Google Drive with "anyone with the link"), test the link in a private window
