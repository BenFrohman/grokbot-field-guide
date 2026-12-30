# The Grok Bot Field Guide

**GBS Playbook 05 // Sven** — zero-hype playbook for newcomers, power users, and anyone whose bot is stuck in loops.

The kit pairs a drop-in Grok Bot skill ([skill/SKILL.md](skill/SKILL.md)) with a standalone, zero-dependency Python 3 diagnostic and scoping CLI ([scripts/field_check.py](scripts/field_check.py)) and a 5-card visual playbook ([cards/](cards/)).

## Who it is for

| Segment | What you get |
|---|---|
| **Newcomers** | Your first 15 minutes: scope one concrete deliverable, skip vague "make me money / fix everything" prompts, and get a real working output on day one. |
| **Avid users / builders** | Scale cleanly from one-off chats to reusable `SKILL.md` workflows, event-driven routines, token-budgeted wrappers, and executable truth gates. |
| **Stuck users** | A 60-second recovery playbook for loops, token burn, silent "done" claims, broken connectors, and sloppy output. |

## The three newcomer rules

1. **One artifact per prompt.**
2. **Name the exact verification check.**
3. **Never ask for vague magic** ("make $10k") — ask for a testable script, doc, or workflow.

## CLI

```bash
python3 scripts/field_check.py diagnose --prompt "..." [--level newcomer|avid|stuck] [--json]
python3 scripts/field_check.py diagnose --file examples/newcomer_vague.txt [--json]
python3 scripts/field_check.py checklist --level newcomer|avid|stuck [--json]
```

`diagnose` scores a prompt or workflow from **0 to 100** against five failure modes:

| Failure mode | Weight | Blocking |
|---|---|---|
| Vague hype or unbounded goal | 25 | yes |
| No concrete deliverable named | 25 | yes |
| No verification criterion | 25 | yes |
| No stop or safety boundary | 15 | no |
| Multiple goals bundled in one prompt | 10 | no |

A prompt is **ready** when its score is at least 80 and no blocking issue is detected. The report lists each detected issue with its evidence and fix, a rewritten scoped template (goal, inputs, deliverable, verification, stop rule), and next steps for the segment. The segment is inferred when `--level` is omitted.

### Everyday quick asks

A short, single-goal question or lookup, such as "find me a good burger spot near me tonight lol" or "what time does Target close", is detected automatically as a **quick ask**. It scores 100/100 and is ready without naming a deliverable, verification check or stop rule. This applies to one-line informational asks of up to 30 words and 240 characters. Build tasks, multi-step requests and vague hype goals still use the strict scoring above. With `--json`, a quick ask has `"mode": "quick_ask"` and empty `checks`, because the build checks do not apply.

Exit codes: `0` ready, `1` needs tightening, `2` usage error (missing input, empty prompt, unreadable file, invalid level).

## Examples (verified locally)

| Example | Segment (inferred) | Score | Status | Exit |
|---|---|---|---|---|
| [examples/newcomer_vague.txt](examples/newcomer_vague.txt) | newcomer | 10/100 | needs tightening | 1 |
| [examples/stuck_loop.txt](examples/stuck_loop.txt) | stuck | 50/100 | needs tightening | 1 |
| [examples/avid_scoped.txt](examples/avid_scoped.txt) | avid | 100/100 | ready | 0 |

```console
$ python3 scripts/field_check.py diagnose --file examples/newcomer_vague.txt
GROK BOT FIELD CHECK // diagnose
level: newcomer (inferred)
prompt: Hey, can you help me make money with AI? Just fix everything and make something amazing that goes viral

  [FAIL] Vague hype or unbounded goal
  [FAIL] No concrete deliverable named
  [FAIL] No verification criterion
  [FAIL] No stop or safety boundary
  [PASS] Multiple goals bundled in one prompt

readiness score: 10/100  (ready threshold 80)
status: NEEDS TIGHTENING
...
```

```console
$ python3 scripts/field_check.py checklist --level newcomer
01 / NEWCOMERS - YOUR FIRST 15 MINUTES

  [ ] 1. One artifact per prompt: ask for a single script, doc, test, or workflow.
  [ ] 2. Name the exact verification check: the command to run or the property to see.
  [ ] 3. Never ask for vague magic ('make $10k', 'fix everything'); ask for a testable output.
  ...
Stuck on setup, loops, or workflows? Questions or feedback? Leave a reply to @Frohmanian on X or open a GitHub issue.
```

## Quickstart

```bash
git clone https://github.com/BenFrohman/grokbot-field-guide
cd grokbot-field-guide
python3 -m unittest discover -s tests -v
python3 scripts/field_check.py diagnose --file examples/newcomer_vague.txt
python3 scripts/field_check.py checklist --level stuck
```

Install the skill:

```bash
mkdir -p .grok/skills/grokbot-field-guide
cp skill/SKILL.md .grok/skills/grokbot-field-guide/
```

Local verification: **58/58 unit tests pass**; the three examples exit 1, 1 and 0 as shown above.

## Visual playbook

| Card | File |
|---|---|
| Cover | [cards/card_01_cover.png](cards/card_01_cover.png) |
| 01 / Newcomers — your first 15 minutes | [cards/card_02_newcomers.png](cards/card_02_newcomers.png) |
| 02 / Avid users — scale without noise | [cards/card_03_avid.png](cards/card_03_avid.png) |
| 03 / Stuck or burning tokens? 60-second reset | [cards/card_04_recovery.png](cards/card_04_recovery.png) |
| 04 / Run the diagnostic + need help? reply or open an issue | [cards/card_05_quickstart.png](cards/card_05_quickstart.png) |

![Cover](cards/card_01_cover.png)

Re-render the cards (needs headless Chrome/Chromium and Pillow): `python3 tools/render_cards.py`. The renderer fills test counts and example scores from live runs.

## GBS Playbook series

- Playbook 01 — Token-Budget Autopilot: [BenFrohman/token-budget-autopilot](https://github.com/BenFrohman/token-budget-autopilot)
- Playbook 02 — Prototype to Shipped Repo: [BenFrohman/prototype-to-shipped-repo](https://github.com/BenFrohman/prototype-to-shipped-repo)
- Playbook 03 — Executable Truth-Gate Verification Kit: [BenFrohman/truth-gate-kit](https://github.com/BenFrohman/truth-gate-kit)
- Playbook 04 — X Carousel & Reply-Chain Publisher: [BenFrohman/x-carousel-publisher](https://github.com/BenFrohman/x-carousel-publisher)

## CI

[.github/workflows/ci.yml](.github/workflows/ci.yml) runs on `ubuntu-24.04` with a Python 3.9 and 3.12 matrix: compiles the scripts, runs the unit tests, checks the example exit codes, prints all three segment checklists, and confirms the 5 cards are present.

## Limits

- The detectors are transparent keyword and structure heuristics, not a language model. They catch common scoping problems; they do not judge whether a deliverable is a good idea.
- A high score means the prompt is well scoped, not that the result is correct. Always run the verification check.

## Community help

**Stuck on setup, loops, or workflows? Questions or feedback? Leave a reply to [@Frohmanian](https://x.com/Frohmanian) on X or open a GitHub issue.**

Found a prompt it scores wrong? Reply on X or open an issue; it becomes a test. Leave out personal details. Community cases live in [tests/fixtures/community_edge_cases.json](tests/fixtures/community_edge_cases.json); appending an entry there adds it to the test run.

Whether you are just starting, building something ambitious, or your bot is stuck in a loop, you are welcome to reach out.

## License

MIT © 2026 Benjamin Frohman. See [LICENSE](LICENSE).
