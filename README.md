# archflow

Draws architecture "component and data flow" diagrams from a YAML spec, and checks them: a linter for
the writing and layout rules, a trace that proves every fact from the code is in the figure, and crops
for visual review. Claude Code skills drive the whole loop on your own project.

An example drawn with archflow: an invented order service, from its
[spec](examples/order-service/spec.yaml) and [facts](examples/order-service/facts.yaml).

![Order service example, drawn with archflow](examples/order-service/order-service.png)

To work on archflow itself, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Install

You need Python 3.11 or later, and Google Chrome or Microsoft Edge for PNG output and crops. You do
not clone this repo: install the command, then the Claude Code skills.

1. Install the `archflow` command, isolated from your project's own packages, with
   [pipx](https://pipx.pypa.io) or [uv](https://docs.astral.sh/uv/):

   ```
   pipx install "archflow[png] @ git+https://github.com/ziqiangg/archflow"
   # or
   uv tool install "archflow[png] @ git+https://github.com/ziqiangg/archflow"
   ```

   Check it with `archflow --help`. The `png` extra adds playwright, which drives your installed
   Chrome or Edge, so no browser download is needed.

2. Install the skills in Claude Code:

   ```
   /plugin marketplace add ziqiangg/archflow
   /plugin install archflow@archflow
   ```

   This adds three skills: `drawing-architecture`, `reviewing-diagrams` and `testing-rebuildability`.

## Use it on your project

Open Claude Code in your project and ask, for example, "draw the architecture of the order service in
this repo". The drawing skill traces facts from your code into a `facts.yaml`, asks you about scope
and style, writes the spec, renders it, lints it, reviews the crops and runs the rebuild test. Your
spec and figures stay in your project.

You can also run the command yourself:

```
archflow render diagram.yaml -o diagram.svg --png diagram.png
archflow check  diagram.yaml
archflow trace  diagram.yaml facts.yaml
archflow crops  diagram.svg --out crops --rows 3 --cols 3
```

| Command | Does | Exit code |
|---|---|---|
| `render spec [-o svg] [--png png] [--scale n] [--theme yaml]` | writes the SVG, and the PNG with `--png` | 0, or 2 on a spec error |
| `check spec [--strict]` | lints the spec and its layout (rules AF01 to AF17) | 1 on errors, or on warnings with `--strict` |
| `trace spec facts [-v]` | checks every fact in facts.yaml appears in the spec | 1 when a fact is missing |
| `crops svg [--out dir] [--rows n] [--cols n] [--scale n]` | screenshots overlapping tiles | 0 |
| `questions facts [-o json]` | writes the blind rebuild-test questions | 0 |
| `grade facts answers [--worklist json] [--merge json] [--pass x]` | grades the blind answers | 1 below the pass mark |

Spec errors name the YAML path, such as `connectors[3].to: "s.missing" is not a table of s`.

## Docs

- [docs/spec-reference.md](docs/spec-reference.md): every element kind and key.
- [docs/theme-reference.md](docs/theme-reference.md): colours, shapes and line styles per kind.
- [docs/style-guide.md](docs/style-guide.md): the writing and layout rules `check` enforces.
- [examples/order-service](examples/order-service): a spec that uses every kind, with its facts file.

## Update or remove

```
pipx upgrade archflow                  # or: uv tool upgrade archflow
claude plugin marketplace update archflow
claude plugin update archflow@archflow

pipx uninstall archflow                # or: uv tool uninstall archflow
claude plugin uninstall archflow@archflow
```

## Licence

MIT. See [LICENSE](LICENSE).
