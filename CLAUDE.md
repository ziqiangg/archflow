# archflow rules

Each rule is checkable; the command in brackets checks it.

## Code

- Python 3.11+. The only runtime dependency is pyyaml; playwright is the `png` extra; pytest is `dev`.
- Modules live in `src/archflow/`, one concern each: textfit, theme, svg, spec, blocks, node, store,
  flow, flow_lr, layout, route, legend, render, check, trace, questions, grade, cli.
- Spec errors name the YAML path of the bad value. [pytest tests/test_spec.py]
- Measure, then place: draw an element on a scratch canvas at (0, 0), then shift it into place.
- Text that must stay readable goes in the late halo layer, drawn last.
- Colours, shapes and line styles come from the theme YAML, not from module code.
- New element kind: add it to the theme, spec validation, the legend, docs/spec-reference.md,
  docs/theme-reference.md, the example spec, and a test.
- New lint rule: add an AF id, `_bad.yaml` and `_good.yaml` under tests/lint/, and a line in
  docs/style-guide.md. [pytest tests/test_check_trace_legend.py]

## Output

- The golden SVG changes only on purpose: regenerate with `ARCHFLOW_UPDATE_GOLDEN=1 pytest`, then
  re-render the example SVG and PNG. [pytest]
- The example passes clean: `archflow check examples/order-service/spec.yaml` reports 0 errors and
  0 warnings, and `archflow trace` reports 0 missing.
- After any change to layout or routing, render the example PNG, run `archflow crops`, and read every
  crop before calling the change done.

## Content

- The example describes an invented order service. No real project, product or customer names appear
  in the repo.
- Every fact in facts.yaml carries `source: file:line`. [archflow trace]
- One home per fact: kinds and keys in spec-reference.md, theme keys in theme-reference.md, rules in
  style-guide.md. README (using archflow) and CONTRIBUTING.md (changing it) link to them and do not
  repeat them.

## Skills

- Frontmatter has only name, description and allowed-tools. Names are gerund, lowercase, hyphenated.
- Descriptions are third person and at most 1,024 characters. SKILL.md stays under 500 lines.
- References sit one level below SKILL.md; any over 100 lines starts with a table of contents.
- Skills live in `skills/<name>/` and ship as the plugin in `.claude-plugin/`; they run in the
  user's project, not in this repo. [claude plugin validate .]
- Paths use forward slashes. Skills call the `archflow` command, never a script by path, and point
  at docs as `${CLAUDE_PLUGIN_ROOT}/docs/<file>`.
- Each skill has a copyable checklist, a check-fix-repeat loop and three eval prompts in `evals/`.

## Git

- Commit only after the user's yes. Never commit `.venv/`, `crops/` or `examples/private/`.
