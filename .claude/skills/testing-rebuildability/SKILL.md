---
name: testing-rebuildability
description: Tests whether an architecture diagram lets a reader rebuild the system. Layer 1 runs archflow trace to prove every traced fact is in the spec text. Layer 2 gives a fresh agent only the rendered PNG and questions made from facts.yaml, grades the answers by exact phrases, has a separate grader agent judge the misses by meaning, and lists every lost fact. Use after drawing or changing an archflow diagram, or when the user asks whether a figure is complete, rebuildable or good enough to hand over.
allowed-tools: Bash(archflow *) Bash(python "${CLAUDE_SKILL_DIR}/scripts/questions.py" *) Bash(python "${CLAUDE_SKILL_DIR}/scripts/grade.py" *) Read Write Glob Grep Agent
---

# Testing rebuildability

Use this skill inside the archflow repo: it runs the `archflow` command and links to the repo's docs.

Copy this checklist and tick it as you go:

```
- [ ] 1. Layer 1: archflow trace reports 0 missing
- [ ] 2. Questions written from facts.yaml
- [ ] 3. Blind agent answered from the PNG only
- [ ] 4. Exact pass run, misses written to misses.json
- [ ] 5. Grader agent judged each miss; merged final score
- [ ] 6. Each lost fact turned into a figure fix, test repeated until the score passes
```

## 1. Layer 1: trace

```
archflow trace spec.yaml facts.yaml -v
```

Every fact must be found. A missing fact means the spec text lacks a phrase: fix the spec, re-render,
run again. Layer 1 proves the words are present, not that a reader can follow them.

## 2. Questions

```
python "${CLAUDE_SKILL_DIR}/scripts/questions.py" facts.yaml -o questions.json
```

Each fact becomes a question: its `question` key, or the fact sentence with the `expect` phrases
blanked. The script reports facts that need a `question` key; add one and run it again.

## 3. Blind answers

Start a fresh agent. Give it only the PNG path and `questions.json`. Never give it the spec, facts.yaml,
the code or your own notes. The prompt is in [references/blind-prompt.md](references/blind-prompt.md).
It writes `answers.json` in the one form both scripts use:
`{"answers": [{"id": "F01", "answer": "..."}]}`. (`grade.py` also reads a plain `{"F01": "..."}`
mapping and ignores any other key, such as an outline.)

## 4. Exact pass

```
python "${CLAUDE_SKILL_DIR}/scripts/grade.py" facts.yaml answers.json --pass 0.9 --worklist misses.json
```

It prints each answer that lacks an expected phrase, the exact score, and writes those misses to
`misses.json`: a list of `{"id", "fact", "expected", "answer"}`. Exact matching undercounts: a right
answer in other words is still a miss here.

## 5. Grader agent and final score

Skip this step when `misses.json` is empty. Otherwise start another fresh agent: not the blind agent,
and not you, the author of the figure. Give it only `misses.json` and this prompt:

```
Read <misses.json path>. For each entry, decide whether "answer" states the
same fact as "fact" (the "expected" phrases show what matters). Judge by
meaning, not wording. An answer that is vague, partial or adds a wrong claim
is lost. Write <verdicts.json path> as a JSON list of
{"id": "...", "verdict": "recovered" or "lost", "reason": "<one line>"},
one entry per miss. Open no other file. Then reply "done".
```

Then merge:

```
python "${CLAUDE_SKILL_DIR}/scripts/grade.py" facts.yaml answers.json --merge verdicts.json --pass 0.9
```

It prints each miss with its verdict and reason, the exact score and the final score. A miss with no
verdict stays lost. The final score is the result of the test.

## 6. Fix and repeat

For each lost fact, find why the reader lost it: text too small or hidden, an arrow that does not
show where a result goes, a setting named nowhere, a step drawn as a simpler shape. Fix the spec,
re-render, and run steps 1 to 5 again with new blind and grader agents. Stop when the final score
passes.

Report: the exact and final scores, each lost fact and its fix, and the PNG path.
