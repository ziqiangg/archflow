# Clarification rounds

Ask each round as one batch. For every question say what it changes in the figure, list the options,
recommend one and give the cost of each.

## Content round

1. Scope: which entry point to which outcome? Options: one request end to end (recommended, readable);
   the whole service (more boxes, needs more columns); one component in depth.
2. Frame: which boundary shows the unit the figure is about, such as one request, one job or one
   session? A `scope` boundary around it makes "per request" visible.
3. Leave out: logging, metrics, retries inside libraries, admin paths. Each left-out item is one
   line in a note or nothing; say which.
4. Stores: show tables and columns (recommended when arrows read or write specific tables), or only
   the store name.
5. Cross-figure links: which parts belong in another figure (drawn as a `ref` box)?

## Style round

1. Theme: default, or a theme file (colours, fonts, line styles per kind).
2. Flow direction: top-down (recommended for flows with side branches) or left-to-right (short flows).
3. Legend placement: auto (recommended), bottom, right or left.
4. Tag kinds: which facts each box carries as a tag, such as the table it writes or the event it emits.
   Name the prefix and meaning for each.
5. Parameter groups: who sets each setting, such as operator and developer. Group names appear in
   the legend.
6. Variants: confirm the decisions with more than two branches, loops, merges, buses, parallel lanes
   and ports the code has, so none is drawn as a simpler shape.
7. Labels: rename any legend wording (`labels:`), such as "control point" to "check point".
