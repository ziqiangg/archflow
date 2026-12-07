"""Layout: columns, rows, `beside:` alignment, gutters and nested boundaries.

Columns sit left to right; each stacks its items top-down. An item may be a row of
several elements side by side. `beside: <ref>` lowers an item so its centre (or top)
lines up with another element or with a step inside a component. Gutters widen with
the number of connectors and boundary edges that pass through them. Boundary frames
are rectangles, or step down per column (L-shaped or notched) when that frees space.
"""
from .flow import flow, GAPF
from .node import node, natural_width as node_nat
from .store import store, natural_width as store_nat
from .svg import Canvas
from .textfit import text_width

BAND = 48        # room above members for one boundary label
BPAD = 16        # boundary padding per nesting level
ROWGAP = 20      # gap between elements in one row
TITLE_H = 54


class LayoutError(ValueError):
    pass


def draw_element(cv, el, x, y, w):
    """Draw an element; returns info with h and anchors."""
    if el['kind'] == 'store':
        h, anchors = store(cv, x, y, w, el)
        return dict(h=h, tables=anchors)
    if el.get('flow') is not None:
        g = flow(cv, x, y, w, el)
        return g
    h = node(cv, x, y, w, el)
    return dict(h=h)


def element_width(th, el, avail):
    """Width an element takes in `avail` pixels."""
    cv = Canvas(th)
    if isinstance(el.get('width'), (int, float)):
        return min(avail, el['width'])
    if el.get('flow') is not None or el.get('width') == 'full':
        return avail
    if el['kind'] == 'store':
        return store_nat(cv, el, avail)
    return node_nat(cv, el, avail)


def natural_column_width(th, spec, col):
    best = 0
    for it in col['items']:
        tot = 0
        for eid in it['ids']:
            el = spec['elements'][eid]
            if isinstance(el.get('width'), (int, float)):
                tot += el['width']
            elif el.get('flow') is not None:
                tot += _flow_nat(el)
            else:
                tot += element_width(th, el, 900)
        tot += ROWGAP * (len(it['ids']) - 1)
        best = max(best, tot)
    return int(max(260, best))


def _flow_nat(el):
    w = 500
    sides = set()
    lanes = set()
    for e in el['flow']:
        for b in e.get('branches') or []:
            if b['kind'] in ('result', 'end'):
                sides.add(b['side'])
            elif b['kind'] in ('loop', 'merge'):
                lanes.add(b['side'])
            elif b['kind'] == 'port':
                lanes.add(b['side'])
    return w + 300 * len(sides) + 70 * len(lanes - sides)


def members(spec):
    """boundary id -> set of element ids inside it (through nesting)."""
    by = {b['id']: b for b in spec['boundaries']}
    memo = {}

    def get(bid):
        if bid in memo:
            return memo[bid]
        out = set()
        for x in by[bid]['contains']:
            if x in by:
                out |= get(x)
            else:
                out.add(x)
        memo[bid] = out
        return out
    return {bid: get(bid) for bid in by}


def depth_below(spec):
    """boundary id -> nesting levels inside it (0 when it holds only elements)."""
    by = {b['id']: b for b in spec['boundaries']}

    def d(bid):
        kids = [x for x in by[bid]['contains'] if x in by]
        return 0 if not kids else 1 + max(d(k) for k in kids)
    return {bid: d(bid) for bid in by}


def col_of(spec):
    out = {}
    for ci, c in enumerate(spec['columns']):
        for it in c['items']:
            for eid in it['ids']:
                out[eid] = ci
    return out


def gutters(th, spec, extra=0):
    n = len(spec['columns'])
    cnt = [0] * max(n - 1, 0)
    edges = [0] * (n + 1)          # edges[0]: left margin, edges[n]: right margin, edges[i]: gutter i-1
    cof = col_of(spec)
    pos_in_col = {}
    for ci, c in enumerate(spec['columns']):
        for k, it in enumerate(c['items']):
            for eid in it['ids']:
                pos_in_col[eid] = k
    def lab(c):
        word = th.k(c['kind']).get('word') if c['kind'] in ('create', 'read', 'update', 'delete') else None
        t = ' '.join(x for x in (word, c.get('label')) if x)
        return min(260, text_width(t, 15)) + 48 if t else 0
    links = [(c['a'], c['b'], lab(c)) for c in spec['connectors']]
    links += [(r['a'], r['b'], 80) for r in spec['references']]
    links += [(el['id'], el['about'], 0) for el in spec['elements'].values() if el.get('about')]
    need = [0] * max(n - 1, 0)
    for a, b, lw in links:
        ea, eb = a.split('.')[0], b.split('.')[0]
        ca, cb = cof[ea], cof[eb]
        if ca != cb:
            for g in range(min(ca, cb), max(ca, cb)):
                cnt[g] += 1
                need[g] = max(need[g], lw)
        elif abs(pos_in_col[ea] - pos_in_col[eb]) > 1 or '.' in a or '.' in b:
            g = ca if ca < n - 1 else ca - 1
            if 0 <= g < len(cnt):
                cnt[g] += 1
    mem = members(spec)
    dep = depth_below(spec)
    for b in spec['boundaries']:
        cols = sorted({cof[e] for e in mem[b['id']]})
        if not cols:
            continue
        lvl = dep[b['id']] + 1
        edges[cols[0]] = max(edges[cols[0]], lvl)
        edges[cols[-1] + 1] = max(edges[cols[-1] + 1], lvl)
    base = th.g['gutter']
    gw = [max(base, 40 + th.g['lane'] * 2 * cnt[g], need[g]) + extra + BPAD * 2 * (edges[g + 1])
          for g in range(len(cnt))]
    return gw, edges


def layout(th, spec, extra_gutter=0):
    """Place every element. Returns a Layout dict."""
    margin = th.g['margin']
    cols = spec['columns']
    widths = [c['width'] or natural_column_width(th, spec, c) for c in cols]
    gw, edges = gutters(th, spec, extra_gutter)
    xs = []
    x = margin + BPAD * edges[0] + (BPAD if edges[0] else 0)
    for i, w in enumerate(widths):
        xs.append(x)
        x += w + (gw[i] if i < len(gw) else 0)
    top = margin + (TITLE_H if spec.get('title') else 0)
    mem = members(spec)
    by = {b['id']: b for b in spec['boundaries']}
    parent = spec['boundary_parent']

    def chain(eid):
        out = []
        p = parent.get(eid)
        while p:
            out.append(p)
            p = parent.get(p)
        return out          # innermost first

    spacing = th.g['spacing']
    placed = {}             # eid -> dict(x, y, w, h, info)
    ptr = [0] * len(cols)
    ybot = [top] * len(cols)
    prev_ch = [set() for _ in cols]
    rel_cache = {}

    def measure(eid, w):
        key = (eid, w)
        if key not in rel_cache:
            cv = Canvas(th)
            cv.tagdefs = th._tagdefs
            rel_cache[key] = draw_element(cv, spec['elements'][eid], 0, 0, w)
        return rel_cache[key]

    def anchor_y(ref, align):
        parts = ref.split('.')
        p = placed.get(parts[0])
        if p is None:
            return None
        if len(parts) == 1:
            return p['y'] if align == 'top' else p['y'] + p['h'] / 2
        info = p['info']
        el = spec['elements'][parts[0]]
        if el['kind'] == 'store':
            t, th_ = info['tables'][parts[1]]
            return p['y'] + t if align == 'top' else p['y'] + t + 13
        if parts[1] in info.get('ids', {}):
            g = info['ids'][parts[1]]
            return p['y'] + g['top'] if align == 'top' else p['y'] + g['top'] + min(g['h'] / 2, 30)
        s, ex, ey = info['ports'][parts[1]]
        return p['y'] + ey
    total = sum(len(c['items']) for c in cols)
    done = 0
    while done < total:
        progress = False
        for ci, c in enumerate(cols):
            while ptr[ci] < len(c['items']):
                it = c['items'][ptr[ci]]
                if it['beside'] and it['beside'].split('.')[0] not in placed:
                    break
                ids = it['ids']
                cw = widths[ci]
                n = len(ids)
                wts = it['widths'] or [1] * n
                share = [(cw - ROWGAP * (n - 1)) * wv / sum(wts) for wv in wts]
                ch = set()
                for eid in ids:
                    ch |= set(chain(eid))
                opened = ch - prev_ch[ci]
                closed = prev_ch[ci] - ch
                gap = it['gap'] if it['gap'] is not None else spacing
                if ptr[ci] == 0:
                    gap = 0
                y = ybot[ci] + gap + BAND * len(opened) + BPAD * len(closed)
                if it['beside']:
                    infos = []
                    hmax = 0
                    for k, eid in enumerate(ids):
                        ew = element_width(th, spec['elements'][eid], share[k])
                        hmax = max(hmax, measure(eid, ew)['h'])
                    ay = anchor_y(it['beside'], it['align'])
                    want = ay if it['align'] == 'top' else ay - hmax / 2
                    y = max(y, want)
                xx = xs[ci]
                hrow = 0
                for k, eid in enumerate(ids):
                    ew = element_width(th, spec['elements'][eid], share[k])
                    ex = xx + (share[k] - ew) / 2
                    info = measure(eid, ew)
                    placed[eid] = dict(x=ex, y=y, w=ew, h=info['h'], info=info, col=ci)
                    hrow = max(hrow, info['h'])
                    xx += share[k] + ROWGAP
                ybot[ci] = y + hrow
                prev_ch[ci] = ch
                ptr[ci] += 1
                done += 1
                progress = True
        if not progress:
            stuck = [c['items'][ptr[ci]]['path'] for ci, c in enumerate(cols) if ptr[ci] < len(c['items'])]
            raise LayoutError(f'{stuck[0]}.beside: it waits on an element that waits on it (a cycle)')
    # ---- boundaries, innermost first ----
    dep = depth_below(spec)
    frames = {}
    for b in sorted(spec['boundaries'], key=lambda b: dep[b['id']]):
        bid = b['id']
        lvl = dep[bid] + 1
        percol = {}
        for eid in mem[bid]:
            p = placed[eid]
            ci = p['col']
            t, btm = percol.get(ci, (1e9, -1e9))
            percol[ci] = (min(t, p['y']), max(btm, p['y'] + p['h']))
        for kid in [x for x in b['contains'] if x in by]:
            for ci, (t, btm) in frames[kid]['percol'].items():
                t0, b0 = percol.get(ci, (1e9, -1e9))
                percol[ci] = (min(t0, t), max(b0, btm))
        own = {}
        for ci, (t, btm) in percol.items():
            inner = any(x in by and ci in frames[x]['percol'] for x in b['contains'])
            own[ci] = (t - (BAND if True else 0), btm + BPAD)
        ci_s = sorted(own)
        x0 = xs[ci_s[0]] - BPAD * lvl
        x1 = xs[ci_s[-1]] + widths[ci_s[-1]] + BPAD * lvl
        ftop = min(t for t, _ in own.values())
        bots = [own[ci][1] for ci in ci_s]
        rect = b['shape'] == 'rect' or len(ci_s) == 1 or max(bots) - min(bots) < 120
        if rect:
            poly = [(x0, ftop), (x1, ftop), (x1, max(bots)), (x0, max(bots))]
        else:
            poly = [(x0, ftop), (x1, ftop), (x1, bots[-1])]
            for k in range(len(ci_s) - 1, 0, -1):
                if bots[k] == bots[k - 1]:
                    continue
                c_hi, c_lo = ci_s[k], ci_s[k - 1]
                gx = (xs[c_lo] + widths[c_lo] + xs[c_hi]) / 2
                poly += [(gx, bots[k]), (gx, bots[k - 1])]
            poly.append((x0, bots[0]))
        frames[bid] = dict(b=b, poly=poly, percol={ci: (ftop, bt) for ci, (_, bt) in own.items()},
                           label=(x0 + 16, ftop + 30), level=lvl)
    W = max([p['x'] + p['w'] for p in placed.values()] + [0]) + margin
    for fr in frames.values():
        W = max(W, max(px for px, _ in fr['poly']) + margin)
    H = max([p['y'] + p['h'] for p in placed.values()] + [0])
    for fr in frames.values():
        H = max(H, max(py for _, py in fr['poly']))
    return dict(placed=placed, xs=xs, widths=widths, gutters=gw, frames=frames, W=W, H=H + margin, top=top)
