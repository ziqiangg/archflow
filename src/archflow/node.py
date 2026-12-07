"""Plain boxes: input, control point, output, external, panel, note, reference.

A box holds a bold title, optional tags, grey sub lines and bulleted items.
"""
from .blocks import tags_width, draw_tags, draw_tag_lines
from .textfit import wrapw, text_width

INSET = {'parallelogram': (22, 18), 'pentagon': (14, 26), 'gate': (20, 14), 'double': (16, 16),
         'folded': (14, 22), 'pill': (22, 22)}


def _insets(cv, kind):
    return INSET.get(cv.th.k(kind).get('shape'), (14, 14))


def _title(el):
    return ('↗ ' + el['title']) if el['kind'] == 'ref' else (el.get('title') or '')


def natural_width(cv, el, max_w):
    st = cv.th.k(el['kind'])
    size, ts = st['font_size'], st['title_size']
    il, ir = _insets(cv, el['kind'])
    w = text_width(_title(el), ts, bold=True) + il + ir + (tags_width(cv, el['tags']) + 16 if el['tags'] else 0)
    for t in el.get('sub') or []:
        w = max(w, text_width(t, size) + il + ir + 4)
    bullet = 16 if el['kind'] != 'note' else 0
    for t in el.get('items') or []:
        w = max(w, text_width(t, size) + il + ir + bullet + 4)
    return max(160, min(max_w, w + 6))


def node(cv, x, y, w, el):
    """Draw a box at (x, y) with width w. Returns its height."""
    kind = el['kind']
    st = cv.th.k(kind)
    size, ts = st['font_size'], st['title_size']
    il, ir = _insets(cv, kind)
    inner = w - il - ir
    bullets = kind != 'note'
    lines = []
    for t in el.get('items') or []:
        ws = wrapw(t, inner - (16 if bullets else 0), size)
        lines += [('•' if bullets else '', ws[0])] + [('', r) for r in ws[1:]]
    subl = [ln for t in el.get('sub') or [] for ln in wrapw(t, inner, size)]
    title = _title(el)
    tl = wrapw(title, inner, ts, bold=True) if title else []
    lh = size + 5
    tags = el.get('tags') or {}
    own = bool(tags) and (text_width(tl[-1] if tl else '', ts, bold=True) + tags_width(cv, tags) + 24 > inner)
    h = 16 + len(tl) * (ts + 4) + len(subl) * lh + len(lines) * lh + (10 if lines or subl else 4) \
        + (20 * len(tags) if own else 0)
    h = max(h, 44)
    cv.box(x, y, w, h, kind, el.get('id'))
    within = (x, y, x + w, y + h)
    yy = y + 4
    for t in tl:
        yy += ts + 4
        cv.text(x + il, yy, t, ts, True, cv.th.text_color(kind), within=within)
    if tags and own:
        yy = draw_tag_lines(cv, x + il, yy, tags)
    elif tags:
        draw_tags(cv, x + w - ir, y + 4 + ts + 3, tags)
    for t in subl:
        yy += lh
        cv.text(x + il, yy, t, size, color=cv.th.color('muted'), within=within)
    for mark, t in lines:
        yy += lh
        if mark:
            cv.text(x + il, yy, mark, size, within=within)
        cv.text(x + il + (16 if bullets else 0), yy, t, size, within=within)
    return h
