import os
import shutil

import pytest

from archflow.cli import main
from archflow.render import build
from archflow.spec import load
from conftest import EXAMPLE, GOLDEN

SPEC = os.path.join(EXAMPLE, 'spec.yaml')


def _browser_available():
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return any(os.path.exists(p) for p in (
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        '/usr/bin/google-chrome', '/usr/bin/microsoft-edge',
        '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')) or bool(shutil.which('google-chrome'))


def test_golden_svg():
    """The example renders byte for byte as the golden file.
    After an intended change: ARCHFLOW_UPDATE_GOLDEN=1 pytest tests/test_render_cli.py"""
    svg = build(load(SPEC)).svg
    path = os.path.join(GOLDEN, 'order-service.svg')
    if os.environ.get('ARCHFLOW_UPDATE_GOLDEN'):
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(svg)
    with open(path, encoding='utf-8') as fh:
        assert svg == fh.read()


def test_rendering_is_deterministic():
    assert build(load(SPEC)).svg == build(load(SPEC)).svg


def test_example_svg_in_the_repo_is_current():
    with open(os.path.join(EXAMPLE, 'order-service.svg'), encoding='utf-8') as fh:
        assert fh.read() == build(load(SPEC)).svg


def test_svg_draws_titles_last_with_a_halo():
    svg = build(load(SPEC)).svg
    body = svg.split('</defs>')[1]
    assert body.rstrip().endswith('</svg>')
    assert 'paint-order="stroke"' in body.splitlines()[-2]


def test_cli_render_check_trace(tmp_path, capsys):
    out = tmp_path / 'o.svg'
    assert main(['render', SPEC, '-o', str(out)]) == 0
    assert out.read_text(encoding='utf-8').startswith('<svg')
    assert main(['check', SPEC]) == 0
    assert 'check: 0 error(s), 0 warning(s)' in capsys.readouterr().out
    assert main(['trace', SPEC, os.path.join(EXAMPLE, 'facts.yaml')]) == 0
    assert '0 missing' in capsys.readouterr().out


def test_cli_reports_spec_errors_with_paths(tmp_path, capsys):
    p = tmp_path / 's.yaml'
    p.write_text('columns: [{items: [a]}]\nelements: {a: {kind: gadget, title: A}}\n')
    assert main(['check', str(p)]) == 2
    assert 'elements.a.kind' in capsys.readouterr().err


def test_cli_check_fails_on_errors(capsys):
    from conftest import LINT
    assert main(['check', os.path.join(LINT, 'AF05_bad.yaml')]) == 1


@pytest.mark.skipif(not _browser_available(), reason='needs playwright and Chrome or Edge')
def test_png_and_crops(tmp_path):
    png = tmp_path / 'o.png'
    assert main(['render', os.path.join(os.path.dirname(SPEC), '..', '..', 'tests', 'lint', 'AF05_good.yaml'),
                 '-o', str(tmp_path / 'o.svg'), '--png', str(png)]) == 0
    assert png.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
    assert main(['crops', str(tmp_path / 'o.svg'), '--out', str(tmp_path / 'c'), '--rows', '2', '--cols', '2']) == 0
    assert len(os.listdir(tmp_path / 'c')) == 4


def test_questions_and_grade_subcommands(tmp_path):
    from archflow.cli import main
    import json
    import os
    from conftest import EXAMPLE
    facts = os.path.join(EXAMPLE, 'facts.yaml')
    q = tmp_path / 'q.json'
    assert main(['questions', facts, '-o', str(q)]) == 0
    ids = [x['id'] for x in json.loads(q.read_text(encoding='utf-8'))]
    ans = tmp_path / 'a.json'
    ans.write_text(json.dumps({'answers': [{'id': i, 'answer': 'not shown'} for i in ids]}), encoding='utf-8')
    assert main(['grade', facts, str(ans), '--worklist', str(tmp_path / 'm.json')]) == 1


@pytest.mark.parametrize('argv', [
    ['render', 'no-such-spec.yaml'],
    ['check', 'no-such-spec.yaml'],
    ['trace', 'no-such-spec.yaml', 'no-such-facts.yaml'],
    ['crops', 'no-such-figure.svg'],
    ['questions', 'no-such-facts.yaml'],
    ['grade', 'no-such-facts.yaml', 'no-such-answers.json'],
])
def test_missing_file_is_one_line_error(argv, tmp_path, monkeypatch, capsys):
    from archflow.cli import main
    monkeypatch.chdir(tmp_path)
    assert main(argv) == 2
    err = capsys.readouterr().err
    assert err.startswith('error: no-such-') and 'file not found' in err and 'Traceback' not in err
