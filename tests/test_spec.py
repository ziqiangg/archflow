import pytest

from archflow.spec import loads, SpecError, iter_texts

GOOD = """
columns:
  - items: [a, {row: [b, s]}]
elements:
  a: {kind: input, title: Form}
  b: {kind: output, title: Reply}
  s:
    kind: store
    title: Rows
    tables:
      - {name: t, columns: [{name: id, pk: true}, {name: u_id, fk: u.id}]}
      - {name: u, columns: [{name: id, pk: true}]}
    relations: [{from: u, to: t, card: "1:0..n"}]
connectors:
  - {from: a, to: b, label: text}
  - {from: a, to: s.t, kind: create}
"""


def errors(text):
    with pytest.raises(SpecError) as ex:
        loads(text)
    return ex.value.errors


def test_good_spec_normalises():
    s = loads(GOOD)
    assert s['columns'][0]['items'][1]['ids'] == ['b', 's']
    assert s['elements']['s']['relations'][0]['card'] == ('1', '0..n')
    assert s['connectors'][1]['kind'] == 'create'


def test_errors_name_the_yaml_path():
    errs = errors(GOOD.replace('kind: output', 'kind: printer'))
    assert any(e.startswith('elements.b.kind:') for e in errs)


def test_unknown_reference_is_reported_with_its_path():
    errs = errors(GOOD.replace('to: s.t,', 'to: s.missing,'))
    assert any(e.startswith('connectors[1].to:') and 'missing' in e for e in errs)


def test_unplaced_element():
    errs = errors(GOOD.replace('elements:' + chr(10), 'elements:' + chr(10) + '  c: {kind: output, title: Spare}' + chr(10)))
    assert any(e.startswith('elements.c:') and 'not placed' in e for e in errs)


def test_bad_cardinality():
    errs = errors(GOOD.replace('"1:0..n"', '"1:many"'))
    assert any('relations[0].card' in e for e in errs)


def test_bad_foreign_key():
    errs = errors(GOOD.replace('fk: u.id', 'fk: v.id'))
    assert any('columns[1].fk' in e for e in errs)


def test_flow_validation_paths():
    text = """
columns: [{items: [w]}]
elements:
  w:
    kind: component
    title: W
    flow:
      - action: Do it
        id: a1
      - decision: "ok?"
        branches:
          - {label: "yes"}
          - {label: "no", side: right, loop: nowhere}
          - {label: "again", side: right, merge: a1}
"""
    errs = errors(text)
    assert any('flow[1].branches' in e for e in errs)          # loop and merge on one side
    assert any('flow[1].branches[1].loop' in e for e in errs)  # unknown id
    assert any('flow[1].branches[2].merge' in e for e in errs)  # merge to an earlier element


def test_two_branches_down_is_an_error():
    text = """
columns: [{items: [w]}]
elements:
  w:
    kind: component
    title: W
    flow:
      - decision: "ok?"
        branches: [{label: "yes"}, {label: "no"}]
"""
    assert any('at most one branch can go down' in e for e in errors(text))


def test_unknown_tag_kind():
    errs = errors(GOOD.replace('{kind: input, title: Form}', '{kind: input, title: Form, tags: {step: x}}'))
    assert any('elements.a.tags.step' in e for e in errs)


def test_boundary_nesting_must_be_a_tree():
    text = GOOD + """boundaries:
  - {id: p, kind: process, label: P, contains: [a]}
  - {id: q, kind: scope, label: Q, contains: [a]}
"""
    assert any('already inside boundary' in e for e in errors(text))


def test_iter_texts_covers_tables_and_connectors():
    texts = [t for _, _, t in iter_texts(loads(GOOD))]
    assert 'Form' in texts and 'u_id' in texts and 'text' in texts


MERGE = """
columns: [{items: [w]}]
elements:
  w:
    kind: component
    title: W
    flow:
      - decision: "ok?"
        branches:
          - {label: "yes"}
          - {label: "fixed", side: right, merge: TARGET}
      - action: Next one
        id: nxt
      - action: Later one
        id: later
"""


@pytest.mark.parametrize('target, then_i', [('nxt', 1), ('later', 2)])
def test_merge_may_target_any_later_element_the_next_one_included(target, then_i):
    s = loads(MERGE.replace('TARGET', target))
    br = s['elements']['w']['flow'][0]['branches'][1]
    assert br['kind'] == 'merge' and br['then_i'] == then_i
