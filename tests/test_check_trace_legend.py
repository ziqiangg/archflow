import glob
import os

import pytest

from archflow.check import check, RULES
from archflow.legend import used_kinds, entries
from archflow.render import make_theme
from archflow.spec import load, SpecError, CARD_ENDS, _walk_flow
from archflow.trace import load_facts, trace
from conftest import LINT, EXAMPLE

RULE_IDS = sorted(RULES)


def test_every_rule_has_a_bad_and_a_good_fixture():
    for r in RULE_IDS:
        assert os.path.exists(os.path.join(LINT, f'{r}_bad.yaml')), r
        assert os.path.exists(os.path.join(LINT, f'{r}_good.yaml')), r


@pytest.mark.parametrize('rule', RULE_IDS)
def test_bad_fixture_breaks_its_rule(rule):
    fs = check(load(os.path.join(LINT, f'{rule}_bad.yaml')))
    assert any(f.rule == rule for f in fs), [str(f) for f in fs]


@pytest.mark.parametrize('rule', RULE_IDS)
def test_good_fixture_keeps_its_rule(rule):
    fs = check(load(os.path.join(LINT, f'{rule}_good.yaml')))
    assert not any(f.rule == rule for f in fs), [str(f) for f in fs if f.rule == rule]


def test_example_is_clean():
    fs = check(load(os.path.join(EXAMPLE, 'spec.yaml')))
    assert fs == [], [str(f) for f in fs]


def test_example_uses_every_kind():
    s = load(os.path.join(EXAMPLE, 'spec.yaml'))
    u = used_kinds(s)
    assert set(u['boxes']) >= {'input', 'component', 'panel', 'control', 'output', 'external', 'note', 'ref',
                               'process', 'trust', 'network', 'scope'}
    assert set(u['flow']) >= {'start', 'action', 'tech', 'decision', 'result', 'end', 'bar', 'port'}
    assert set(u['arrows']) >= {'data', 'control_flow', 'async', 'two_way', 'create', 'read', 'update', 'delete',
                                'reference', 'note_link'}
    assert set(u['stores']) >= {'relational', 'key_value', 'document', 'vector', 'queue', 'blob', 'cache',
                                'pk', 'fk', 'cardinality'}
    assert set(u['tags']) == {'writes', 'emits'}
    flows = [x for el in s['elements'].values() for x in _walk_flow(el.get('flow') or [])]
    assert {b['kind'] for x in flows for b in x.get('branches') or []} ==         {'down', 'result', 'end', 'port', 'loop', 'merge'}
    assert {x['k'] for x in flows} == {'start', 'action', 'control', 'decision', 'parallel'}
    assert any(len(x.get('branches') or []) >= 3 for x in flows)                  # an N-way decision
    cards = [r['card'] for el in s['elements'].values() for r in el.get('relations') or []]
    cards += [r['card'] for r in s['references']]
    assert {end for c in cards for end in c} == set(CARD_ENDS)


def test_legend_lists_only_used_kinds_under_spec_labels():
    s = load(os.path.join(LINT, 'AF08_good.yaml'))
    groups = dict(entries(s, make_theme(s)))
    assert dict(groups['Boxes'])['input'] == 'what comes in'
    assert 'decision' not in dict(groups.get('Flow', []))


def test_trace_finds_every_example_fact():
    s = load(os.path.join(EXAMPLE, 'spec.yaml'))
    res = trace(s, load_facts(os.path.join(EXAMPLE, 'facts.yaml')))
    assert all(not miss for _, _, miss in res)


def test_trace_reports_a_missing_fact(tmp_path):
    p = tmp_path / 'facts.yaml'
    p.write_text('facts:\n  - {id: X, fact: nope, source: "a.py:1", expect: [teleport]}\n')
    s = load(os.path.join(EXAMPLE, 'spec.yaml'))
    (ft, eid, miss), = trace(s, load_facts(str(p)))
    assert eid is None and miss == ['teleport']


def test_facts_need_file_and_line(tmp_path):
    p = tmp_path / 'facts.yaml'
    p.write_text('facts:\n  - {id: X, fact: f, source: "a.py", expect: [x]}\n')
    with pytest.raises(SpecError, match='source'):
        load_facts(str(p))
