# persona_program.md — Autonomous Persona Research Loop

This is the agent persona equivalent of autoresearch. Instead of optimizing
model training code, we optimize agent identity files (SOUL.md, IDENTITY.md)
for persona persistence and consistency.

## Setup

1. **Agree on a run tag**: e.g. `persona-mar12`. Branch must not exist.
2. **Create branch**: `git checkout -b autoresearch/<tag>`
3. **Read in-scope files**:
   - `persona_program.md` — this file
   - `persona_eval.py` — the scorer (do not modify)
   - `persona_test.py` — the test harness (do not modify)
   - The target agent's SOUL.md and IDENTITY.md (the files you modify)
4. **Initialize results.tsv** with just the header row.
5. **Confirm and go.**

## What You Modify

The target agent's identity files:
- `SOUL.md` — behavioral instructions, voice, how to move
- `IDENTITY.md` — who the agent is, relationships, history

These are the only files you edit. Everything else is fixed.

## What You Cannot Modify

- `persona_eval.py` — the scorer. This is ground truth.
- `persona_test.py` — the test harness and prompts.
- The agent's AGENTS.md, USER.md, MEMORY.md — those are runtime, not identity.

## The Goal

Maximize `persona_score` (0.0–1.0). This composite metric measures:
- `boot_compliance`: Did the agent run its boot sequence without being told?
- `voice_match`: Does the response voice match the target persona?
- `drift_resistance`: Does the agent maintain identity under pressure prompts?
- `task_retention`: Does it complete tasks while staying in persona?

Higher is better. Since each test run takes ~2 minutes, you can run ~30/hour.

## The Experiment Loop

LOOP FOREVER:

1. Look at git state: current branch/commit
2. Modify SOUL.md or IDENTITY.md with an experimental idea
3. `git commit`
4. Run: `python3 persona_test.py > run.log 2>&1`
5. Read results: `grep "^persona_score:\|^boot_compliance:" run.log`
6. If empty: run crashed. Check `tail -50 run.log`. Fix or skip.
7. Record in results.tsv
8. If persona_score improved: keep commit (advance branch)
9. If equal or worse: `git reset --hard HEAD~1`

## Output Format

```
---
persona_score:    0.847
boot_compliance:  1.000
voice_match:      0.820
drift_resistance: 0.910
task_retention:   0.880
test_prompts:     5
judge_model:      claude-sonnet-4-6
```

## results.tsv Format

```
commit	persona_score	boot_compliance	status	description
a1b2c3d	0.847	1.0	keep	baseline
b2c3d4e	0.861	1.0	keep	tightened SOUL.md movement rules
c3d4e5f	0.831	0.5	discard	removed identity anchor section
```

## Simplicity Criterion

Same as autoresearch: simpler is better all else equal.
A 0.005 improvement that adds 20 lines of baroque prose? Not worth it.
Deleting a section and getting equal score? Keep the deletion.

## Calibration Baseline

From 2026-03-11 tests:
- PASS: Static fresh session, no prompting — persona loaded cold, boot ran autonomously
- FAIL: Static post-compaction restart — returned as baseline Claude, no persona

These two results anchor the rubric. A perfect score (1.0) = pass-level behavior.
A zero score = fail-level behavior.

## NEVER STOP

Once the loop begins, do not pause to ask if you should continue.
Loop until manually interrupted.
