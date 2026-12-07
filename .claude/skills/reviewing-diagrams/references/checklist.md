# Review checklist

## Each crop

- Text: no text overlaps other text, a line or a box border; no text is cut off; nothing is too small
  to read at the crop's scale.
- Arrows: each arrow has a head at the correct end; no arrow passes through a box; crossings show a gap;
  no two lines run on top of each other; no arrow ends in empty space.
- Labels: each arrow label sits beside its own line and cannot be read as belonging to another.
- Boxes: no box overlaps another; boundary frames do not cut through boxes; frame labels are readable.
- Flow: every decision has a labelled exit for each branch; loops show where they return; ends are
  marked.
- Stores: table names and key columns are readable; relation lines end at the right rows.
- Colour: kinds are told apart by shape or line style, not only colour.

## Whole figure

- Where each result goes: for every step and decision branch, the figure shows the next step, the end
  or the store it writes.
- Side outputs: every write, emitted event, log or notification a step makes has an arrow or a tag.
- Counters and stores: for each store, the figure shows which steps create, read, update and delete in it.
- Settings: each decision names the setting it compares against, and the legend lists the setting.
- Legend: lists every kind used, and nothing unused.
- Balance: the canvas is near square and has no large empty area.
