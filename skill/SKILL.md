---
name: grokbot-field-guide
description: Grok Bot Field Guide (GBS Playbook 05 // Sven). Classify a user's situation as newcomer, avid, or stuck; run the field diagnostic checklist on their prompt or workflow; propose a tightened scoped prompt with a verification gate and stop rule; and point anyone who needs help to a reply to @Frohmanian on X or a GitHub issue. Use when onboarding a new Grok Bot user, tightening a vague prompt, scaling a repeated workflow into a skill or routine, or recovering from loops, token burn, silent "done" claims, or broken connectors.
license: MIT
---

# Grok Bot Field Guide (GBS Playbook 05 // Sven)

Zero hype, pure signal. The goal is one real, verified artifact per run.

## 1. Classify the situation

| Segment | Signals | Priority |
|---|---|---|
| `newcomer` | First sessions; vague or outcome-only asks ("make me money", "fix everything", "build me something cool"); unsure what to ask for | Get one working, checkable output on day one |
| `avid` | Already gets results; repeats workflows; asks about skills, routines, token usage, CI, or shipping | Turn wins into reusable, verified workflows |
| `stuck` | Looping or stalling, repeated retries, burning tokens, "done" claims without proof, broken connector or auth errors, sloppy output | Stop the bleed, narrow scope, demand proof |

If the signals conflict, treat the user as `stuck` first: recovery beats optimisation.

## 2. Run the diagnostic

If the repository is available, run the CLI:

```bash
python3 scripts/field_check.py diagnose --prompt "<the user's prompt>" --level <newcomer|avid|stuck>
python3 scripts/field_check.py diagnose --file <prompt.txt> --json
python3 scripts/field_check.py checklist --level <newcomer|avid|stuck>
```

Exit `0` = ready, `1` = needs tightening, `2` = usage error. Score is 0-100; ready means score >= 80 and no blocking issue.

The CLI automatically accepts short, single-goal everyday questions and lookups as quick asks (100/100, ready). If the output says `mode: quick ask`, tell the user to send the question as is; do not require a build-task rewrite. Build tasks keep the full scoring.

Without the CLI, check the five failure modes by hand:

| Failure mode | Detected when | Fix |
|---|---|---|
| Vague hype / unbounded goal | Outcome wishes ("make money", "go viral", "fix everything") | Replace with one concrete artifact and one check |
| Missing deliverable | No file, path, or artifact named | Name the exact artifact and its path |
| Missing verification criterion | No command, test, exit code, or acceptance criterion | State how success is checked and ask to see the output |
| Missing stop / safety boundary | No retry limit, budget, do-not-touch list, or confirm-before rule; "don't stop until it works" | Add a hard stop and a list of things not to change |
| Multi-goal bundling | Three or more distinct asks in one prompt | Split into one artifact per prompt, verified in sequence |

## 3. Propose a tightened prompt

Offer a rewrite in this shape, filled in from what the user actually wants:

```text
Goal (one artifact): <single file, script, doc, or workflow>
Inputs: <files, data, or context the bot may use>
Deliverable: <exact path>
Verification: run <exact command>; success = exit code 0 and <visible property>. Show me the output.
Stop rule: at most <N> attempts; do not modify <paths>; ask before any push, post, send, or delete.
```

Keep the user's intent and wording at full strength; only add the scope, the check, and the boundary.

## 4. Segment playbooks

**Newcomers - first 15 minutes**
1. One artifact per prompt.
2. Name the exact verification check.
3. Never ask for vague magic ("make $10k"); ask for a testable script, doc, or workflow.

**Avid users - scale without noise**
1. Save a win that repeated twice as a `SKILL.md` with its verification gate written in.
2. Use event-driven routines (trigger on change) instead of polling spam.
3. Budget tokens: pipe verbose logs through a budget wrapper such as `token-budget-autopilot`.
4. Run executable truth gates (`truth-gate-kit`) so docs match the live build before shipping.

**Stuck users - 60-second reset**
1. Stop the current run before sending another message.
2. Looping or stalling -> narrow the scope and add a hard stop rule.
3. Token burn -> pipe verbose logs through a budget wrapper; ask for summaries plus exit codes.
4. Silent "done" claims -> require the exit code and the artifact path as proof.
5. Broken connector -> check authentication first; never improvise workarounds or read credentials.
6. Sloppy output -> restate the deliverable and the exact check, then re-run once.

## 5. Report back

Tell the user: their segment, the readiness score, each detected issue with its fix, the tightened prompt, and the verification gate. Never report a task as done without the verification output.

## Community help

Stuck on setup, loops, or workflows? Questions or feedback? Leave a reply to **@Frohmanian** on X or open a GitHub issue. This applies to every segment: newcomers onboarding, avid users building something ambitious, and anyone whose bot is stuck.
