from archflow.blocks import block_layout, block_draw, tag_text
from archflow.node import node, natural_width
from archflow.svg import f, crossing, path_crossings, draw_paths
from helpers import canvas, spec_of


def test_number_format():
    assert f(3.0) == '3' and f(2.5) == '2.5'
    assert f(10.04) == '10'


def test_crossing_only_inside_both_segments():
    h = ((0, 10), (100, 10))
    v = ((50, 0), (50, 50))
    assert crossing(h, v) == (50, 10)
    assert crossing(h, ((100, 0), (100, 50))) is None     # touching at an end is a join
    assert path_crossings([(0, 10), (100, 10)], [(50, 0), (50, 50)]) == [(50, 10)]


def test_later_path_breaks_earlier_one_with_a_gap():
    cv = canvas()
    found = draw_paths(cv, [dict(pts=[(0, 10), (100, 10)]), dict(pts=[(50, 0), (50, 50)])])
    assert found == [(50, 10)]
    svg = '\n'.join(cv.body)
    assert svg.index('<circle') < svg.rindex('<path')


def test_markers_use_user_space_units():
    cv = canvas()
    cv.arrow([(0, 0), (40, 0)], 'data')
    cv.arrow([(0, 10), (40, 10)], 'data', async_=True, two_way=True)
    d = cv.defs()
    assert 'markerUnits="userSpaceOnUse"' in d and 'auto-start-reverse' in d


def test_late_text_gets_a_halo_and_is_drawn_last():
    cv = canvas()
    cv.text(0, 0, 'title', late=True)
    cv.rect(0, 0, 10, 10, '#fff', '#000')
    cv.flush_late()
    assert 'paint-order="stroke"' in cv.body[-1]


def test_block_layout_keeps_fitting_formulas_whole():
    lay, h, wrapped = block_layout([('text', 'explains it'), ('tech', ['a = b + c'])], 300)
    assert [k for k, _, _ in lay] == ['text', 'tech'] and not wrapped
    lay, h, wrapped = block_layout([('tech', ['x' * 200])], 300)
    assert wrapped == ['x' * 200]


def test_tags_use_their_prefix():
    s = spec_of('tags: {step: {prefix: "step:", meaning: m}}\ncolumns: [{items: [a]}]\n'
                'elements: {a: {kind: input, title: A, tags: {step: save}}}\n')
    cv = canvas(s)
    assert tag_text(cv, 'step', 'save') == 'step: save'


def test_node_sizes_to_content_and_moves_tag_to_own_line_when_narrow():
    s = spec_of('tags: {step: {meaning: m}}\ncolumns: [{items: [a]}]\n'
                'elements: {a: {kind: control, title: A long control point title, checks: the item,'
                ' actions: [Block, Pass], tags: {step: a_very_long_step_name}}}\n')
    el = s['elements']['a']
    cv = canvas(s)
    wide = node(cv, 0, 0, 900, el)
    narrow = node(canvas(s), 0, 0, 320, el)
    assert narrow > wide
    assert 160 <= natural_width(cv, el, 2000) < 900


def test_block_draw_returns_bottom():
    cv = canvas()
    lay, h, _ = block_layout([('text', 'one'), ('tech', ['two'])], 300)
    assert block_draw(cv, 0, 0, 300, lay) == h
