# Spec reference

An archflow spec is one YAML file. This page lists every key. The example in
`examples/order-service/spec.yaml` uses all of them.

## Contents
- [Top level](#top-level)
- [Columns and placement](#columns-and-placement)
- [Elements](#elements)
- [Flows inside a component](#flows-inside-a-component)
- [Decisions and branches](#decisions-and-branches)
- [Stores](#stores)
- [Connectors](#connectors)
- [References between stores](#references-between-stores)
- [Boundaries](#boundaries)
- [Tags, parameters and terms](#tags-parameters-and-terms)
- [Legend](#legend)
- [Facts file for trace](#facts-file-for-trace)
- [Error messages](#error-messages)

## Top level

| Key | Required | Meaning |
|---|---|---|
| `archflow` | no | spec format version, `1` |
| `title` | no | drawn top left, also the SVG `<title>` |
| `theme` | no | theme YAML, relative to the spec (see [theme-reference.md](theme-reference.md)) |
| `settings` | no | overrides of the theme's `global` values, such as `spacing` or `aspect` |
| `labels` | no | legend wording per kind, such as `control: check point` |
| `legend` | no | `title`, `placement` (auto, bottom, right, left) and `groups` (renamed group titles) |
| `tags` | no | tag kinds, see [below](#tags-parameters-and-terms) |
| `parameters` | no | named settings, in groups |
| `terms` | no | words the legend defines |
| `columns` | yes | where elements go |
| `elements` | yes | the boxes, by id |
| `connectors` | no | arrows between elements |
| `references` | no | links between tables of different stores |
| `boundaries` | no | frames around groups of elements |

Ids are letters, digits, `_` and `-`, starting with a letter or `_`.

## Columns and placement

Columns sit left to right. Each stacks its items top-down.

```yaml
columns:
  - id: stores          # optional
    width: 420          # optional; otherwise the widest content decides
    items:
      - sessions                                  # an element id
      - {id: orders_db, beside: intake.save}      # lowered so its centre lines up with a step
      - {id: notes, beside: intake, align: top}   # or its top
      - {row: [form, upload], widths: [2, 1]}     # elements side by side
      - {id: invoices, gap: 70}                   # more space above this item
```

- `beside:` takes any reference (an element, `component.step`, `store.table`). An item never moves up.
- Boxes without a flow are as wide as their content, up to the column width, and centred.
  Give an element `width: 300` or `width: full` to change that.
- Components with a flow take the full column (or row share) width.
- Gutters between columns grow with the connectors and boundary edges that pass through them.

## Elements

Every element has `kind` and, except notes, `title`. Optional for all: `tags`, `width`.

| Kind | Draws | Extra keys |
|---|---|---|
| `input` | parallelogram | `items` (bullets), `sub` (grey lines) |
| `component` | rounded box | `items` or `flow`; with a flow: `numbered`, `direction`, `side_width` |
| `panel` | dash-dot box, a group of steps | same as component |
| `control` | box with a gate bar: a control point | `checks` (what it checks), `actions` (list) |
| `output` | box with an arrow point | `items`, `sub` |
| `external` | double outline: a service or actor outside the system | `items`, `sub` |
| `note` | folded corner | `text` (lines), `about` (the element it explains) |
| `ref` | pill with ↗: another figure | `title` such as "Billing (see Figure 2)" |
| `store` | see [Stores](#stores) | |

## Flows inside a component

A `flow` is a list. Each entry has exactly one of these keys:

| Entry | Meaning | Other keys |
|---|---|---|
| `start: label` | the flow starts (filled dot) | `id` |
| `action: Verb first` | an action box | `id`, `text` (grey lines), `tech` (technical box lines), `detail` (ordered mix), `tags` |
| `control: Title` | an inline control point | `id`, `checks`, `actions` (one line), `tags` |
| `decision: "question?"` | a diamond | `id`, `branches`, `tags` |
| `end: outcome` | the flow ends (bullseye) | `id`, `text`, `tech`, `detail` |
| `parallel: [[...], [...]]` | lanes between fork and join bars | `labels` (one per lane); lanes hold actions and control points |

`detail` mixes, in order: plain strings (grey text), `{tech: [lines]}` (a white monospace box) and
`{tag: {kind: text}}`. A technical line that fits is never wrapped. One that does not fit is wrapped
with an indent and `check` warns (AF14).

Component keys for flows:
- `numbered: true` puts step numbers on actions and control points.
- `direction: left-to-right` lays the main line out horizontally. Right branches then go below,
  left branches above. Lanes need top-down.
- `side_width: {left: 220, right: 260}` fixes the side areas (default: sized to the side boxes).

Connectors reach into a flow with `component.step_id`. A connector to the component itself enters
at the first step (top centre); when a line of another kind already enters there, it comes down onto the
first step's top beside it. One from the component leaves from the last step, when the flow does not
end in an end node.

## Decisions and branches

```yaml
- decision: "payment result?"
  branches:
    - {label: paid}                                            # down: the next element
    - {label: declined, side: right, result: {title: Cancel the order, then: record}}
    - {label: timed out, side: left, loop: charge}             # back to an earlier element
    - {label: lost, side: right, port: to_support}             # out of the box
    - {label: unknown, side: right, end: {outcome: rejected, text: [logged]}}
    - {label: skip, side: left, merge: record}                 # down to a later element
```

- 2 to N branches. At most one goes `down` (no target key). Default sides: down, right, left, right, ...
- A side holds either one `loop` or `merge`, or any number of `result`, `end` and `port` branches,
  stacked on a trunk.
- `loop` names an earlier element (or `self`); `merge` names any later element, the next one included.
  A merge runs down a side lane and rejoins the main line just above its target.
- `result.then`: `self` (back to this decision), an earlier id (loop back) or a later id (merge down).
  Two or more results on one side with the same later `then` share a result bus.
- A `port` is a named exit; connect it with `from: component.port_name`. A port with no connector is an
  error (AF03).
- Actions widen into the side area when no line runs beside them.

## Stores

```yaml
orders_db:
  kind: store
  store: relational          # relational, key_value, document, vector, queue, blob, cache
  title: Orders
  scope: "one set of rows per order"   # italic line
  sub: ["orders database"]
  tables:                    # relational only
    - name: order
      columns: [{name: order_id, pk: true}, account_id, {name: total, type: decimal}]
    - name: order_line
      columns: [{name: order_id, pk: true, fk: order.order_id}, {name: line_no, pk: true}]
  relations:
    - {from: order, to: order_line, card: "1:n"}
```

- Primary key columns are underlined and bold. Foreign keys (`fk: table.column`, same store) are italic with ↗.
- `card` is `A:B`, each end one of `1`, `0..1`, `n`, `1..n`, `0..n`. The ends are drawn as crow's feet and
  the text is written beside the line. Adjacent tables are linked between them; others in a margin lane.
- Other store kinds list `items` (monospace lines), such as `"order:{id} -> state"`.

## Connectors

```yaml
connectors:
  - {from: form, to: intake, label: order}                         # data (default)
  - {from: timer, to: tracking, kind: control, label: poll}        # control: a trigger
  - {from: intake.record, to: events, async: true, label: order_status}
  - {from: intake.charge, to: payment, two_way: true, label: "charge and result"}
  - {from: intake.save, to: orders_db.order, kind: create}
  - {from: orders_db.shipment, to: tracking.match, kind: read}     # arrows point the way data moves
  - {from: a, to: b, via: [below:c, right:d]}                      # optional route hints
```

- `kind`: `data`, `control`, `create`, `read`, `update`, `delete`.
- CRUD arrows always carry their word ("Create" and so on), followed by `label` if given.
- `via:` entries are `left:`, `right:`, `above:` or `below:` an element id; the route passes there in order.
- References: an element, `component.step`, `component.port`, `store.table`, `store.table.column`.

## References between stores

```yaml
references:
  - {from: orders_db.order.account_id, to: accounts_db.account.account_id, card: "n:1"}
```

Drawn as a thin line with crow's-foot ends and the cardinality as its label.

## Boundaries

```yaml
boundaries:
  - {id: cloud, kind: trust, label: "Company cloud account", contains: [service, orders_db]}
  - {id: service, kind: process, label: "Order service", contains: [one_order, tracking]}
  - {id: one_order, kind: scope, label: "One checkout", contains: [intake]}
```

- `kind`: `process`, `trust`, `network`, `scope`. Each has its own line style.
- `contains` lists element and boundary ids. Nesting must be a tree.
- `shape: auto` (default) steps the bottom edge down per column, L-shaped or notched, when columns end at
  different heights; `shape: rect` keeps a rectangle.
- Space for each label is reserved above the first member in every column.

## Tags, parameters and terms

```yaml
tags:
  writes: {prefix: "writes:", meaning: "the table the box adds a row to"}
parameters:
  - group: Operator
    names: [approval_limit, review_window_h]
terms:
  - {term: Order line, text: "one product and its quantity within an order."}
```

Elements and flow entries take `tags: {writes: order}`. A tag sits on the title row, or on its own line when
the row is too narrow. Tag colours come from the theme. Decisions name settings from `parameters`
(AF06). Every listed parameter and term must be used somewhere (AF08).

## Legend

Generated. It lists only the kinds the diagram uses, grouped as Boxes, Flow, Arrows, Data stores, Tags,
Named parameters and Terms, under the `labels:` wording. It is placed in the free space that keeps the
canvas closest to the theme's aspect ratio, unless `legend.placement` says otherwise.

## Facts file for trace

```yaml
facts:
  - id: F01
    fact: "Orders above approval_limit wait for a reviewer."
    source: orders/intake.py:62          # file:line, or file:line-line
    expect: ["approval_limit", "Hold for review"]   # all in one element's text
    in: intake                           # optional: that element
    question: "What happens to an order above the approval limit?"   # optional: for the rebuild test
```

The rebuild test asks `question` when given; otherwise it blanks the `expect` phrases in `fact`.

`archflow trace spec.yaml facts.yaml` fails when any fact is missing.

## Error messages

Every spec error starts with its YAML path, such as
`connectors[3].to: "s.missing" is not a table of s` or `elements.intake.flow[4].branches[1].loop: ...`.
`archflow check` findings start with level, rule id and rule name; see [style-guide.md](style-guide.md).
