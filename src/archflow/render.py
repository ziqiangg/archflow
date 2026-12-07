"""Build a diagram from a spec: layout, elements, routed connectors, legend; then SVG, PNG and crops."""
import math
import os
import tempfile

from . import legend as LG
from .layout import layout, draw_element, BPAD
from .route import Router, Port, place_label, E, W, S, N, rects_overlap, seg_rect
from .store import crow, card_text
from .svg import Canvas, draw_paths, f
from .theme import Theme, CRUD


class Diagram:
    """Everything `check` needs: the canvas records, layout, routes, labels and the SVG."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


def make_theme(spec, theme=None):
    th = theme or Theme.load(spec.get('theme'), override={'global': spec.get('settings') or {}})
    th._tagdefs = {k: (v['prefix'], th.tag_color(k, i)) for i, (k, v) in enumerate(spec['tags'].items())}
    return th


def _border_fn(th, kind, rect):
    shape = th.k(kind).get('shape')
    x0, y0, x1, y1 = rect
    h = y1 - y0

    def fn(side, c):
        if shape == 'parallelogram' and side in 'LR':
            return (x0 + 14 * (y1 - c) / h, c) if side == 'L' else (x1 - 14 * (c - y0) / h, c)
        if shape == 'pentagon' and side == 'R':
            return None
        if shape == 'pill' and side in 'LR':
            r = min(h / 2, th.k(kind).get('radius', 20))
            if not (y0 + r <= c <= y1 - r):
                return None
        return {'L': (x0, c), 'R': (x1, c), 'T': (c, y0), 'B': (c, y1)}[side]
    return fn


class _Ends:
    """Resolves connector references to router ports."""

    def __init__(self, th, spec, lay, infos):
        self.th, self.spec, self.lay, self.infos = th, spec, lay, infos

    def fixed(self, ref, role):
        """Fixed ports (with coordinates the grid must contain), or None for free box sides."""
        parts = ref.split('.')
        el = self.spec['elements'][parts[0]]
        p = self.lay['placed'][parts[0]]
        info = self.infos[parts[0]]
        x, y, w, h = p['x'], p['y'], p['w'], p['h']
        if el['kind'] == 'store':
            if len(parts) == 1:
                return None
            t, th_ = info['tables'][parts[1]]
            if len(parts) == 3:
                ys = [info['tables'][(parts[1], parts[2])] - 5]
            else:
                ys = [t + 13] + ([t + th_ - 12] if th_ > 50 else [])
            return [Port((xx, yy), d, cost=k * 20) for k, yy in enumerate(ys) for xx, d in ((x, W), (x + w, E))]
        if el.get('flow') is not None and info.get('lr'):
            if len(parts) == 1:
                if role == 'dst':
                    ex, ay = info['entry']
                    return [Port((x, ay), W, tail=[(ex - 1, ay)])]
                if role == 'src' and info.get('exit'):
                    ex, ay = info['exit']
                    return [Port((x + w, ay), E, tail=[(ex, ay)])]
                return None
            if parts[1] in info['ids']:
                g = info['ids'][parts[1]]
                cxe = (g['xl'] + g['xr']) / 2
                return [Port((cxe, y), N, tail=[(cxe, g['top'])]), Port((cxe, y + h), S, tail=[(cxe, g['top'] + g['h'])])]
            s, ex, ey = info['ports'][parts[1]]
            return [Port((ex, ey), S)]
        if el.get('flow') is not None:
            if len(parts) == 1:
                if role == 'dst':
                    cx = info['entry'][0]
                    return [Port((cx, y), N, tail=[(cx, info['entry'][1] - 1)])]
                if role == 'src' and info.get('exit'):
                    cx, ey = info['exit']
                    return [Port((cx, y + h), S, tail=[(cx, ey)])]
                return None
            if parts[1] in info['ids']:
                g = info['ids'][parts[1]]
                ys = [g['top'] + min(g['h'] / 2, 30)] + ([g['top'] + g['h'] - 14] if g['h'] > 64 else [])
                out = []
                busy = g.get('busy', [])
                for k, yy in enumerate(ys):
                    taken = {sd for sd, by in busy if abs(by - yy) < 8}
                    if 'left' in g.get('sides', ('left', 'right')) and 'left' not in taken:
                        out.append(Port((x, yy), W, tail=[(g['xl'], yy)], cost=k * 20))
                    if 'right' in g.get('sides', ('left', 'right')) and 'right' not in taken:
                        out.append(Port((x + w, yy), E, tail=[(g['xr'], yy)], cost=k * 20))
                return out
            s, ex, ey = info['ports'][parts[1]]
            return [Port((ex, ey), E if s == 'right' else W)]
        return None

    def _first_step_ports(self, router, ref, role, rect):
        """More ways into a top-down flow when its entry is taken by a line of another kind:
        through the box's top edge straight down onto the first step's top, so the line ends on
        a step, never on the bare box edge."""
        info = self.infos[ref]
        fb = info.get('first_box')
        if role != 'dst' or info.get('lr') or not fb or info.get('first') not in ('action', 'control'):
            return []
        xl, xr, top = fb
        cx = info['entry'][0]
        clear = rect[0] + info.get('head_w', 0) + 12     # not through the box's title and subtitle
        out = []
        for x in router.xs:
            if max(xl + 24, clear) <= x <= xr - 24 and abs(x - cx) >= 30:
                out.append(Port((x, rect[1]), N, tail=[(x, top - 1)], cost=600 + abs(x - cx) * 0.3, fixed=True))
        return out

    def ports(self, router, ref, role):
        fx = self.fixed(ref, role)
        if fx is not None:
            for p in fx:
                p.fixed = True
            el = self.spec['elements'][ref.split('.')[0]]
            if '.' not in ref and el.get('flow') is not None:
                # the flow's entry or exit first; its sides when that is taken
                p = self.lay['placed'][ref]
                rect = (p['x'], p['y'], p['x'] + p['w'], p['y'] + p['h'])
                extra = router.box_ports(rect, 'LRTB')
                for q in extra:
                    q.cost += 2000
                return fx + self._first_step_ports(router, ref, role, rect) + extra
            return fx
        parts = ref.split('.')
        el = self.spec['elements'][parts[0]]
        p = self.lay['placed'][parts[0]]
        rect = (p['x'], p['y'], p['x'] + p['w'], p['y'] + p['h'])
        if el['kind'] == 'store':
            return router.box_ports(rect, 'LR', avoid_corner=24)
        kind = el['kind']
        return router.box_ports(rect, 'LRTB', border=_border_fn(self.th, kind, rect))


def _links(spec):
    """All routed links: connectors, references and note links, as dicts."""
    out = []
    for c in spec['connectors']:
        out.append(dict(c, link='connector'))
    for r in spec['references']:
        out.append(dict(a=r['a'], b=r['b'], kind='reference', label=r['label'], card=r['card'], async_=False,
                        two_way=False, via=[], path=r['path'], link='reference'))
    for el in spec['elements'].values():
        if el.get('about'):
            out.append(dict(a=el['id'], b=el['about'], kind='note_link', label='', async_=False, two_way=False,
                            via=[], path=el['path'] + '.about', link='note'))
    return out


def _via_regions(router, lay, via):
    regions = []
    for v in via:
        side, eid = v.split(':', 1)
        p = lay['placed'][eid]
        x0, y0, x1, y1 = p['x'], p['y'], p['x'] + p['w'], p['y'] + p['h']
        if side == 'left':
            r = (x0 - 80, y0, x0 - 10, y1)
        elif side == 'right':
            r = (x1 + 10, y0, x1 + 80, y1)
        elif side == 'above':
            r = (x0, y0 - 80, x1, y0 - 10)
        else:
            r = (x0, y1 + 10, x1, y1 + 80)
        nodes = [(i, j) for i, x in enumerate(router.xs) for j, y in enumerate(router.ys)
                 if r[0] <= x <= r[2] and r[1] <= y <= r[3]]
        regions.append(nodes)
    return regions


def _poly_edges(poly):
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(poly, poly[1:] + poly[:1])]


def _point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def rect_hits_poly(r, poly):
    x0, y0, x1, y1 = r
    if any(_point_in_poly(px, py, poly) for px, py in [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]):
        return True
    if any(x0 <= px <= x1 and y0 <= py <= y1 for px, py in poly):
        return True
    return any(seg_rect(((a, b), (c, d)), r, 0) for a, b, c, d in _poly_edges(poly))


def build(spec, theme=None):
    th = make_theme(spec, theme)
    last_err = None
    for attempt in range(4):
        lay = layout(th, spec, extra_gutter=attempt * 3 * th.g['lane'])
        d = _build_once(th, spec, lay)
        if not d.failed or attempt == 3:
            return d
    return d


def _build_once(th, spec, lay):
    cv = Canvas(th)
    cv.tagdefs = th._tagdefs
    margin = th.g['margin']
    # frames first (outermost first) so everything sits on top of them
    frame_lines = []
    frame_labels = []
    for bid, fr in sorted(lay['frames'].items(), key=lambda kv: -kv[1]['level']):
        b = fr['b']
        st = th.k(b['kind'])
        pts = fr['poly']
        d = 'M' + ' L'.join(f'{f(a)},{f(c)}' for a, c in pts) + ' Z'
        cv.path(d, st['fill'], st['stroke'], st['width'], th.dash(b['kind']), ' stroke-linejoin="round"')
        frame_lines += _poly_edges(pts)
        lx, ly = fr['label']
        cv.text(lx, ly, b['label'], st['title_size'], True, th.text_color(b['kind']), late=True)
        from .textfit import text_width
        frame_labels.append((lx, ly - 18, lx + text_width(b['label'], st['title_size'], bold=True), ly + 6))
    infos = {}
    wrapped = []
    for eid, p in lay['placed'].items():
        info = draw_element(cv, spec['elements'][eid], p['x'], p['y'], p['w'])
        infos[eid] = info
        wrapped += info.get('wrapped', [])
        p['h'] = info['h']
    # ---- routing ----
    obstacles = [(p['x'], p['y'], p['x'] + p['w'], p['y'] + p['h']) for p in lay['placed'].values()]
    ends = _Ends(th, spec, lay, infos)
    links = _links(spec)
    fx, fy = set(), set()
    for lk in links:
        for ref, role in ((lk['a'], 'src'), (lk['b'], 'dst')):
            for pt in ends.fixed(ref, role) or []:
                (fy if pt.out in (E, W) else fx).add(pt.border[1] if pt.out in (E, W) else pt.border[0])
    for a, b, c, d in frame_lines:
        if a == c:
            fx.add(a)
        if b == d:
            fy.add(b)
    Wd = lay['W'] + 200
    Hd = lay['H'] + 200
    router = Router(Wd, Hd, th.g['lane'], obstacles, fx, fy, frame_lines)

    def order(lk):
        fixed_n = sum(1 for ref, role in ((lk['a'], 'src'), (lk['b'], 'dst')) if ends.fixed(ref, role))
        pa = lay['placed'][lk['a'].split('.')[0]]
        pb = lay['placed'][lk['b'].split('.')[0]]
        dist = abs(pa['x'] - pb['x']) + abs(pa['y'] - pb['y'])
        return (-fixed_n, -dist)
    routes = []
    failed = []
    used_fixed = set()
    for lk in sorted(links, key=order):
        src = ends.ports(router, lk['a'], 'src')
        dst = ends.ports(router, lk['b'], 'dst')
        key = (lk['kind'], lk['async_'], lk['two_way'])
        r = router.route(src, dst, _via_regions(router, lay, lk['via']), key)
        if r is None:
            failed.append(lk)
            a, b = src[0].border, dst[0].border
            pts = [a, (a[0], b[1]), b] if a[0] != b[0] and a[1] != b[1] else [a, b]
            routes.append(dict(lk=lk, pts=pts, src=src[0], dst=dst[0], failed=True))
        else:
            pts, sp, dp, _ = r
            routes.append(dict(lk=lk, pts=pts, src=sp, dst=dp, failed=False))
    # keep spec order for drawing (stable output)
    idx = {id(lk): i for i, lk in enumerate(links)}
    routes.sort(key=lambda r: idx[id(r['lk'])])
    paths = []
    for r in routes:
        lk = r['lk']
        kind = lk['kind']
        # a line that joins another one's run (a T junction) ends there without a head
        paths.append(dict(pts=r['pts'], kind=kind, head=kind not in ('reference', 'note_link') and
                          not getattr(r['dst'], 'join', False),
                          two_way=lk['two_way'], async_=lk['async_'], owner=lk['path']))
    inner = [q for info in infos.values() for q in info.get('paths', [])]
    crossings = draw_paths(cv, paths, earlier=inner)
    for r in routes:
        if r['lk']['kind'] == 'reference':
            col = th.k('reference')['stroke']
            card = r['lk']['card']
            for (pt, end, out) in ((r['pts'][0], card[0], r['src'].out), (r['pts'][-1], card[1], r['dst'].out)):
                dx, dy = {E: (-1, 0), W: (1, 0), S: (0, -1), N: (0, 1)}[out]
                crow(cv, pt[0], pt[1], dx, dy, end, col)
    # ---- labels ----
    boxes = [(b['x0'], b['y0'], b['x1'], b['y1']) for b in cv.boxes]
    lines = [(l[0], l[1], l[2], l[3]) for l in cv.lines] + frame_lines
    taken = list(frame_labels)
    labels = []
    for r in routes:
        lk = r['lk']
        kind = lk['kind']
        word = th.k(kind).get('word') if kind in CRUD else None
        text = lk['label']
        if word:
            text = word + (' ' + text if text else '')
        if kind == 'reference':
            text = card_text(lk['card']) + (' ' + text if text else '')
        if not text:
            continue
        color = th.k(kind)['stroke'] if kind in CRUD else th.color('muted')
        size = 15
        pl = place_label(text, size, r['pts'], boxes, lines, taken)
        if pl is None:
            labels.append(dict(text=text, placed=False, path=lk['path'], kind=kind, rect=None))
            a, b = r['pts'][0], r['pts'][1]
            cv.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 6, text, size, color=color, anchor='middle', late=True)
            continue
        x, y, anc, rect = pl
        taken.append(rect)
        cv.text(x, y, text, size, color=color, anchor=anc, late=True)
        labels.append(dict(text=text, placed=True, path=lk['path'], kind=kind, rect=rect))
    # ---- legend ----
    extras = ['crossing'] if crossings else []
    content = _extent(cv, routes, lay, margin)
    leg = _place_legend(cv, th, spec, lay, content, boxes, lines + [s for r in routes for s in _segs(r['pts'])],
                        taken, extras)
    if leg:
        LG.draw(cv, spec, leg['x'], leg['y'], leg['cols'], spec['legend']['title'])
    # ---- title and size ----
    if spec.get('title'):
        cv.text(margin, margin + 28, spec['title'], 26, True)
    x1, y1 = _extent(cv, routes, lay, margin)
    if leg:
        x1, y1 = max(x1, leg['x'] + leg['w']), max(y1, leg['y'] + leg['h'])
    Wc = x1 + margin
    if th.g.get('canvas_width'):
        Wc = max(Wc, th.g['canvas_width'])
    Hc = y1 + margin
    svg = cv.svg(Wc, Hc, spec.get('title') or None)
    return Diagram(svg=svg, cv=cv, lay=lay, routes=routes, failed=failed, labels=labels, legend=leg, W=Wc, H=Hc,
                   crossings=crossings, wrapped=wrapped, infos=infos, frame_lines=frame_lines, theme=th,
                   spec=spec)


def _segs(pts):
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def _extent(cv, routes, lay, margin):
    xs = [b['x1'] for b in cv.boxes] + [t['x1'] for t in cv.texts]
    ys = [b['y1'] for b in cv.boxes] + [t['y1'] for t in cv.texts]
    for r in routes:
        xs += [p[0] for p in r['pts']]
        ys += [p[1] for p in r['pts']]
    for fr in lay['frames'].values():
        xs += [p[0] for p in fr['poly']]
        ys += [p[1] for p in fr['poly']]
    for (x, y, t, size, bold, color, anchor, mono, italic, within) in cv.late:
        from .textfit import text_width
        w = text_width(t, size, mono, bold)
        xs.append(x + (w if anchor == 'start' else (w / 2 if anchor == 'middle' else 0)))
        ys.append(y + 5)
    return max(xs + [0]), max(ys + [0])


def _place_legend(cv, th, spec, lay, content, boxes, lines, taken, extras):
    place = spec['legend']['placement'] or th.g.get('legend', 'auto')
    margin = th.g['margin']
    target = th.g['aspect']
    W0, H0 = content
    polys = [fr['poly'] for fr in lay['frames'].values()]
    best = None
    sp = th.g['spacing']
    for ncols in (1, 2, 3, 4):
        w, h, cols = LG.measure(spec, th, ncols, extras)
        if not cols:
            return None
        cands = []
        if place in ('auto', 'bottom'):
            cands.append((margin, H0 + sp))
        if place in ('auto', 'right'):
            cands.append((W0 + sp, lay['top']))
        if place in ('auto', 'left'):
            cands.append((margin, lay['top']))
        if place == 'auto':
            # column starts, right of each box, and flush with the content's right edge
            xs = sorted(set(round(v, 1) for v in list(lay['xs']) + [W0 - w] +
                            [p['x'] + p['w'] + sp for p in lay['placed'].values()] if v >= margin))
            for x in xs:
                bottoms = [p['y'] + p['h'] for p in lay['placed'].values()
                           if p['x'] < x + w + 40 and p['x'] + p['w'] > x - 40]
                y0 = (max(bottoms) if bottoms else lay['top']) + sp
                cands.append((x, y0))
                below = [max(b_, d) for a, b_, c, d in lines
                         if min(a, c) < x + w + 20 and max(a, c) > x - 20 and max(b_, d) >= y0 - 20]
                if below:
                    cands.append((x, max(below) + sp))
        for (x, y) in cands:
            r = (x - 10, y - 10, x + w + 10, y + h + 10)
            if any(rects_overlap(r, b) for b in boxes):
                continue
            if any(seg_rect(((a, b_), (c, d)), r, 0) for a, b_, c, d in lines):
                continue
            if any(rects_overlap(r, t) for t in taken):
                continue
            if any(rect_hits_poly(r, poly) for poly in polys):
                continue
            Wn, Hn = max(W0, x + w) + margin, max(H0, y + h) + margin
            area = Wn * Hn
            score = area * (1 + abs(math.log((Wn / Hn) / target)))
            if place == 'left' and x != margin:
                continue
            if best is None or score < best[0]:
                best = (score, dict(x=x, y=y, w=w, h=h, cols=cols))
    if best is None:
        w, h, cols = LG.measure(spec, th, 2, extras)
        return dict(x=margin, y=H0 + sp, w=w, h=h, cols=cols)
    return best[1]


# ---------- files ----------
def html_page(svg):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="margin:0">{svg}</body></html>'


def _browser(p):
    try:
        return p.chromium.launch(channel='chrome')
    except Exception:
        return p.chromium.launch(channel='msedge')


def _playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as ex:
        raise RuntimeError('PNG output needs playwright: pip install "archflow[png]" '
                           '(it uses your installed Chrome or Edge)') from ex
    return sync_playwright


def to_png(svg, out, scale=2):
    sync_playwright = _playwright()
    with tempfile.TemporaryDirectory() as td:
        page_path = os.path.join(td, 'diagram.html')
        with open(page_path, 'w', encoding='utf-8') as fh:
            fh.write(html_page(svg))
        with sync_playwright() as p:
            b = _browser(p)
            pg = b.new_page(device_scale_factor=scale)
            pg.goto('file:///' + page_path.replace('\\', '/'))
            pg.locator('svg').first.screenshot(path=out)
            b.close()


def crops(svg, outdir, rows=3, cols=3, overlap=80, scale=2):
    """Screenshot the diagram in overlapping tiles. Returns the file paths."""
    import re
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    Wd, Hd = float(m.group(1)), float(m.group(2))
    sync_playwright = _playwright()
    os.makedirs(outdir, exist_ok=True)
    out = []
    tw, th_ = Wd / cols, Hd / rows
    with tempfile.TemporaryDirectory() as td:
        page_path = os.path.join(td, 'diagram.html')
        with open(page_path, 'w', encoding='utf-8') as fh:
            fh.write(html_page(svg))
        with sync_playwright() as p:
            b = _browser(p)
            pg = b.new_page(device_scale_factor=scale, viewport={'width': int(Wd) + 1, 'height': int(Hd) + 1})
            pg.goto('file:///' + page_path.replace('\\', '/'))
            for r in range(rows):
                for c in range(cols):
                    x0 = max(0, c * tw - overlap)
                    y0 = max(0, r * th_ - overlap)
                    x1 = min(Wd, (c + 1) * tw + overlap)
                    y1 = min(Hd, (r + 1) * th_ + overlap)
                    path = os.path.join(outdir, f'crop_r{r + 1}c{c + 1}.png')
                    pg.screenshot(path=path, clip=dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0))
                    out.append(path)
            b.close()
    return out
