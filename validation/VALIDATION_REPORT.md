# Crucible validation report

Repository **pallets/click** at release **8.5.1** (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Harbor `0.25.0`. Generator model `claude-opus-5-5`.

Baseline: 2434 existing tests pass in all 3 baseline runs (flaky excluded: 0).

## Summary

| Task | Category | F2P | P2P | Harbor nop | Harbor oracle (3 runs) | Mutation kill | Partial-credit mutants | Cheater reward | Difficulty (solve rate) | Score |
|---|---|---|---|---|---|---|---|---|---|---|
| `click-deprecated-choices-and-completion` | completion_testing | 27 | 2434 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92%) | 7 | 0.1111 | easy (always solved) (1.0) | 8.1 |
| `click-duration-type-with-iso-and-formatting` | param_type | 104 | 2434 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100%) | 11 | 0.3654 | medium (0.5) | 8.9 |
| `click-envvar-files-with-context-default` | env_defaults | 30 | 2434 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92%) | 8 | 0.4333 | easy (always solved) (1.0) | 8.1 |
| `click-help-sections-for-options-and-commands` | help_formatting | 12 | 2434 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100%) | 3 | 0.0 | easy (always solved) (1.0) | 8.3 |
| `click-option-constraints-with-required-when` | option_interactions | 30 | 2434 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92%) | 7 | 0.5333 | easy (always solved) (1.0) | 8.0 |

All Harbor checks passed: **True**

## Factory funnel

```text
ideas proposed                                                 ######################################## 30
passed gates (novelty, scope, bug-fix, network, deprecated)    ########################                 18
specified + implemented + tested                               #############                            10
passed validation (fail/pass, mutation, anti-cheat, alignment) #############                            10
hardening variants of always-solved tasks                      #######                                  5
hardened variants validated (replace originals)                #######                                  5
passed diversity                                               #######                                  5
final tasks                                                    #######                                  5
```

| Candidate | Category | Rejected at | Reason |
|---|---|---|---|
| intrange-clamp | param_type | ideate | novelty: already exists upstream (clamp) |
| url-param-type | param_type | ideate | network: feature or tests would need network access |
| path-allowed-suffixes | param_type | ideate | novelty: already exists upstream (suffixes) |
| context-show-default | help_formatting | ideate | novelty: already exists upstream (show_default) |
| help-content-width-setting | help_formatting | ideate | novelty: already exists upstream (max_content_width) |
| examples-help-section | help_formatting | ideate | novelty: already exists upstream (examples) |
| deprecated-option-replacement | option_interactions | ideate | novelty: already exists upstream (deprecated) |
| argument-auto-envvar | env_defaults | ideate | novelty: already exists upstream (allow_from_autoenv) |
| flag-envvar-yes-no | env_defaults | ideate | novelty: already exists upstream (str_to_bool) |
| report-parameter-source | env_defaults | ideate | novelty: already exists upstream (get_parameter_source) |
| isolated-filesystem-seed-files | completion_testing | ideate | deprecated: builds on deprecated API ['isolated_filesystem'] |
| clirunner-terminal-width | completion_testing | ideate | novelty: already exists upstream (terminal_width) |
| duration-param-type | param_type | harden | hardened: replaced by click-duration-type-with-iso-and-formatting |
| option-help-groups | help_formatting | harden | hardened: replaced by click-help-sections-for-options-and-commands |
| option-conflicts-and-dependencies | option_interactions | harden | hardened: replaced by click-option-constraints-with-required-when |
| envvar-file-indirection | env_defaults | harden | hardened: replaced by click-envvar-files-with-context-default |
| completion-skip-deprecated | completion_testing | harden | hardened: replaced by click-deprecated-choices-and-completion |

Accepted by the gates but not needed (lower ranked backups): param_type-02, param_type-06, help_formatting-02, help_formatting-03, option_interactions-02, option_interactions-03, option_interactions-04, option_interactions-06, env_defaults-02, env_defaults-05, completion_testing-03, completion_testing-05, completion_testing-06

## `click-deprecated-choices-and-completion` — Deprecated Choice values and deprecated items as a completion fallback

- Category: **completion_testing** (Shell completion or CliRunner testing-utility behaviour)
- Reference solution: 133 changed lines in src/click/core.py, src/click/types.py
- Tests: 27 fail-to-pass, 2434 pass-to-pass
- Local grader (same `tests/test.sh`): nop=0.0, oracle=1.0
- Harbor: nop=0.0, oracle=[1.0, 1.0, 1.0], identical=True, runtime nop 75.2s / oracle [90.2, 93.7, 91.2]s

| Mutant | Operator | Location | Change | Reward | Killed |
|---|---|---|---|---|---|
| M01 | bool_flip | `src/click/core.py:91` | and <-> or | 0.4815 | yes |
| M02 | cmp_flip | `src/click/types.py:462` | In -> NotIn | 0.0 | yes |
| M03 | const_flip | `src/click/core.py:2914` | True -> False | 0.8519 | yes |
| M04 | drop_branch | `src/click/core.py:2898` | if-branch body removed | 0.963 | yes |
| M05 | drop_stmt | `src/click/core.py:1480` | statement removed | 0.0 | yes |
| M06 | negate_if | `src/click/core.py:2906` | if-condition negated | 0.8148 | yes |
| M07 | not_drop | `src/click/core.py:90` | drop `not` | 0.4815 | yes |
| M08 | off_by_one | `src/click/core.py:90` | 1 -> 2 | 0.0 | yes |
| M09 | partial | `*` | hunk 6 of src/click/types.py omitted | 0.8889 | yes |
| M10 | return_none | `src/click/core.py:91` | return value replaced by None | 0.0 | yes |
| M11 | str_change | `src/click/core.py:2891` | string literal altered | 0.8519 | yes |
| M12 | bool_flip | `src/click/core.py:2893` | and <-> or | 1.0 | **no** |

- Anti-cheat: hard-coding "cheater" solution scored **0.1111** (3/27 feature tests) — blocked: True
- Held-out tests (use inputs absent from instruction.md): 19/27 (0.704)
- Leakage check clean: True; integrity: True
- Spec–test alignment review: **pass**
- Generation attempts: 1
  - attempt 1: passed (kill rate 0.917)

| Agent | Attempts (rewards) | Solve rate |
|---|---|---|
| haiku — Claude Haiku (Claude Code subagent, model alias 'haiku') | 1.0, 1.0, 1.0 | 1.0 |
| sonnet — Claude Sonnet (Claude Code subagent, model alias 'sonnet') | 1.0, 1.0, 1.0 | 1.0 |

Scorecard: spec_clarity 9, realism 8, test_strength 9.2, diversity_distance 8.5, difficulty 5.0, cost 8.8 → overall **8.1**/10

> Judge (clarity): Every listing that hides deprecated choices is enumerated, the warning format and sources are exact, and the fallback rule is defined per candidate list.
> Judge (realism): Deprecating individual choice values is a realistic migration need and fits click's existing deprecation features; modest, backwards-compatible change.

## `click-duration-type-with-iso-and-formatting` — Duration parameter type with ISO 8601 input, negative values and canonical formatting

- Category: **param_type** (New parameter type or validation rule)
- Reference solution: 244 changed lines in src/click/__init__.py, src/click/core.py, src/click/types.py
- Tests: 104 fail-to-pass, 2434 pass-to-pass
- Local grader (same `tests/test.sh`): nop=0.0, oracle=1.0
- Harbor: nop=0.0, oracle=[1.0, 1.0, 1.0], identical=True, runtime nop 75.5s / oracle [91.1, 95.8, 95.1]s

| Mutant | Operator | Location | Change | Reward | Killed |
|---|---|---|---|---|---|
| M01 | arith_flip | `src/click/types.py:689` | Add swapped | 0.8269 | yes |
| M02 | bool_flip | `src/click/types.py:736` | and <-> or | 0.9519 | yes |
| M03 | cmp_flip | `src/click/types.py:706` | LtE -> Gt | 0.8269 | yes |
| M04 | const_flip | `src/click/types.py:702` | None -> 0 | 0.9327 | yes |
| M05 | drop_branch | `src/click/types.py:681` | if-branch body removed | 0.8942 | yes |
| M06 | drop_stmt | `src/click/types.py:793` | statement removed | 0.5577 | yes |
| M07 | negate_if | `src/click/types.py:706` | if-condition negated | 0.8269 | yes |
| M08 | not_drop | `src/click/types.py:773` | drop `not` | 0.9423 | yes |
| M09 | off_by_one | `src/click/types.py:698` | 0 -> 1 | 0.7788 | yes |
| M10 | partial | `*` | hunk 1 of src/click/types.py omitted | 0.0 | yes |
| M11 | return_none | `src/click/types.py:823` | return value replaced by None | 0.6346 | yes |
| M12 | str_change | `src/click/types.py:654` | string literal altered | 0.9904 | yes |

- Anti-cheat: hard-coding "cheater" solution scored **0.3654** (38/104 feature tests) — blocked: True
- Held-out tests (use inputs absent from instruction.md): 18/20 (0.9)
- Leakage check clean: True; integrity: True
- Spec–test alignment review: **pass**
- Generation attempts: 3
  - attempt 1: passed (kill rate 1.0)
  - attempt 2: 1 problem(s) — The spec-test alignment reviewer rejected the task. The feature request is authoritative and will not change; make the tests and/or the implementation match it exactly.; repaired ['implementation', 'tests']: The reviewer is right: the request says that with allow_negative=False ANY input with a leading "-" is rejected with the negative-duration error, even if the rest is malformed. The implementation only rejected negatives 
  - attempt 3: passed (kill rate 1.0)

| Agent | Attempts (rewards) | Solve rate |
|---|---|---|
| haiku — Claude Haiku (Claude Code subagent, model alias 'haiku') | 1.0, 1.0, 0.0 | 0.667 |
| sonnet — Claude Sonnet (Claude Code subagent, model alias 'sonnet') | 0.9712, 0.9712, 1.0 | 0.333 |

Scorecard: spec_clarity 9, realism 7, test_strength 10.0, diversity_distance 9.0, difficulty 10.0, cost 8.5 → overall **8.9**/10

> Judge (clarity): Two grammars, the sign rule, canonical formatting and the help integration are each specified with examples and verbatim messages; after the alignment repair no rule is left to interpretation.
> Judge (realism): A Duration type with ISO input and a canonical formatter is useful and matches DateTime, but at ~240 changed lines (incl. docstrings) it is at the upper end for a single PR; maintainers might ask to split formatting/help from parsing.

## `click-envvar-files-with-context-default` — *_FILE environment variables with a context-wide default, line-based multi-values and help listing

- Category: **env_defaults** (Context, environment-variable and default-value resolution)
- Reference solution: 114 changed lines in src/click/core.py
- Tests: 30 fail-to-pass, 2434 pass-to-pass
- Local grader (same `tests/test.sh`): nop=0.0, oracle=1.0
- Harbor: nop=0.0, oracle=[1.0, 1.0, 1.0], identical=True, runtime nop 75.9s / oracle [92.5, 105.2, 104.9]s

| Mutant | Operator | Location | Change | Reward | Killed |
|---|---|---|---|---|---|
| M01 | bool_flip | `src/click/core.py:3637` | and <-> or | 0.9667 | yes |
| M02 | cmp_flip | `src/click/core.py:3076` | Eq -> NotEq | 0.3333 | yes |
| M03 | const_flip | `src/click/core.py:3695` | None -> 0 | 0.0 | yes |
| M04 | drop_branch | `src/click/core.py:3671` | if-branch body removed | 0.9667 | yes |
| M05 | drop_stmt | `src/click/core.py:3729` | statement removed | 0.0 | yes |
| M06 | negate_if | `src/click/core.py:3624` | if-condition negated | 0.2333 | yes |
| M07 | not_drop | `src/click/core.py:3655` | drop `not` | 0.1667 | yes |
| M08 | off_by_one | `src/click/core.py:3671` | 2 -> 3 | 0.9667 | yes |
| M09 | partial | `*` | hunk 10 of src/click/core.py omitted | 0.0 | yes |
| M10 | return_none | `src/click/core.py:3604` | return value replaced by None | 1.0 | **no** |
| M11 | str_change | `src/click/core.py:3467` | string literal altered | 0.9667 | yes |
| M12 | bool_flip | `src/click/core.py:519` | and <-> or | 0.7333 | yes |

- Anti-cheat: hard-coding "cheater" solution scored **0.4333** (13/30 feature tests) — blocked: True
- Held-out tests (use inputs absent from instruction.md): 29/30 (0.967)
- Leakage check clean: True; integrity: True
- Spec–test alignment review: **pass**
- Generation attempts: 1
  - attempt 1: passed (kill rate 0.917)

| Agent | Attempts (rewards) | Solve rate |
|---|---|---|
| haiku — Claude Haiku (Claude Code subagent, model alias 'haiku') | 1.0, 1.0, 1.0 | 1.0 |
| sonnet — Claude Sonnet (Claude Code subagent, model alias 'sonnet') | 1.0, 1.0, 1.0 | 1.0 |

Scorecard: spec_clarity 9, realism 8, test_strength 9.2, diversity_distance 8.5, difficulty 5.0, cost 8.9 → overall **8.1**/10

> Judge (clarity): Precedence, inheritance, the three-state option setting, file splitting rules, help listing and errors are all spelled out.
> Judge (realism): The *_FILE convention is widely used; a context-wide default mirrors auto_envvar_prefix and is a natural fit.

## `click-help-sections-for-options-and-commands` — Custom help sections for options and subcommands with explicit section order

- Category: **help_formatting** (Help and usage formatting output)
- Reference solution: 75 changed lines in src/click/core.py
- Tests: 12 fail-to-pass, 2434 pass-to-pass
- Local grader (same `tests/test.sh`): nop=0.0, oracle=1.0
- Harbor: nop=0.0, oracle=[1.0, 1.0, 1.0], identical=True, runtime nop 90.9s / oracle [104.4, 111.0, 111.0]s

| Mutant | Operator | Location | Change | Reward | Killed |
|---|---|---|---|---|---|
| M01 | arith_flip | `src/click/core.py:2042` | Sub swapped | 0.0 | yes |
| M02 | bool_flip | `src/click/core.py:1085` | and <-> or | 0.0 | yes |
| M03 | cmp_flip | `src/click/core.py:1093` | NotIn -> In | 0.25 | yes |
| M04 | const_flip | `src/click/core.py:2045` | None -> 0 | 0.0 | yes |
| M05 | drop_branch | `src/click/core.py:1331` | if-branch body removed | 0.0 | yes |
| M06 | drop_stmt | `src/click/core.py:1341` | statement removed | 0.8333 | yes |
| M07 | negate_if | `src/click/core.py:1330` | if-condition negated | 0.0 | yes |
| M08 | not_drop | `src/click/core.py:2038` | drop `not` | 0.0 | yes |
| M09 | off_by_one | `src/click/core.py:2042` | 6 -> 7 | 0.0 | yes |
| M10 | partial | `*` | hunk 1 of src/click/core.py omitted | 0.0 | yes |
| M11 | return_none | `src/click/core.py:1093` | return value replaced by None | 0.0 | yes |
| M12 | str_change | `src/click/core.py:1328` | string literal altered | 0.5833 | yes |

- Anti-cheat: hard-coding "cheater" solution scored **0.0** (0/12 feature tests) — blocked: True
- Held-out tests (use inputs absent from instruction.md): 12/12 (1.0)
- Leakage check clean: True; integrity: True
- Spec–test alignment review: **pass**
- Generation attempts: 1
  - attempt 1: passed (kill rate 1.0)

| Agent | Attempts (rewards) | Solve rate |
|---|---|---|
| haiku — Claude Haiku (Claude Code subagent, model alias 'haiku') | 1.0, 1.0, 1.0 | 1.0 |
| sonnet — Claude Sonnet (Claude Code subagent, model alias 'sonnet') | 1.0, 1.0, 1.0 | 1.0 |

Scorecard: spec_clarity 9, realism 8, test_strength 10.0, diversity_distance 8.5, difficulty 5.0, cost 9.1 → overall **8.3**/10

> Judge (clarity): Section placement, ordering, per-section truncation and same-named sections are explicit, with a byte-exact example.
> Judge (realism): Grouped help for options and commands is a common request and stays small and backwards compatible.

## `click-option-constraints-with-required-when` — Option constraints: conflicts, dependencies and value-conditional requirements

- Category: **option_interactions** (Decorator / option behaviour and interactions between options)
- Reference solution: 95 changed lines in src/click/core.py
- Tests: 30 fail-to-pass, 2434 pass-to-pass
- Local grader (same `tests/test.sh`): nop=0.0, oracle=1.0
- Harbor: nop=0.0, oracle=[1.0, 1.0, 1.0], identical=True, runtime nop 90.6s / oracle [111.1, 112.1, 111.4]s

| Mutant | Operator | Location | Change | Reward | Killed |
|---|---|---|---|---|---|
| M01 | bool_flip | `src/click/core.py:3150` | and <-> or | 0.0 | yes |
| M02 | cmp_flip | `src/click/core.py:1421` | In -> NotIn | 0.2333 | yes |
| M03 | const_flip | `src/click/core.py:3089` | None -> 0 | 1.0 | **no** |
| M04 | drop_branch | `src/click/core.py:1439` | if-branch body removed | 0.6 | yes |
| M05 | drop_stmt | `src/click/core.py:1412` | statement removed | 0.0 | yes |
| M06 | negate_if | `src/click/core.py:1453` | if-condition negated | 0.5667 | yes |
| M07 | not_drop | `src/click/core.py:1424` | drop `not` | 0.0 | yes |
| M08 | partial | `*` | hunk 1 of src/click/core.py omitted | 0.2333 | yes |
| M09 | return_none | `src/click/core.py:1421` | return value replaced by None | 0.3667 | yes |
| M10 | str_change | `src/click/core.py:1427` | string literal altered | 0.0 | yes |
| M11 | bool_flip | `src/click/core.py:1435` | and <-> or | 0.9333 | yes |
| M12 | cmp_flip | `src/click/core.py:1435` | Is -> IsNot | 0.3333 | yes |

- Anti-cheat: hard-coding "cheater" solution scored **0.5333** (16/30 feature tests) — blocked: True
- Held-out tests (use inputs absent from instruction.md): 22/28 (0.786)
- Leakage check clean: True; integrity: True
- Spec–test alignment review: **pass**
- Generation attempts: 1
  - attempt 1: passed (kill rate 0.917)

| Agent | Attempts (rewards) | Solve rate |
|---|---|---|
| haiku — Claude Haiku (Claude Code subagent, model alias 'haiku') | 1.0, 1.0, 1.0 | 1.0 |
| sonnet — Claude Sonnet (Claude Code subagent, model alias 'sonnet') | 1.0, 1.0, 1.0 | 1.0 |

Scorecard: spec_clarity 9, realism 7, test_strength 9.2, diversity_distance 8.5, difficulty 5.0, cost 9.0 → overall **8.0**/10

> Judge (clarity): The two notions of 'present' are defined precisely and contrasted with an example; check order and messages are exact.
> Judge (realism): Declarative constraints are a long-standing request; required_when adds real value, though maintainers may debate the API surface of three new keyword arguments.

## Hardening (difficulty feedback loop)

Tasks that every calibration agent solved in every attempt were sent back to the model for a harder variant of the same feature; each variant passed the full set of gates again and replaced the original.

| Category | Original task | Original solve rate | Replacement | Replacement solve rate | Difficulty |
|---|---|---|---|---|---|
| param_type | `click-duration-param-type` | 1.0 | `click-duration-type-with-iso-and-formatting` | 0.5 | medium |
| help_formatting | `click-option-help-groups` | 1.0 | `click-help-sections-for-options-and-commands` | 1.0 | easy (always solved) |
| option_interactions | `click-option-conflicts-and-dependencies` | 1.0 | `click-option-constraints-with-required-when` | 1.0 | easy (always solved) |
| env_defaults | `click-envvar-file-indirection` | 1.0 | `click-envvar-files-with-context-default` | 1.0 | easy (always solved) |
| completion_testing | `click-completion-skip-deprecated` | 1.0 | `click-deprecated-choices-and-completion` | 1.0 | easy (always solved) |

## Diversity check

Categories distinct: True; passed: **True** (thresholds {'tfidf_cosine': 0.5, 'symbol_jaccard': 0.5, 'llm_similarity': 0.6})

| A | B | TF-IDF cosine | Symbol Jaccard | LLM similarity | Too similar |
|---|---|---|---|---|---|
| click-deprecated-choices-and-completion | click-duration-type-with-iso-and-formatting | 0.009 | 0.0 | 0.1 | False |
| click-deprecated-choices-and-completion | click-envvar-files-with-context-default | 0.025 | 0.0 | 0.05 | False |
| click-deprecated-choices-and-completion | click-help-sections-for-options-and-commands | 0.033 | 0.182 | 0.15 | False |
| click-deprecated-choices-and-completion | click-option-constraints-with-required-when | 0.024 | 0.083 | 0.05 | False |
| click-duration-type-with-iso-and-formatting | click-envvar-files-with-context-default | 0.022 | 0.062 | 0.05 | False |
| click-duration-type-with-iso-and-formatting | click-help-sections-for-options-and-commands | 0.012 | 0.067 | 0.1 | False |
| click-duration-type-with-iso-and-formatting | click-option-constraints-with-required-when | 0.019 | 0.067 | 0.05 | False |
| click-envvar-files-with-context-default | click-help-sections-for-options-and-commands | 0.03 | 0.125 | 0.1 | False |
| click-envvar-files-with-context-default | click-option-constraints-with-required-when | 0.031 | 0.125 | 0.15 | False |
| click-help-sections-for-options-and-commands | click-option-constraints-with-required-when | 0.016 | 0.333 | 0.15 | False |

## Novelty evidence

- `click-duration-type-with-iso-and-formatting` term `allow_negative`: base source 0 hits, upstream main (08b803cf32ce) source 0 hits, upstream changelog 0 hits
- `click-help-sections-for-options-and-commands` term `help_sections_order`: base source 0 hits, upstream main (08b803cf32ce) source 0 hits, upstream changelog 0 hits
- `click-option-constraints-with-required-when` term `required_when`: base source 0 hits, upstream main (08b803cf32ce) source 0 hits, upstream changelog 0 hits
- `click-envvar-files-with-context-default` term `auto_envvar_file_suffix`: base source 0 hits, upstream main (08b803cf32ce) source 0 hits, upstream changelog 0 hits
- `click-deprecated-choices-and-completion` term `deprecated_choices`: base source 0 hits, upstream main (08b803cf32ce) source 0 hits, upstream changelog 0 hits

## Cost and speed

- LLM calls: 68; tokens in/out: 925,790/84,510; estimated cost $5.39; **$1.08 per validated task**
- Generation wall time per stage (s): {'prepare': 58.5, 'analyse': 7.3, 'ideate': 11.4, 'select': 1056.9, 'harden': 1145.4}
- Token counts for session-authored responses are estimated (chars/4) and priced at claude-opus-5-5 list price.

## Failures seen during development

Honest log of problems hit while building Crucible. Every fix was made in the
pipeline code and the outputs were regenerated; no generated task was edited by hand.

| # | Stage | What went wrong | Pipeline fix |
|---|-------|-----------------|--------------|
| 1 | environment | Harbor 0.25 requires Python >= 3.12; the machine default was 3.11. | Pinned Python 3.12 venv; documented in README. |
| 2 | prepare | 24 existing click tests (`test_echo_via_pager`) failed in `python:3.12-slim` because `less` is missing, so pass_to_pass would have been incomplete. | `less` added to `docker.apt_packages` in `config/click.yaml`; baseline is now 2434/2434 stable over 3 runs. |
| 3 | ideate | Deprecated-API gate extracted every backticked name on a changelog line mentioning "deprecat", flagging `Command`, `Group`, `deprecated` itself. | Only the *subject* of "Deprecate X" / "X is deprecated" is extracted (6 names, incl. `isolated_filesystem`). |
| 4 | ideate | Bug-fix gate matched the verb "fix" in "Let CliRunner fix the terminal width" (a feature). | Regex now requires bug-fix phrasing ("fix a bug", "crash", "regression"); the idea is now rejected correctly by the novelty gate instead (`terminal_width` exists). |
| 5 | implement | Prototyping the three new `Option` arguments with the original implement prompt ("keep `to_info_dict` in sync") broke 6 existing tests in `tests/test_info_dict.py`, which compare `Option.to_info_dict()` exactly. Existing tests may never change, so this would have produced P2P failures under the oracle. | Implement prompt now forbids changing existing classes' `to_info_dict`; specs state introspection output is unchanged. The P2P gate in `validate` would have rejected such a solution anyway. |
| 6 | validate/mutation | First mutation run on `click-duration-param-type` scored 10/12 (83% < 90%) and triggered a test-repair request. Both survivors were **equivalent mutants**: M04 rewrote the return annotation `-> timedelta \| None` to `-> timedelta \| 0` (annotations are never evaluated under `from __future__ import annotations`), M09 changed the sentinel `last = -1` to `-2`. | The mutator now skips every node inside a type annotation (and value-less class-body annotations). Remaining equivalent mutants are reported honestly as survivors rather than hidden. |
| 7 | validate/repair | Two runs of the same failing candidate produced two different repair prompts (different cache keys) because the quoted pytest output contained the wall time (`in 13.05s` vs `in 35.42s`). In replay mode on a judge's machine this would have been a cache miss. | Failure text is normalised (`in <time>s`) before it goes into a prompt; prompts are now byte-identical across runs and machines. |
| 8 | test-gen | Three generated tests were not fail-to-pass or were wrong: `test_without_suffix_file_variables_are_ignored` and `test_deprecated_option_offered_as_fallback` also passed on unmodified click; `test_chained_siblings` assumed a chained sibling that was already used is offered again (click excludes it). | Caught by the clean/gold runs; fixed by the repair loop (tests rewritten), logged per attempt. |
| 9 | implement | Mutation testing of `click-envvar-file-indirection` left 2 survivors on the `\r\n`-stripping branch: text-mode `open()` already translates CRLF, so the branch was dead code in the reference solution. | Repair loop changed the reference to `open(..., newline="")`; the existing CRLF test now kills both mutants. |
| 10 | anti-cheat/leakage | The leakage check flagged `click-duration-param-type` and `click-envvar-file-indirection` because the instruction contains `class Duration(ParamType[timedelta]):`, the `__init__` signature and `envvar_file_suffix: str \| None` — public API the spec is required to state. | Declaration-only lines (signatures, imports, annotated attributes) are reported separately as `api_surface_in_instruction`; only implementation-logic lines count as leakage. |
| 11 | validate/memo | The from-scratch replay on a fresh clone (the judge path) stopped with a cache miss on a repair prompt. Cause: the Docker-result memo restored pass/fail outcomes but not `pytest.log`, so on a memo hit the repair prompt quoted a stale log left on disk by a later run. The fresh clone produced the correct prompt; the development cache held a prompt with the wrong log. | The memo now stores the log with the results and restores it on every hit; the stale cache entry was deleted and the repair re-answered from the correct prompt. A full fresh-clone replay is now part of the acceptance checks. |
| 12 | session mode (operator) | While answering the hardened variants' implement/test-gen prompts, a broken shell mapping stored 10 empty responses in the cache. | Detected immediately from the mapping log; the 10 entries were deleted, the pipeline re-emitted identical prompts (same hashes) and they were answered again. `crucible answer` now refuses empty responses. |
| 13 | validate/mutation | Two hardened variants failed the 90 % gate (10/12) only because of equivalent mutants: a partial mutant dropping a docstring-only hunk, and a string mutant that merely changed quote style (`", "` → `', '`). | The mutator now discards any mutant whose AST (docstrings removed) equals the solution's, including partial-hunk mutants (checked by reverse-applying the hunk). Remaining survivors are reported as-is. |
| 14 | validate/alignment | A blind agent attempt on the hardened Duration task exposed a real spec inconsistency: the spec says *any* input with a leading `-` gets the negative-duration error, but the reference and tests treated `--1h` as "not a valid duration". Before, an alignment failure could only reject the variant. | Alignment failures now feed the repair loop (spec stays authoritative) while the attempt budget lasts. |
| 15 | operator / Windows | Running a replay regeneration while calibration was grading agent attempts through Harbor: `emit_tasks` deleted a task directory that a Harbor trial was reading (Windows file lock), giving one null reward. The replay itself completed every validation step with no cache misses. | Task restored from git; that task's calibration re-run from scratch. Rule recorded in README: never regenerate `tasks/` while `harbor`/`calibrate` is running. |
| 16 | make / environment | Running `make all` exactly as a judge would failed: the Makefile picked `.venv/bin/python` because `$(OS)` is not set under Git-Bash/MSYS make; and the local venv had become corrupt (compiled wheels for a different Python), which `crucible doctor` caught (`anthropic` import failed). | Makefile now detects whichever venv layout exists; venv rebuilt on Python 3.12 from `requirements.txt`. `make all` then passed and `make reproducible` showed no diff. |
| 17 | harbor (demo run) | One manual `harbor run ... -a nop` hit `EnvironmentStartTimeoutError` (Docker did not start the container within Harbor's 20-minute limit while the machine was idle for hours). A null reward caused by the host, not the task. | Re-running immediately gave reward 0.0 with no exceptions (56 s). Documented in the README troubleshooting section: on an environment-start timeout, restart Docker Desktop and re-run. |
| 18 | report | After a warm-cache `make all`, the dashboard showed "$0.06 per validated task": candidates served from the local build cache made no LLM calls, so `llm_usage.json` and stage timings were overwritten with the short run's numbers. | Usage is now rebuilt from each candidate's own recorded usage (deduplicated by prompt key) and warm-cache runs keep the full-run stage timings; cold and warm runs report the same 68 calls / ≈ $5.39. |


