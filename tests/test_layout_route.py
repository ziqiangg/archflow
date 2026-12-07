from archflow.layout import layout, members
from archflow.render import make_theme, build
from archflow.route import Router, Port, place_label, simplify, E, W, N, S
from helpers import spec_of

LAYOUT = """
columns:
  - items: [s1, {id: s2, beside: w.save}]
  - items: [{row: [a, b]}, w]
elements:
  s1: {kind: store, store: cache, title: Cache, items: ["k -> v"]}
  s2: {kind: store, store: key_value, title: Keys, items: ["k -> v"]}
  a: {kind: input, title: A}
  b: {kind: input, title: B}
  w:
    kind: component
    title: Worker
    flow:
      - action: Take it
      - action: Think about it
        text: [one, two, three, four, five, six]
      - action: Save it
        id: save
boundaries:
  - {id: outer, kind: trust, label: Outer, contains: [inner, s2]}
  - {id: inner, kind: process, label: Inner, contains: [w]}
connectors:
  - {from: a, to: w, label: a}
  - {from: b, to: w, label: b}
  - {from: w.save, to: s2, kind: create}
  - {from: s1, to: w, kind: read}
"""


def test_beside_aligns_with_a_step_inside_a_component():
    s = spec_of(LAYOUT)
    lay = layout(make_theme(s), s)
    p = lay['placed']
    save = p['w']['info']['ids']['save']
    save_mid = p['w']['y'] + save['top'] + min(save['h'] / 2, 30)
    assert abs((p['s2']['y'] + p['s2']['h'] / 2) - save_mid) < 1


def test_row_places_elements_side_by_side():
    s = spec_of(LAYOUT)
    p = layout(make_theme(s), s)['placed']
    assert p['a']['y'] == p['b']['y'] and p['a']['x'] + p['a']['w'] < p['b']['x']


def test_nested_boundaries_contain_their_members():
    s = spec_of(LAYOUT)
    lay = layout(make_theme(s), s)
    assert members(s)['outer'] == {'w', 's2'}
    outer, inner = lay['frames']['outer']['poly'], lay['frames']['inner']['poly']
    assert min(y for _, y in outer) < min(y for _, y in inner)
    assert min(x for x, _ in outer) < min(x for x, _ in inner)


def test_auto_frame_steps_down_when_columns_end_at_different_heights():
    s = spec_of(LAYOUT.replace('contains: [inner, s2]', 'contains: [inner, s1]'))
    lay = layout(make_theme(s), s)
    poly = lay['frames']['outer']['poly']
    assert len(poly) > 4                                  # L-shaped, not a rectangle
    s2 = lay['placed']['s2']
    assert s2['y'] > min(y for _, y in poly[-2:])         # the store below the step stays outside


def test_connectors_route_without_overlapping_and_without_crossing_boxes():
    d = build(spec_of(LAYOUT))
    assert not d.failed
    segs = []
    for r in d.routes:
        for (a, b), (c, e) in zip(r['pts'], r['pts'][1:]):
            assert a == c or b == e                     # orthogonal
            segs.append((r['lk']['path'], (a, b, c, e)))
    for i, (p1, s1) in enumerate(segs):
        for p2, s2 in segs[i + 1:]:
            if p1 == p2:
                continue
            if s1[1] == s1[3] == s2[1] == s2[3]:          # both horizontal on one line
                lo, hi = max(min(s1[0], s1[2]), min(s2[0], s2[2])), min(max(s1[0], s1[2]), max(s2[0], s2[2]))
                assert hi - lo <= 1, (p1, p2)


def test_router_takes_another_lane_when_one_is_used():
    r = Router(400, 200, 12, obstacles=[(0, 0, 40, 200), (300, 0, 340, 200)])
    ports = lambda x, d: [Port((x, y), d) for y in (96, 120)]
    a = r.route(ports(40, E), ports(300, W))
    b = r.route(ports(40, E), ports(300, W))
    assert a and b
    assert a[0] != b[0]


def test_router_via_hint():
    r = Router(400, 400, 12, obstacles=[(0, 0, 40, 40), (300, 0, 340, 40)])
    region = [(i, j) for i, x in enumerate(r.xs) for j, y in enumerate(r.ys) if 150 <= x <= 200 and 300 <= y <= 360]
    res = r.route([Port((40, 24), E)], [Port((300, 24), W)], [region])
    assert res and max(y for _, y in res[0]) >= 300


def test_simplify_drops_collinear_points():
    assert simplify([(0, 0), (5, 0), (10, 0), (10, 5)]) == [(0, 0), (10, 0), (10, 5)]


def test_label_goes_beside_the_longest_free_segment():
    pts = [(0, 100), (300, 100), (300, 120)]
    x, y, anc, rect = place_label('order', 15, pts, boxes=[], lines=[(0, 100, 300, 100)], taken=[])
    assert rect[3] < 100 or rect[1] > 100                 # above or below, never on the line
    assert place_label('x' * 200, 15, [(0, 0), (40, 0)], [], [], []) is None


CONTROL = """
columns:
  - items: [timer]
  - items: [w]
elements:
  timer: {kind: external, title: Timer, items: ["every n_s"]}
  w:
    kind: component
    title: Worker
    flow:
      - action: Poll the source
connectors:
  - {from: timer, to: w, kind: control, label: poll}
"""


def test_control_flow_arrow_is_dashed_with_a_head_and_in_the_legend():
    from archflow.legend import used_kinds
    s = spec_of(CONTROL)
    d = build(s)
    assert not d.failed
    (r,) = d.routes
    assert r['lk']['kind'] == 'control_flow'
    dash = d.theme.dash('control_flow')
    assert dash
    paths = [ln for ln in d.svg.splitlines() if ln.startswith('<path') and f'stroke-dasharray="{dash}"' in ln
             and 'marker-end=' in ln]
    assert paths, 'the control arrow is dashed and ends in an arrowhead'
    assert 'control_flow' in used_kinds(s)['arrows']
    assert 'poll' in [lb['text'] for lb in d.labels if lb['placed']]
