# Theme reference

A theme styles kinds, never single elements. The default theme is
`src/archflow/themes/default.yaml`. A theme file holds only what it changes:

```yaml
kinds:
  action: {fill: "#F8F9FA", radius: 6}
  create: {stroke: "#B02525"}
  trust: {dash: "16 6"}
tags:
  writes: "#0B7285"
global:
  spacing: 52
  legend: right
```

Use it with `theme: my-theme.yaml` in the spec, or `--theme my-theme.yaml` on the command line.
A spec's `settings:` override `global` values for that spec only.

## Contents
- [Sections](#sections)
- [Per kind](#per-kind)
- [Kinds](#kinds)
- [Global settings](#global-settings)
- [Legibility checks](#legibility-checks)

## Sections

| Section | Holds |
|---|---|
| `fonts` | `sans` and `mono` font families |
| `colors` | named colours: `dark`, `muted`, `tech_text`, `background`, `halo`, `table_head`, `table_line`, `legend_line` |
| `global` | layout settings, see below |
| `defaults` | values every kind starts from |
| `kinds` | per-kind styles |
| `tags` | tag colour per tag kind |
| `tag_palette` | colours for tag kinds the theme does not name, in order |
| `legend` | default legend wording per kind (a spec renames with `labels:`) |
| `legend_groups` | default group titles |

Unknown sections and unknown kinds are errors.

## Per kind

| Key | Values |
|---|---|
| `shape` | boxes: `rect`, `parallelogram`, `pentagon`, `gate`, `double`, `folded`, `pill`, `diamond`; stores: `cylinder`, `cylinder2`, `cylinder3`, `page`, `pipe`, `stack`; also `frame`, `arrow`, `dot`, `bullseye`, `bar` |
| `fill`, `stroke` | colours |
| `dash` | `solid`, `dashed`, `dotted`, `dashdot`, or a pattern such as `"6 3"` |
| `width` | line width in px |
| `radius` | corner radius |
| `font` | `sans` or `mono` |
| `font_size`, `title_size` | px |
| `text` | colour name for the kind's text (`dark`, `muted`, ...) |
| `head` | arrows: `triangle`, `open`, `crow`, `none` |
| `head_size` | arrowhead size in px; heads use `userSpaceOnUse`, so they keep their size at any line width |
| `word` | CRUD arrows: the word written on the line |

## Kinds

- Boxes: `input`, `component`, `control`, `output`, `external`, `panel`, `note`, `ref`.
- Flow: `action`, `tech`, `decision`, `result`, `start`, `end`, `bar`.
- Boundaries: `process`, `trust`, `network`, `scope`.
- Stores: `relational`, `key_value`, `document`, `vector`, `queue`, `blob`, `cache`.
- Arrows: `data`, `control_flow`, `create`, `read`, `update`, `delete`, `reference`, `note_link`;
  `async` sets the head used for asynchronous connectors.

## Global settings

| Key | Default | Meaning |
|---|---|---|
| `spacing` | 46 | gap between stacked items |
| `gutter` | 56 | smallest gap between columns |
| `lane` | 12 | router grid step, so parallel lines are at least this far apart |
| `margin` | 24 | canvas margin |
| `aspect` | 1.0 | target width / height |
| `aspect_tolerance` | 0.6 | check warns outside `aspect / (1 + t)` to `aspect * (1 + t)` |
| `canvas_width` | null | smallest canvas width |
| `legend` | auto | auto, bottom, right or left |
| `legend_width` | 420 | width of one legend column |
| `direction` | top-down | default flow direction: top-down or left-to-right |
| `min_font` | 13 | check warns on smaller text |
| `min_contrast` | 4.5 | WCAG contrast ratio for text |
| `min_fill` | 0.30 | check warns when boxes cover less of the canvas |

## Legibility checks

`archflow check` reads the theme too:
- AF11: any text smaller than `min_font`; dark or muted text on a kind's fill below `min_contrast`;
  CRUD label colours and tag colours on white below `min_contrast`.
- AF15: two used kinds that look alike apart from colour. A kind's look is its shape, dash pattern,
  line weight (thin under 1.8, normal under 2.8, thick), head and font. CRUD arrows are exempt because
  each carries its word.
