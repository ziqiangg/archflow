"""Data stores drawn as their contents: tables (relational) or item lines (other kinds).

Shapes per store kind come from the theme: cylinder, cylinder2, cylinder3 (extra rims),
page (folded corner), pipe (queue), stack (blob). Relations between tables carry
crow's-foot ends and their cardinality as text.
"""
from xml.sax.saxutils import escape

from .blocks import tags_width, draw_tags, draw_tag_lines
from .svg import f
from .textfit import wrapw, text_width, K_MONO

IN = 14          # table inset
CS = 15          # column text size
LINK = 46        # gap between related adjacent tables
LANE = 22        # margin lane for relations between tables that are not adjacent


def card_text(card):
    return f'{card[0]} : {card[1]}'


def card_size(th):
    """Cardinality text size: the column text size, never below the theme's min_font."""
    return max(CS, th.g.get('min_font', 0))


def crow(cv, x, y, dx, dy, end, color, sw=1.6):
    """Draw a crow's-foot end at (x, y) on a table edge. (dx, dy) points from the line into the table."""
    px, py = -dy, dx            # perpendicular
    def seg(a, b, c, d):
        cv.line(a, b, c, d, color, sw)

    def bar(dist):
        bx, by = x - dx * dist, y - dy * dist
        seg(bx - px * 7, by - py * 7, bx + px * 7, by + py * 7)

    def ring(dist):
        cv.circle(x - dx * dist, y - dy * dist, 4.5, 'white', color, sw)

    many = end in ('n', '1..n', '0..n')
    if many:
        bx, by = x - dx * 12, y - dy * 12
        seg(bx, by, x + px * 7, y + py * 7)
        seg(bx, by, x - px * 7, y - py * 7)
        seg(bx, by, x, y)
    if end == '1':
        bar(6); bar(11)
    elif end == '0..1':
        bar(6); ring(15)
    elif end == '1..n':
        bar(17)
    elif end == '0..n':
        ring(19)


def _has_e(shape):
    return shape.startswith('cylinder')


def natural_width(cv, el, max_w):
    w = text_width(el['title'], 20, bold=True) + 40 + (tags_width(cv, el['tags']) if el['tags'] else 0)
    for t in el['sub'] + ([el['scope']] if el['scope'] else []):
        w = max(w, text_width(t, 16) + 40)
    for t in el['tables']:
        row = ', '.join(_col_label(c) for c in t['columns'])
        w = max(w, text_width(row, CS, mono=True) + 2 * IN + 20, text_width(t['name'], 16, True, True) + 2 * IN + 20)
    for t in el['items']:
        w = max(w, text_width(t, CS, mono=True) + 2 * IN + 24)
    w += _lane_room(el, card_size(cv.th))
    if cv.th.k(el['store']).get('shape') == 'pipe':
        w += 30
    return max(260, min(max_w, w))


def _col_label(c):
    s = c['name']
    if c['fk']:
        s += ' ↗'
    if c['type']:
        s += ' ' + c['type']
    return s


def _relation_plan(el):
    order = [t['name'] for t in el['tables']]
    adj, far = {}, []
    for r in el['relations']:
        ia, ib = order.index(r['a']), order.index(r['b'])
        if abs(ia - ib) == 1 and min(ia, ib) not in adj:
            top, low = (r['card'][0], r['card'][1]) if ia < ib else (r['card'][1], r['card'][0])
            adj[min(ia, ib)] = (top, low)
        else:
            far.append((min(ia, ib), max(ia, ib), r['card'] if ia < ib else (r['card'][1], r['card'][0])))
    return adj, far


def _lanes(el):
    return len(_relation_plan(el)[1])


def _lane_room(el, size=CS):
    """Width the margin lanes take: one LANE per far relation plus room for the widest
    horizontal cardinality label right of the outermost lane."""
    far = _relation_plan(el)[1]
    if not far:
        return 0
    return len(far) * LANE + max(text_width(card_text(c), size) for _, _, c in far) + 6


def store(cv, x, y, w, el):
    """Draw a store at (x, y). Returns (height, anchors) where anchors map table names to (top, height)
    and (table, column) to the column's row y."""
    th = cv.th
    kind = el['store']
    st = th.k(kind)
    shape = st.get('shape', 'cylinder')
    e = 14 if _has_e(shape) else 0
    side = 18 if shape == 'pipe' else 0
    adj, far = _relation_plan(el)
    lanes = len(far)
    x0 = x + side
    w0 = w - 2 * side
    csz = card_size(th)
    tw = w0 - 2 * IN - _lane_room(el, csz)
    title_y = y + e + 32 + (8 if shape in ('cylinder2', 'cylinder3') else 0) + (6 if shape == 'cylinder3' else 0)
    tags = el.get('tags') or {}
    own = bool(tags) and text_width(el['title'], 20, bold=True) + tags_width(cv, tags) + 30 > w0
    subs = ([('scope', el['scope'])] if el['scope'] else []) + [('sub', t) for t in el['sub']]
    subl = [(k, ln) for k, t in subs for ln in wrapw(t, w0 - 28, 16)]
    yy = title_y + (20 * len(tags) if own else 0) + len(subl) * 21 + 14
    body = []
    anchors = {}
    n = max(8, int((tw - 16) / (CS * K_MONO)))
    for i, t in enumerate(el['tables']):
        if i > 0:
            link = adj.get(i - 1)
            gap = LINK if link else 12
            if link:
                body.append(('link', yy, link))
            yy += gap
        rows, cur = [], []
        for c in t['columns']:
            lab = _col_label(c)
            if sum(len(_col_label(z)) + 2 for z in cur) + len(lab) > n and cur:
                rows.append(cur)
                cur = []
            cur.append(c)
        rows.append(cur)
        tht = 30 + len(rows) * 20 + 8
        body.append(('table', yy, tht, t, rows))
        anchors[t['name']] = (yy, tht)
        for ri, row in enumerate(rows):
            for c in row:
                anchors[(t['name'], c['name'])] = yy + 41 + ri * 20
        yy += tht
    if el['items']:
        ls = [ln for t in el['items'] for ln in wrapw(t, tw - 16, CS, mono=True, indent='  ')]
        ih = 12 + len(ls) * 20
        body.append(('items', yy, ih, ls))
        yy += ih
    h = yy - y + 18 + (e if e else 0)
    fill, stroke, sw, dash = st['fill'], st['stroke'], st['width'], th.dash(kind)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    # outline
    if _has_e(shape):
        cv.path(f'M{f(x)},{f(y+e)} v{f(h-2*e)} a{f(w/2)},{e} 0 0 0 {f(w)},0 v{f(-(h-2*e))}', fill, stroke, sw, dash)
        cv.body.append(f'<ellipse cx="{f(x+w/2)}" cy="{f(y+e)}" rx="{f(w/2)}" ry="{e}" fill="{fill}" '
                       f'stroke="{stroke}" stroke-width="{sw}"{da}/>')
        rims = {'cylinder2': 1, 'cylinder3': 2}.get(shape, 0)
        for k in range(rims):
            ry = y + e + 9 + 8 * k
            cv.path(f'M{f(x)},{f(ry)} a{f(w/2)},{e} 0 0 0 {f(w)},0', 'none', stroke, sw, dash)
    elif shape == 'pipe':
        cv.path(f'M{f(x+side)},{f(y)} H{f(x+w-side)} a{side},{f(h/2)} 0 0 1 0,{f(h)} H{f(x+side)} '
                f'a{side},{f(h/2)} 0 0 1 0,{f(-h)} Z', fill, stroke, sw, dash)
        cv.path(f'M{f(x+w-side)},{f(y)} a{side},{f(h/2)} 0 0 0 0,{f(h)}', 'none', stroke, sw, dash)
    elif shape == 'stack':
        cv.rect(x + 8, y - 8 + 8, w - 8, h - 8, fill, stroke, 4, sw, dash)
        cv.rect(x, y + 8, w - 8, h - 8, fill, stroke, 4, sw, dash)
    else:   # page
        c = 20
        cv.path(f'M{f(x)},{f(y)} H{f(x+w-c)} L{f(x+w)},{f(y+c)} V{f(y+h)} H{f(x)} Z', fill, stroke, sw, dash)
        cv.path(f'M{f(x+w-c)},{f(y)} V{f(y+c)} H{f(x+w)}', 'none', stroke, sw)
    cv.rec_box(x, y, w, h, kind, el['id'])
    within = (x, y, x + w, y + h)
    tx = x0 + 14 + (8 if shape == 'stack' else 0)
    cv.text(tx, title_y, el['title'], 20, True, within=within)
    ty = title_y
    if tags and own:
        ty = draw_tag_lines(cv, tx, ty, tags)
    elif tags:
        draw_tags(cv, x0 + w0 - 14, title_y - 2, tags)
    for i, (k, ln) in enumerate(subl):
        cv.text(tx, ty + 22 + i * 21, ln, 16, color=th.color('muted'), italic=(k == 'scope'), within=within)
    muted, line = th.color('muted'), th.color('table_line')
    for item in body:
        if item[0] == 'link':
            _, ly, (top, low) = item
            lx = x0 + IN + tw / 2
            cv.line(lx, ly, lx, ly + LINK, muted, 1.6)
            crow(cv, lx, ly, 0, -1, top, muted)
            crow(cv, lx, ly + LINK, 0, 1, low, muted)
            cv.text(lx + 14, ly + LINK / 2 + 5, card_text((top, low)), csz, color=muted, within=within)
        elif item[0] == 'table':
            _, ty_, tht, t, rows = item
            cv.rect(x0 + IN, ty_, tw, tht, 'white', line, 0, 1.4)
            cv.rect(x0 + IN, ty_, tw, 26, th.color('table_head'), line, 0, 1.4)
            cv.text(x0 + IN + 8, ty_ + 19, t['name'], 16, True, mono=True, within=within)
            for i, row in enumerate(rows):
                spans, plain = [], []
                for j, c in enumerate(row):
                    attrs = ''
                    if c['pk']:
                        attrs += ' text-decoration="underline" font-weight="bold"'
                    if c['fk']:
                        attrs += ' font-style="italic"'
                    sep = ', ' if j < len(row) - 1 else ''
                    nm = c['name'] + (' ↗' if c['fk'] else '')
                    typ = f'<tspan fill="{muted}"> {escape(c["type"])}</tspan>' if c['type'] else ''
                    spans.append(f'<tspan{attrs}>{escape(nm)}</tspan>{typ}{escape(sep)}')
                    plain.append(_col_label(c) + sep)
                cv.raw_text(x0 + IN + 8, ty_ + 46 + i * 20, ''.join(spans), CS, th.color('dark'), mono=True,
                            record=''.join(plain), within=within)
        else:
            _, iy, ih, ls = item
            cv.rect(x0 + IN, iy, tw, ih, 'white', line, 0, 1.4)
            for i, ln in enumerate(ls):
                cv.text(x0 + IN + 8, iy + 22 + i * 20, ln, CS, mono=True, within=within)
    # relations between tables that are not adjacent: margin lanes on the right, each labelled
    # horizontally right of the outermost lane, beside the middle of its own lane
    used = []
    for k, (ia, ib, card) in enumerate(far):
        ta, tb = el['tables'][ia]['name'], el['tables'][ib]['name']
        ya, yb = anchors[ta][0] + 13, anchors[tb][0] + 13
        xr = x0 + IN + tw
        lx = xr + 12 + k * LANE
        cv.path(f'M{f(xr)},{f(ya)} H{f(lx)} V{f(yb)} H{f(xr)}', 'none', muted, 1.6)
        crow(cv, xr, ya, -1, 0, card[0], muted)
        crow(cv, xr, yb, -1, 0, card[1], muted)
        ly = (ya + yb) / 2 + csz * 0.35
        while any(abs(ly - u) < csz + 4 for u in used):
            ly += csz + 4
        used.append(ly)
        cv.text(xr + 12 + (lanes - 1) * LANE + 6, ly, card_text(card), csz, color=muted, within=within)
    return h, anchors
