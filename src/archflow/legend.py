"""The grouped legend. It lists only the kinds a diagram uses, under their spec labels."""
from .spec import _walk_flow
from .svg import f
from .textfit import wrapw, text_width
from .theme import CRUD

GROUPS = ['boxes', 'flow', 'arrows', 'stores', 'tags', 'parameters', 'terms']
SYM_W = 44


def used_kinds(spec, extras=()):
    """Kinds that appear in the spec, by legend group."""
    u = {g: [] for g in GROUPS}

    def add(g, k):
        if k not in u[g]:
            u[g].append(k)
    els = spec['elements'].values()
    for k in ['input', 'component', 'panel', 'control', 'output', 'external', 'note', 'ref']:
        if any(e['kind'] == k for e in els):
            add('boxes', k)
    for b in spec['boundaries']:
        add('boxes', b['kind'])
    flow_k = set()
    port = False
    for e in els:
        for x in _walk_flow(e.get('flow') or []):
            flow_k.add(x['k'])
            if x['k'] == 'parallel':
                flow_k.add('bar')
            for d in x.get('detail') or []:
                if d[0] == 'tech':
                    flow_k.add('tech')
            for b in x.get('branches') or []:
                if b['kind'] == 'result':
                    flow_k.add('result')
                if b['kind'] == 'end':
                    flow_k.add('end')
                if b['kind'] == 'port':
                    port = True
                for d in b.get('detail') or []:
                    if d[0] == 'tech':
                        flow_k.add('tech')
    if 'control' in flow_k and 'control' not in u['boxes']:
        add('boxes', 'control')
    for k in ['start', 'action', 'tech', 'decision', 'result', 'end', 'bar']:
        if k in flow_k:
            add('flow', k)
    if port:
        add('flow', 'port')
    con = spec['connectors']
    flow_has = bool(flow_k)
    if flow_has or any(c['kind'] == 'data' for c in con):
        add('arrows', 'data')
    if any(c['kind'] == 'control_flow' for c in con):
        add('arrows', 'control_flow')
    if any(c['async_'] for c in con):
        add('arrows', 'async')
    if any(c['two_way'] for c in con):
        add('arrows', 'two_way')
    for k in CRUD:
        if any(c['kind'] == k for c in con):
            add('arrows', k)
    if spec['references']:
        add('arrows', 'reference')
    if any(e.get('about') for e in els):
        add('arrows', 'note_link')
    if 'crossing' in extras:
        add('arrows', 'crossing')
    for k in ['relational', 'key_value', 'document', 'vector', 'queue', 'blob', 'cache']:
        if any(e['kind'] == 'store' and e['store'] == k for e in els):
            add('stores', k)
    cols = [c for e in els for t in e.get('tables') or [] for c in t['columns']]
    if any(c['pk'] for c in cols):
        add('stores', 'pk')
    if any(c['fk'] for c in cols):
        add('stores', 'fk')
    if spec['references'] or any(e.get('relations') for e in els):
        add('stores', 'cardinality')
    tag_used = set()
    for e in els:
        tag_used |= set(e.get('tags') or {})
        for x in _walk_flow(e.get('flow') or []):
            tag_used |= set(x.get('tags') or {})
            for d in x.get('detail') or []:
                if d[0] == 'tag':
                    tag_used.add(d[1])
    for k in spec['tags']:
        if k in tag_used:
            add('tags', k)
    return u


def entries(spec, th, extras=()):
    """[(group title, [(symbol key, text)])]"""
    u = used_kinds(spec, extras)
    out = []
    for g in GROUPS:
        rows = []
        if g == 'tags':
            rows = [(('tag', k), spec['tags'][k]['meaning']) for k in u['tags']]
        elif g == 'parameters':
            rows = [(None, f'{p["group"]}: {", ".join(p["names"])}') for p in spec['parameters']]
        elif g == 'terms':
            rows = [(None, f'{t["term"]}: {t["text"]}') for t in spec['terms']]
        else:
            rows = [(k, spec['labels'].get(k, th.legend_text(k))) for k in u[g]]
        if rows:
            title = spec['legend']['groups'].get(g) or th.group_title(g)
            out.append((title, rows))
    return out


def _indent(rows, spec):
    best = 70
    for sym, _ in rows:
        if isinstance(sym, tuple):
            best = max(best, 14 + text_width(spec['tags'][sym[1]]['prefix'], 15, mono=True) + 12)
    return best


def _group_h(rows, width, spec):
    yy = 36
    ind = _indent(rows, spec)
    for sym, t in rows:
        ls = wrapw(t, width - (ind + 10 if sym else 24), 16)
        yy += max(30, len(ls) * 20 + 10)
    return yy + 4


def measure(spec, th, ncols, extras=()):
    """Assign groups to columns. Returns (w, h, columns)."""
    groups = entries(spec, th, extras)
    width = th.g['legend_width']
    hs = [_group_h(r, width, spec) + 14 for _, r in groups]
    if not groups:
        return 0, 0, []
    ncols = min(ncols, len(groups))
    total = sum(hs)
    cols, cur, acc = [], [], 0
    target = total / ncols
    for (g, h) in zip(groups, hs):
        if cur and acc + h / 2 > target and len(cols) < ncols - 1:
            cols.append(cur)
            cur, acc = [], 0
        cur.append((g, h))
        acc += h
    cols.append(cur)
    W = len(cols) * width + (len(cols) - 1) * 20
    H = 30 + max(sum(h for _, h in c) for c in cols) - 14
    return W, H, cols


def draw(cv, spec, x, y, cols, title='Legend'):
    th = cv.th
    width = th.g['legend_width']
    cv.text(x, y + 22, title, 21, True)
    for ci, col in enumerate(cols):
        lx = x + ci * (width + 20)
        ly = y + 30
        for (gtitle, rows), h in col:
            _group(cv, spec, lx, ly, width, gtitle, rows)
            ly += h


def _group(cv, spec, x, y, width, title, rows):
    th = cv.th
    yy = y + 36
    items = []
    ind = _indent(rows, spec)
    for sym, t in rows:
        ls = wrapw(t, width - (ind + 10 if sym else 24), 16)
        items.append((sym, yy, ls))
        yy += max(30, len(ls) * 20 + 10)
    h = yy - y + 4
    cv.rect(x, y, width, h, 'white', th.color('legend_line'), 10, 1.4)
    cv.rec_box(x, y, width, h, 'legend')
    within = (x, y, x + width, y + h)
    cv.text(x + 12, y + 24, title, 17, True, within=within)
    for sym, iy, ls in items:
        if sym:
            symbol(cv, spec, sym, x + 14, iy)
        for j, line in enumerate(ls):
            cv.text(x + (ind if sym else 12), iy + 16 + j * 20, line, 16, within=within)


def symbol(cv, spec, key, x, y):
    th = cv.th
    if isinstance(key, tuple):
        prefix = spec['tags'][key[1]]['prefix']
        cv.text(x, y + 16, prefix, 15, color=cv.tagdefs[key[1]][1], mono=True)
        return
    st = th.k(key) if key in th.data['kinds'] else {}
    shape = st.get('shape')
    if key in ('decision',):
        cv.path(f'M{f(x)},{f(y+11)} L{f(x+22)},{f(y)} L{f(x+44)},{f(y+11)} L{f(x+22)},{f(y+22)} Z',
                st['fill'], st['stroke'], 1.6)
    elif key == 'end':
        cv.bullseye(x + 22, y + 11)
    elif key == 'start':
        cv.dot(x + 22, y + 11)
    elif key == 'bar':
        cv.bar(x, x + 44, y + 11)
    elif key == 'port':
        cv.rect(x, y, 28, 22, 'white', th.k('component')['stroke'], 4, 1.6)
        cv.arrow([(x + 12, y + 11), (x + 44, y + 11)], 'data')
    elif key == 'tech':
        cv.box(x, y, 44, 22, key, rx=4, record=False)
        cv.text(x + 22, y + 16, 'f(x)', 13, mono=True, color=th.text_color('tech'), anchor='middle')
    elif key == 'ref':
        cv.box(x, y, 44, 22, key, rx=11, record=False)
        cv.text(x + 22, y + 16, '↗', 14, anchor='middle')
    elif key in ('data', 'control_flow', 'create', 'read', 'update', 'delete', 'note_link'):
        cv.arrow([(x, y + 11), (x + 44, y + 11)], key, head=key != 'note_link')
    elif key == 'async':
        cv.arrow([(x, y + 11), (x + 44, y + 11)], 'data', async_=True)
    elif key == 'two_way':
        cv.arrow([(x + 1, y + 11), (x + 43, y + 11)], 'data', two_way=True)
    elif key == 'reference':
        from .store import crow
        c = th.k('reference')['stroke']
        cv.line(x, y + 11, x + 44, y + 11, c, 1.6)
        crow(cv, x, y + 11, -1, 0, '1', c)
        crow(cv, x + 44, y + 11, 1, 0, 'n', c)
    elif key == 'crossing':
        g = th.k('data')['stroke']
        cv.line(x + 22, y - 2, x + 22, y + 24, g, 2.2)
        cv.gap(x + 22, y + 11, 6)
        cv.line(x, y + 11, x + 44, y + 11, g, 2.2)
    elif key == 'pk':
        cv.body.append(f'<text x="{f(x)}" y="{f(y+16)}" font-size="15" font-family="{th.fonts["mono"]}" '
                       f'text-decoration="underline" font-weight="bold">id</text>')
    elif key == 'fk':
        cv.text(x, y + 16, 'id ↗', 15, mono=True, italic=True)
    elif key == 'cardinality':
        from .store import crow
        m = th.color('muted')
        cv.line(x + 22, y - 4, x + 22, y + 26, m, 1.6)
        crow(cv, x + 22, y - 4, 0, -1, '1', m)
        crow(cv, x + 22, y + 26, 0, 1, 'n', m)
    elif shape in ('cylinder', 'cylinder2', 'cylinder3'):
        da = th.dash(key)
        dd = f' stroke-dasharray="{da}"' if da else ''
        cv.body.append(f'<path d="M{f(x)},{f(y+4)} v14 a22,4 0 0 0 44,0 v-14" fill="{st["fill"]}" '
                       f'stroke="{st["stroke"]}" stroke-width="1.6"{dd}/>'
                       f'<ellipse cx="{f(x+22)}" cy="{f(y+4)}" rx="22" ry="4" fill="{st["fill"]}" '
                       f'stroke="{st["stroke"]}" stroke-width="1.6"{dd}/>')
        for k in range({'cylinder2': 1, 'cylinder3': 2}.get(shape, 0)):
            cv.path(f'M{f(x)},{f(y+8+4*k)} a22,4 0 0 0 44,0', 'none', st['stroke'], 1.2)
    elif shape == 'page':
        cv.path(f'M{f(x)},{f(y)} H{f(x+36)} L{f(x+44)},{f(y+8)} V{f(y+22)} H{f(x)} Z', st['fill'], st['stroke'], 1.6)
    elif shape == 'pipe':
        cv.path(f'M{f(x+6)},{f(y+2)} H{f(x+38)} a6,9 0 0 1 0,18 H{f(x+6)} a6,9 0 0 1 0,-18 Z',
                st['fill'], st['stroke'], 1.6)
        cv.path(f'M{f(x+38)},{f(y+2)} a6,9 0 0 0 0,18', 'none', st['stroke'], 1.6)
    elif shape == 'stack':
        cv.rect(x + 6, y, 38, 18, st['fill'], st['stroke'], 2, 1.6)
        cv.rect(x, y + 4, 38, 18, st['fill'], st['stroke'], 2, 1.6)
    elif shape == 'frame':
        cv.rect(x, y, 44, 22, st['fill'], st['stroke'], 6, st['width'], th.dash(key))
    elif key in th.data['kinds']:
        cv.box(x, y, 44, 22, key, rx=min(5, st.get('radius', 5)), sw=min(1.8, st['width']), record=False)
