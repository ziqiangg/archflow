# archflow

Draws architecture "component and data flow" diagrams from a YAML spec, and checks them: a linter for
the writing and layout rules, a trace that proves every fact from the code is in the figure, and crops
for visual review.

![Order service example](examples/order-service/order-service.png)

## Setup

Needs Python 3.11 or later. PNG output and crops need Google Chrome or Microsoft Edge installed.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS, Linux
pip install -e ".[png,dev]"
```

`pyyaml` is the only runtime dependency. The `png` extra adds playwright, which drives your installed
Chrome or Edge, so no browser download is needed. The `dev` extra adds pytest.

## Usage

```
archflow render examples/order-service/spec.yaml -o out.svg --png out.png
archflow check  examples/order-service/spec.yaml
archflow trace  examples/order-service/spec.yaml examples/order-service/facts.yaml
archflow crops  out.svg --out crops --rows 3 --cols 3
```

| Command | Does | Exit code |
|---|---|---|
| `render spec [-o svg] [--png png] [--scale n] [--theme yaml]` | writes the SVG, and the PNG with `--png` | 0, or 2 on a spec error |
| `check spec [--strict]` | lints the spec and its layout (rules AF01 to AF17) | 1 on errors, or on warnings with `--strict` |
| `trace spec facts [-v]` | checks every fact in facts.yaml appears in the spec | 1 when a fact is missing |
| `crops svg [--out dir] [--rows n] [--cols n] [--scale n]` | screenshots overlapping tiles | 0 |

Spec errors name the YAML path, such as `connectors[3].to: "s.missing" is not a table of s`.

## Docs

- [docs/spec-reference.md](docs/spec-reference.md): every element kind and key.
- [docs/theme-reference.md](docs/theme-reference.md): colours, shapes and line styles per kind.
- [docs/style-guide.md](docs/style-guide.md): the writing and layout rules `check` enforces.
- [examples/order-service](examples/order-service): a spec that uses every kind, with its facts file.

## Claude Code skills

`.claude/skills/` holds three skills: `drawing-architecture` (facts to finished figure),
`reviewing-diagrams` (crop review) and `testing-rebuildability` (trace plus a blind rebuild test).

## Tests

```
pytest
```

The golden test compares the example's SVG byte for byte. After an intended change to the output,
regenerate it with `ARCHFLOW_UPDATE_GOLDEN=1 pytest`, then re-render the example.

## Licence

MIT. See [LICENSE](LICENSE).
