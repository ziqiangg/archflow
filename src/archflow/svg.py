"""SVG canvas: primitives, arrowhead markers and the late (halo) text layer.

Everything drawn is also recorded (boxes, texts, lines) so `check` can lint the
geometry without parsing the SVG.
"""
from xml.sax.saxutils import escape

from .textfit import text_width


def f(v):
    """Format a coordinate: one decimal at most, no trailing .0."""
    r = round(float(v), 1)
    if r == int(r):
        return str(int(r))
    return f'{r:.1f}'


def pts_d(pts):
    return 'M' + ' L'.join(f'{f(a)},{f(b)}' for a, b in pts)


class Canvas:
    def __init__(self, theme):
        self.th = theme
        self.body = []
        self.late = []         # drawn last, with a halo, so lines pass behind
        self.markers = {}
        self.texts = []        # dicts: x0, y0, x1, y1, text, within, size, late
        self.boxes = []        # dicts: x0, y0, x1, y1, kind, id
        self.lines = []        # (x1, y1, x2, y2, owner)
        self.tagdefs = getattr(theme, "_tagdefs", {})

    # ---------- recording ----------
    def _rec_text(self, x, y, t, size, anchor, mono, bold, within, late):
        w = text_width(t, size, mono, bold)
        x0 = x if anchor == 'start' else (x - w / 2 if anchor == 'middle' else x - w)
        self.texts.append(dict(x0=x0, y0=y - size * 0.8, x1=x0 + w, y1=y + size * 0.25, text=t,
                               within=within, size=size, late=late))

    def rec_box(self, x, y, w, h, kind, id=None):
        self.boxes.append(dict(x0=x, y0=y, x1=x + w, y1=y + h, kind=kind, id=id))

    # ---------- text ----------
    def text(self, x, y, t, size=17, bold=False, color=None, anchor='start', mono=False, halo=False,
             italic=False, within=None, late=False):
        if late:
            self.late.append((x, y, t, size, bold, color, anchor, mono, italic, within))
            return
        self._rec_text(x, y, t, size, anchor, mono, bold, within, halo)
        color = color or self.th.color('dark')
        fam = f' font-family="{self.th.fonts["mono"]}"' if mono else ''
        b = ' font-weight="bold"' if bold else ''
        it = ' font-style="italic"' if italic else ''
        h = (f' stroke="{self.th.color("halo")}" stroke-width="6" paint-order="stroke" stroke-linejoin="round"'
             if halo else '')
        self.body.append(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" text-anchor="{anchor}" fill="{color}"'
                         f'{fam}{b}{it}{h}>{escape(t)}</text>')

    def raw_text(self, x, y, spans, size, color, mono=False, record='', within=None):
        """A text element built from pre-escaped tspans."""
        fam = f' font-family="{self.th.fonts["mono"]}"' if mono else ''
        self._rec_text(x, y, record, size, 'start', mono, False, within, False)
        self.body.append(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" fill="{color}"{fam}>{spans}</text>')

    def flush_late(self):
        for x, y, t, size, bold, color, anchor, mono, italic, within in self.late:
            self.text(x, y, t, size, bold, color, anchor, mono, True, italic, within)
        self.late = []

    # ---------- shapes ----------
    def rect(self, x, y, w, h, fill, stroke, rx=0, sw=2.0, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.body.append(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(rx)}" '
                         f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def path(self, d, fill='none', stroke=None, sw=2.0, dash=None, extra=''):
        da = f' stroke-dasharray="{dash}"' if dash else ''
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
        self.body.append(f'<path d="{d}" fill="{fill}"{st}{da}{extra}/>')

    def line(self, x1, y1, x2, y2, stroke, sw=1.6, dash=None, owner=None):
        da = f' stroke-dasharray="{dash}"' if dash else ''
        self.body.append(f'<line x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" stroke="{stroke}" '
                         f'stroke-width="{sw}"{da}/>')
        if owner:
            self.lines.append((x1, y1, x2, y2, owner))

    def circle(self, cx, cy, r, fill, stroke=None, sw=2.0):
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
        self.body.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{fill}"{st}/>')

    def box(self, x, y, w, h, kind, id=None, rx=None, sw=None, record=True):
        """A box in the shape the theme gives `kind`."""
        st = self.th.k(kind)
        fill, stroke = st['fill'], st['stroke']
        sw = st['width'] if sw is None else sw
        rx = st['radius'] if rx is None else rx
        dash = self.th.dash(kind)
        shape = st.get('shape', 'rect')
        if shape == 'parallelogram':
            s = 14
            self.path(f'M{f(x+s)},{f(y)} H{f(x+w)} L{f(x+w-s)},{f(y+h)} H{f(x)} Z', fill, stroke, sw, dash)
        elif shape == 'pentagon':
            p = min(20, h / 2)
            self.path(f'M{f(x)},{f(y)} H{f(x+w-p)} L{f(x+w)},{f(y+h/2)} L{f(x+w-p)},{f(y+h)} H{f(x)} Z',
                      fill, stroke, sw, dash)
        elif shape == 'gate':
            self.rect(x, y, w, h, fill, stroke, rx, sw, dash)
            self.line(x + 6, y + min(rx, 10), x + 6, y + h - min(rx, 10), stroke, 4)
        elif shape == 'double':
            self.rect(x, y, w, h, fill, stroke, rx, sw, dash)
            self.rect(x + 4, y + 4, w - 8, h - 8, 'none', stroke, max(0, rx - 2), sw, dash)
        elif shape == 'folded':
            c = 16
            self.path(f'M{f(x)},{f(y)} H{f(x+w-c)} L{f(x+w)},{f(y+c)} V{f(y+h)} H{f(x)} Z', fill, stroke, sw, dash)
            self.path(f'M{f(x+w-c)},{f(y)} V{f(y+c)} H{f(x+w)}', 'none', stroke, sw)
        elif shape == 'pill':
            self.rect(x, y, w, h, fill, stroke, min(h / 2, rx), sw, dash)
        else:
            self.rect(x, y, w, h, fill, stroke, rx, sw, dash)
        if record:
            self.rec_box(x, y, w, h, kind, id)

    def bar(self, x1, x2, y):
        """Fork or join bar."""
        self.rect(x1, y - 3, x2 - x1, 6, self.th.k('bar')['fill'], 'none', 0, 0)

    def gap(self, x, y, r=7):
        """A white disc that breaks a line drawn earlier, where a later line crosses it."""
        self.circle(x, y, r, self.th.color('background'))

    def bullseye(self, cx, cy):
        st = self.th.k('end')
        self.circle(cx, cy, 10, self.th.color('background'), st['stroke'], 2)
        self.circle(cx, cy, 5.5, st['fill'])

    def dot(self, cx, cy):
        self.circle(cx, cy, 9, self.th.k('start')['fill'])

    # ---------- arrows ----------
    def marker(self, head, size, color, start=False):
        key = (head, size, color, start)
        if key not in self.markers:
            self.markers[key] = f'm{len(self.markers)}'
        return self.markers[key]

    def arrow(self, pts, kind='data', head=True, two_way=False, async_=False, owner=None, color=None,
              dash=None, sw=None):
        st = self.th.k(kind)
        color = color or st['stroke']
        sw = st['width'] if sw is None else sw
        dash = self.th.dash(kind) if dash is None else (dash or None)
        hd = st.get('head', 'triangle')
        if async_ and hd == 'triangle':
            hd = self.th.k('async').get('head', 'open')
        size = st.get('head_size', 13)
        extra = ''
        if head and hd in ('triangle', 'open'):
            extra += f' marker-end="url(#{self.marker(hd, size, color)})"'
            if two_way:
                extra += f' marker-start="url(#{self.marker(hd, size, color, True)})"'
        self.path(pts_d(pts), 'none', color, sw, dash, extra)
        if owner:
            for (a, b), (c, d) in zip(pts, pts[1:]):
                self.lines.append((a, b, c, d, owner))

    def defs(self):
        out = []
        for (head, size, color, start), mid in self.markers.items():
            orient = 'auto-start-reverse' if start else 'auto'
            half = size / 2
            if head == 'open':
                body = (f'<path d="M1,1 L{f(size-1)},{f(half)} L1,{f(size-1)}" fill="none" stroke="{color}" '
                        f'stroke-width="2"/>')
            else:
                body = f'<path d="M0,0 L{f(size)},{f(half)} L0,{f(size)} z" fill="{color}"/>'
            out.append(f'<marker id="{mid}" markerUnits="userSpaceOnUse" markerWidth="{f(size)}" '
                       f'markerHeight="{f(size)}" refX="{f(size-1)}" refY="{f(half)}" orient="{orient}">'
                       f'{body}</marker>')
        return '<defs>' + ''.join(out) + '</defs>'

    def svg(self, width, height, title=None):
        self.flush_late()
        t = f'<title>{escape(title)}</title>' if title else ''
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(width)} {f(height)}" width="{f(width)}" '
                f'height="{f(height)}" font-family="{self.th.fonts["sans"]}">{t}' + self.defs() +
                f'<rect width="{f(width)}" height="{f(height)}" fill="{self.th.color("background")}"/>\n' +
                '\n'.join(self.body) + '\n</svg>\n')


# ---------- paths with gaps where they cross ----------
def segments(pts):
    return list(zip(pts, pts[1:]))


def crossing(s1, s2, margin=4):
    """Point where a horizontal and a vertical segment cross inside both, or None."""
    (a, b), (c, d) = s1
    (p, q), (r, s) = s2
    h1, h2 = b == d, q == s
    if h1 == h2:
        return None
    if not h1:
        (a, b), (c, d), (p, q), (r, s) = (p, q), (r, s), (a, b), (c, d)
    # (a,b)-(c,d) horizontal, (p,q)-(r,s) vertical
    x, y = p, b
    if min(a, c) + margin < x < max(a, c) - margin and min(q, s) + margin < y < max(q, s) - margin:
        return (x, y)
    return None


def path_crossings(pa, pb):
    out = []
    for s1 in segments(pa):
        if s1[0] == s1[1]:
            continue
        for s2 in segments(pb):
            if s2[0] == s2[1]:
                continue
            c = crossing(s1, s2)
            if c:
                out.append(c)
    return out


def draw_paths(cv, paths, earlier=()):
    """Draw paths in order. A later path stays whole; each earlier path it crosses gets a gap.
    paths: dicts with pts, kind and optional head, two_way, async_, owner. Returns the crossing points."""
    done = list(earlier)
    found = []
    for p in paths:
        for q in done:
            for c in path_crossings(q['pts'], p['pts']):
                cv.gap(*c)
                found.append(c)
        cv.arrow(p['pts'], p.get('kind', 'data'), p.get('head', True), p.get('two_way', False),
                 p.get('async_', False), p.get('owner'), p.get('color'))
        done.append(p)
    return found
