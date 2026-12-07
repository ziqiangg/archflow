import pytest

from archflow.flow import flow, FlowError
from helpers import canvas, spec_of

FLOW = """
tags: {step: {meaning: saved step}}
columns: [{width: 1000, items: [w]}]
elements:
  w:
    kind: component
    title: Worker
    numbered: true
    flow:
      - start: request in
      - action: Read the request
        id: read
        text: [explains the action]
        tech: ["n = len(items)"]
        tags: {step: read}
      - decision: "kind of request?"
        branches:
          - {label: order}
          - {label: refund, side: right, result: {title: Refund it, then: done}}
          - {label: unknown, side: left, end: {outcome: rejected, text: [logged]}}
          - {label: cancel, side: right, result: {title: Cancel it, then: done}}
          - {label: other, side: right, port: elsewhere}
      - control: Check point
        id: cp
        checks: the order
        actions: "Actions: Block, Pass"
      - decision: "retry?"
        branches:
          - {label: "no"}
          - {label: "yes", side: left, loop: read}
      - decision: "skip?"
        branches:
          - {label: "no"}
          - {label: "yes", side: right, merge: done}
      - parallel:
          - - action: Lane one
              id: one
          - - action: Lane two
              id: two
        labels: [first, second]
      - action: Finish
        id: done
      - end: request done
"""


def build_flow(text=FLOW, w=1000):
    s = spec_of(text)
    cv = canvas(s)
    g = flow(cv, 0, 0, w, s['elements']['w'])
    cv.flush_late()
    return cv, g


def test_every_element_gets_an_anchor():
    cv, g = build_flow()
    assert set(g['ids']) >= {'read', 'cp', 'one', 'two', 'done'}
    tops = [g['ids'][k]['top'] for k in ('read', 'cp', 'one', 'done')]
    assert tops == sorted(tops)


def test_n_way_decision_has_branches_on_both_sides_and_a_port():
    cv, g = build_flow()
    texts = [t['text'] for t in cv.texts]
    for lab in ('refund', 'unknown', 'cancel', 'other', 'rejected', 'Refund it', 'Cancel it', 'elsewhere'):
        assert lab in texts
    side, x, y = g['ports']['elsewhere']
    assert side == 'right' and x == 1000


def test_numbered_actions():
    cv, g = build_flow()
    texts = [t['text'] for t in cv.texts]
    assert '1. Read the request' in texts and '2. Check point' in texts


def test_two_results_to_one_later_element_share_a_bus():
    cv, g = build_flow()
    d = g['ids']['done']
    assert d['busy'] == [('right', d['top'] + min(d['h'] / 2, 30))]


def test_lane_elements_offer_only_their_outer_side():
    cv, g = build_flow()
    assert g['ids']['one']['sides'] == ('left',)
    assert g['ids']['two']['sides'] == ('right',)


def test_actions_widen_when_no_line_runs_beside_them():
    cv, g = build_flow()
    # "read" sits above the right-side bus and the left loop starts at it, so it is not blocked on the right
    assert g['ids']['read']['xr'] > g['ids']['cp']['xr']


def test_exit_and_entry():
    cv, g = build_flow()
    assert g['exit'] is None            # the flow ends in an end node
    assert g['entry'][1] == g['top0']


def test_too_narrow_box_is_a_clear_error():
    with pytest.raises(FlowError, match='too narrow'):
        build_flow(w=420)


def test_left_to_right_flow():
    text = """
columns: [{width: 1200, items: [w]}]
elements:
  w:
    kind: panel
    title: Retries
    direction: left-to-right
    flow:
      - start: failed
      - action: Wait
        id: wait
      - decision: "again?"
        branches:
          - {label: "yes"}
          - {label: "no", side: right, end: give up}
          - {label: "later", side: left, loop: wait}
      - action: Send
        id: send
"""
    cv, g = build_flow(text, 1200)
    assert g['lr'] and g['exit'] is not None
    assert g['ids']['wait']['xr'] < g['ids']['send']['xl']
    assert 'give up' in [t['text'] for t in cv.texts]


MERGE_NEXT = """
columns: [{width: 900, items: [w]}]
elements:
  w:
    kind: component
    title: Worker
    flow:
      - decision: "state ok?"
        branches:
          - {label: "yes"}
          - {label: "fixed", side: left, merge: save}
      - action: Save it
        id: save
"""


@pytest.mark.parametrize('w', [900, 1200])
def test_merge_to_the_next_element_rejoins_above_it(w):
    cv, g = build_flow(MERGE_NEXT.replace('width: 900', f'width: {w}'), w)
    save = g['ids']['save']
    lane = [p['pts'] for p in g['paths'] if len(p['pts']) == 4 and p['pts'][0][0] == g['lx']]
    assert lane, 'the merge lane is drawn'
    (x0, y0), (xl, _), (_, y2), (x3, y3) = lane[0]
    assert xl < x0 and y2 == y3 and y3 < save['top'] and x3 == pytest.approx(g['cx'] - 1)
    assert 'fixed' in [t['text'] for t in cv.texts]


def test_merge_to_the_next_element_left_to_right():
    text = MERGE_NEXT.replace('kind: component', 'kind: panel\n    direction: left-to-right')
    cv, g = build_flow(text.replace('width: 900', 'width: 1000'), 1000)
    assert g['lr'] and 'fixed' in [t['text'] for t in cv.texts]
