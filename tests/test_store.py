import itertools
import re

import pytest

from archflow.spec import CARD_ENDS
from archflow.store import store, natural_width, card_text, crow
from helpers import canvas, spec_of

SPEC = """
columns: [{items: [s, k]}]
elements:
  s:
    kind: store
    title: Orders
    scope: per customer
    tables:
      - {name: a, columns: [{name: id, pk: true}, name]}
      - {name: b, columns: [{name: id, pk: true}, {name: a_id, fk: a.id, type: int}]}
      - {name: c, columns: [{name: id, pk: true}, {name: a_id, fk: a.id}]}
    relations:
      - {from: a, to: b, card: "1:n"}
      - {from: a, to: c, card: "0..1:1..n"}
  k: {kind: store, store: queue, title: Events, items: ["order_placed {id}"]}
"""


def test_tables_keys_and_relations():
    s = spec_of(SPEC)
    cv = canvas(s)
    h, anchors = store(cv, 0, 0, 420, s['elements']['s'])
    svg = '\n'.join(cv.body)
    assert 'text-decoration="underline"' in svg           # primary key
    assert 'font-style="italic"' in svg and '↗' in svg   # foreign key
    assert '1 : n' in svg                                 # adjacent relation text
    assert '0..1 : 1..n' in svg                           # relation in the margin lane, labelled
    assert 'rotate(' not in svg                           # every cardinality label is horizontal
    assert set(anchors) >= {'a', 'b', 'c', ('b', 'a_id')}
    assert anchors['a'][0] < anchors['b'][0] < anchors['c'][0]


def test_store_kinds_have_their_own_shapes():
    s = spec_of(SPEC)
    cv = canvas(s)
    store(cv, 0, 0, 300, s['elements']['k'])
    assert 'a18,' in ''.join(cv.body)                     # pipe ends
    assert natural_width(cv, s['elements']['k'], 900) >= 260


def test_card_text():
    assert card_text(('0..1', 'n')) == '0..1 : n'


PAIRS = list(itertools.product(CARD_ENDS, CARD_ENDS))
# marks per end: (lines, rings). The crow's foot is three lines; a bar is one line.
MARKS = {'1': (2, 0), '0..1': (1, 1), 'n': (3, 0), '1..n': (4, 0), '0..n': (3, 1)}


def marks(body):
    svg = '\n'.join(body)
    return svg.count('<line'), svg.count('<circle')


@pytest.mark.parametrize('end', CARD_ENDS)
def test_each_crow_end_has_its_own_marks(end):
    cv = canvas()
    crow(cv, 100, 100, 0, -1, end, '#000')
    assert marks(cv.body) == MARKS[end]


def test_crow_ends_are_all_different():
    seen = set()
    for end in CARD_ENDS:
        cv = canvas()
        crow(cv, 100, 100, 0, -1, end, '#000')
        seen.add(tuple(cv.body))
    assert len(seen) == len(CARD_ENDS)


REL = """
columns: [{items: [s]}]
elements:
  s:
    kind: store
    title: S
    tables:
      - {name: a, columns: [{name: id, pk: true}]}
      - {name: b, columns: [{name: id, pk: true}]}
      - {name: c, columns: [{name: id, pk: true}]}
    relations:
      - {from: FROM, to: TO, card: "CARD"}
"""


@pytest.mark.parametrize('far', [False, True], ids=['adjacent', 'margin-lane'])
@pytest.mark.parametrize('a, b', PAIRS, ids=[f'{a}:{b}' for a, b in PAIRS])
def test_every_cardinality_pair_draws_its_ends_and_readable_text(a, b, far):
    s = spec_of(REL.replace('FROM', 'a').replace('TO', 'c' if far else 'b').replace('CARD', f'{a}:{b}'))
    assert s['elements']['s']['relations'][0]['card'] == (a, b)
    cv = canvas(s)
    store(cv, 0, 0, 420, s['elements']['s'])
    lab = card_text((a, b))
    assert lab == f'{a} : {b}'
    t, = [t for t in cv.texts if t['text'] == lab]
    assert t['size'] >= cv.th.g['min_font'] and t['size'] >= 15
    assert t['y1'] - t['y0'] < t['x1'] - t['x0']             # horizontal: wider than tall
    assert 'rotate(' not in '\n'.join(cv.body)
    # the crow ends: those of a and b, plus the lane or link line itself
    want_l = MARKS[a][0] + MARKS[b][0] + (0 if far else 1)
    want_c = MARKS[a][1] + MARKS[b][1]
    svg = '\n'.join(cv.body)
    assert svg.count('<line') == want_l and svg.count('<circle') == want_c


@pytest.mark.parametrize('a, b', PAIRS, ids=[f'{a}:{b}' for a, b in PAIRS])
def test_every_cardinality_pair_parses_with_or_without_spaces(a, b):
    s = spec_of(REL.replace('FROM', 'a').replace('TO', 'b').replace('CARD', f'{a} : {b}'))
    assert s['elements']['s']['relations'][0]['card'] == (a, b)
