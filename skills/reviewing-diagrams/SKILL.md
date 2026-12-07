---
name: reviewing-diagrams
description: Reviews a rendered archflow architecture diagram for visual and content problems. Crops the figure into overlapping tiles, walks a neutral checklist over every tile, and reports each finding by tile and element with a suggested spec fix. Use when the user asks to review, proofread or check a diagram before sharing it, or as the crop review step of drawing an architecture diagram.
allowed-tools: Bash(archflow *) Read Glob Grep
---

# Reviewing a diagram

Needs the `archflow` command (see the README's setup). If `archflow --help` fails, stop and ask the user to install it.

This skill reads and reports. It changes no file.

Copy this checklist and tick it as you go:

```
- [ ] 1. archflow check (and trace, when facts.yaml exists) run
- [ ] 2. Crops made
- [ ] 3. Every crop read against the checklist
- [ ] 4. Whole-figure questions answered
- [ ] 5. Findings reported by location
```

## 1. Lint

```
archflow check spec.yaml
archflow trace spec.yaml facts.yaml
```

Copy every finding into the report as is.

## 2. Crops

```
archflow crops figure.svg --out crops --rows 3 --cols 3
```

Use more rows and columns for a large figure, so text is readable in each tile. Files are named
`crop_r<row>c<col>.png`.

## 3. Read every crop

Open each crop with Read. Apply the tile checklist in
[references/checklist.md](references/checklist.md). Note each problem with its crop name and the
element or label it concerns.

## 4. Whole figure

Answer the figure questions in the same checklist: where each result goes, what side outputs each step
has, which counters or stores each step changes. Each answer must be readable from the figure alone.

## 5. Report

One line per finding: `crop_r2c3 | intake step 4 | label "timed out" overlaps the retry arrow | fix: shorten the label`.
Say "no findings" only when every item passed in every crop. After fixes, run the review again.
