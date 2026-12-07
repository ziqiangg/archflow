---
name: drawing-architecture
description: Draws a component and data flow diagram of a software system with archflow. Traces facts from the code into facts.yaml, asks content and style questions, writes the YAML spec, renders it, lints it, reviews crops and runs the rebuild test. Use when the user asks for an architecture diagram, a data flow figure, a picture of how a service works, or a diagram another engineer could rebuild the system from.
allowed-tools: Bash(archflow *) Read Write Edit Glob Grep
---

# Drawing an architecture diagram

Needs the `archflow` command (see the README's setup). If `archflow --help` fails, stop and ask the user to install it.

The goal: a figure from which an independent reader could rebuild the system. Every box, arrow and
label traces to a line of code.

Copy this checklist into your reply and tick it as you go:

```
- [ ] 1. Facts traced into facts.yaml, each with file:line
- [ ] 2. Content round answered (scope, frame, what to leave out)
- [ ] 3. Style round answered (theme, direction, legend, tags, parameter groups, variants)
- [ ] 4. spec.yaml written
- [ ] 5. render, check, trace, crops run
- [ ] 6. Every finding fixed, step 5 repeated until clean
- [ ] 7. Rebuild test run (testing-rebuildability skill)
- [ ] 8. Result shown for approval
```

## 1. Trace facts

Read the code the figure covers. Write `facts.yaml` next to the spec, one fact per behaviour a reader
must recover: each input, step, decision and its branches, store and its tables, limit, retry, and
where every result goes. Each fact gets `source: path/file.py:line` and `expect:` phrases the figure
must contain. Format: the "Facts file for trace" section of `${CLAUDE_PLUGIN_ROOT}/docs/spec-reference.md`.

Re-open each cited line before you rely on it. Never cite a line you have not read.

## 2 and 3. Clarification rounds

Ask in batched rounds. Each question explains what it changes, gives options, a recommendation and
the cost of each. The question bank is in [references/rounds.md](references/rounds.md).

## 4. Write the spec

Start from `${CLAUDE_PLUGIN_ROOT}/examples/order-service/spec.yaml`. Rules:
- Place stores with `beside:` next to the step that uses them.
- Decisions name settings, never values. List each setting under `parameters`.
- Arrows point the way data moves. CRUD arrows use `kind: create|read|update|delete`.
- Use every variant the code has: N-way decisions, loops, merges, a result bus, lanes, ports.
- Keep the canvas near square: balance column heights.

Keys and kinds: `${CLAUDE_PLUGIN_ROOT}/docs/spec-reference.md`.
Writing rules: `${CLAUDE_PLUGIN_ROOT}/docs/style-guide.md`.

## 5 and 6. Render, check, fix, repeat

```
archflow render spec.yaml -o figure.svg --png figure.png
archflow check spec.yaml
archflow trace spec.yaml facts.yaml
archflow crops figure.svg --out crops
```

Then read every crop PNG. Fix each problem in the spec, never by editing the SVG. Repeat step 5 until
`check` reports `0 error(s), 0 warning(s)`, `trace` reports `0 missing`, and the crops show nothing wrong
(use the reviewing-diagrams skill's checklist).

Common fixes:
- AF13 label-on-line: shorten the label or move the elements so the line has a longer free segment.
- AF09 aspect: move items to another column or add a column.
- AF14 formula-wrapped: widen the column, give the component a smaller `side_width`, or split the line.
- A long detour: reorder columns so linked elements are neighbours, or add a `via:` hint.

## 7. Rebuild test

Run the testing-rebuildability skill. Every lost fact becomes a figure fix; go back to step 5.

## 8. Approval

Show the PNG path, the check and trace summaries, and the rebuild score. Wait for the user's yes.
