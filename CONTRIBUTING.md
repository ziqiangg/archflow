# Working on archflow

For using archflow on your own project, see the [README](README.md). This page is for changing
archflow itself. The rules for changes are in [CLAUDE.md](CLAUDE.md).

## Layout

| Folder | Holds |
|---|---|
| `src/archflow/` | the `archflow` package: engine, linter, trace, CLI, default theme |
| `skills/` | the Claude Code skills, shipped as the plugin in `.claude-plugin/` |
| `docs/` | spec, theme and style references; the skills read them from the installed plugin |
| `examples/order-service/` | an invented example that uses every kind |
| `tests/` | unit tests, lint fixtures (`tests/lint/`) and the golden SVG |

## Setup

Needs Python 3.11 or later, and Chrome or Edge for PNG output.

```
git clone https://github.com/ziqiangg/archflow
cd archflow
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS, Linux
pip install -e ".[png,dev]"
```

`pyyaml` is the only runtime dependency. The `dev` extra adds pytest.

## Tests and checks

```
pytest
archflow check examples/order-service/spec.yaml
archflow trace examples/order-service/spec.yaml examples/order-service/facts.yaml
```

The golden test compares the example's SVG byte for byte. After an intended change to the output,
regenerate it with `ARCHFLOW_UPDATE_GOLDEN=1 pytest`, then re-render the example:

```
archflow render examples/order-service/spec.yaml -o examples/order-service/order-service.svg --png examples/order-service/order-service.png
```

## Trying the skills from a clone

Load the plugin from your clone without installing it:

```
claude --plugin-dir .
```

Before pushing a change to the plugin files, run `claude plugin validate .`.
