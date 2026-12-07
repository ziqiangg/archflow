# Style guide

The yardstick: an independent reader could rebuild the system from the picture alone. These rules
serve that. `archflow check` enforces the ones a program can check; the rule id follows each.

## Contents
- [Writing](#writing)
- [Boxes](#boxes)
- [Lines and labels](#lines-and-labels)
- [Layout](#layout)
- [Colour and legibility](#colour-and-legibility)
- [Rules checked by archflow check](#rules-checked-by-archflow-check)
- [Rules for people](#rules-for-people)

## Writing

- No ";" as a delimiter. Split into separate lines, items or detail entries. (AF05)
- Decisions name the setting, never its value: "total within approval_limit?", not "total < 500?".
  List every setting under `parameters`. (AF06)
- Formulas and code are not wrapped when they fit. When one does not fit, widen the column or split it
  where a reader would. (AF14)
- Action labels start with a verb: "Save the order", not "Order saving".
- One fact per line. Short phrases, no filler.
- Every term the reader needs is either plain English or defined under `terms`. Every listed parameter
  and term is used. (AF08)

## Boxes

- No orphan boxes: every box has an arrow, a reference or a note link. (AF12)
- Boxes are sized to their content. Do not force a wide box around a short title. (AF16)
- Text stays inside its box. (AF02)
- Boxes, frames and the legend never overlap. A boundary frame never covers an element that is not in
  it. (AF01)

## Lines and labels

- No arrow ends on nothing. Every port has a connector. Nothing in a flow is unreachable. (AF03)
- Lines go around boxes, never through them. (AF04)
- Labels sit beside lines, never on them. (AF13)
- Every CRUD arrow carries its word: Create, Read, Update or Delete. (AF07)
- Arrows point the way the data moves: a Read arrow points from the store to the reader.
- Label what an arrow carries, as a noun phrase ("order", "charge and result").
- Lines that cross without joining get a gap. Archflow draws these.
- Every outcome a control point lists ("Actions: Block, Hold for review, Pass and record") shows where
  it goes: a line leaving the control point, or a branch of the decision right after an inline one,
  whose label starts with the outcome's first word ("blocked", "pass..."), or a note about the control
  point that says it. (AF17)

## Layout

- Near-square: the canvas ratio stays near the theme's `aspect`. Move items between columns or split a
  tall column. (AF09)
- Fill the canvas: boxes cover a fair share of it. Use `beside:` to bring stores next to the step that
  uses them. (AF10)
- Stores go beside the step that reads or writes them.
- The main path reads top to bottom, then left to right across columns.

## Colour and legibility

- Colour is never the only cue. Kinds differ by shape, line style or weight, and CRUD arrows carry
  words. (AF15)
- Text is large enough and contrasts with its background. (AF11)

## Rules checked by archflow check

| Id | Level | Rule |
|---|---|---|
| AF01 | error | overlap |
| AF02 | error | text-overflow |
| AF03 | error | dangling-arrow |
| AF04 | error | line-through-box |
| AF05 | error | semicolon |
| AF06 | error | value-in-decision |
| AF07 | error | crud-word |
| AF08 | warning | unused-legend |
| AF09 | warning | aspect |
| AF10 | warning | empty-area |
| AF11 | warning | legibility |
| AF12 | error | orphan-box |
| AF13 | error | label-on-line |
| AF14 | warning | formula-wrapped |
| AF15 | error | colour-only |
| AF16 | warning | box-fit |
| AF17 | warning | control-outcome |

`archflow check` exits 1 on any error, and with `--strict` on any warning. `tests/lint/` holds one
failing and one passing spec per rule.

## Rules for people

Not checkable, so check them in review (see the reviewing-diagrams skill):
- Every outcome of a flow is visible: where each result goes, and what each end means.
- Every store shows the tables or items a reader needs to follow the arrows.
- A counter, limit or retry names what it counts and what it does not.
- Nothing in the figure contradicts the code it was traced from.
