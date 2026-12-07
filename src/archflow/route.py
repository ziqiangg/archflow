"""Orthogonal connector routing.

Connectors run on a grid of lanes (`lane` px apart) through the gutters between boxes.
Each connector is routed with A* in turn; the lanes it takes become occupied, so later
connectors take other lanes (greedy lane allocation) and parallel lines never overlap.
Crossing an occupied lane is allowed at a cost and later drawn with a gap. Crossing a
boundary frame costs too, so lines cross frames only where they must. Bends cost
more than length. `via:` hints make a route pass beside a named element first. Labels
go on the longest free segment, clear of lines, boxes and other labels.
"""
import bisect
import heapq

from .textfit import text_width

E, W, S, N = 0, 1, 2, 3
DIRS = {E: (1, 0), W: (-1, 0), S: (0, 1), N: (0, -1)}
OPP = {E: W, W: E, S: N, N: S}
BEND = 60
CROSS = 70
FRAME = 50        # crossing a boundary frame line
NEAR = 6
CLR = 18          # clearance between a line and a box it does not touch


def dir_of(dx, dy):
    return {(1, 0): E, (-1, 0): W, (0, 1): S, (0, -1): N}[(dx, dy)]


class Port:
    """Where a connector meets an element.
    border: the point on the element's outline; out: outward direction (E/W/S/N);
    tail: extra points from the border inward (to a step inside a component); cost: preference."""

    def __init__(self, border, out, tail=(), cost=0.0, fixed=False, join=False):
        self.border = border
        self.out = out
        self.tail = list(tail)
        self.cost = cost
        self.fixed = fixed
        self.join = join


class Router:
    def __init__(self, W, H, step, obstacles, fixed_x=(), fixed_y=(), soft_lines=()):
        self.Wd, self.Ht, self.step = W, H, step
        self.obstacles = obstacles          # list of (x0, y0, x1, y1)
        self.xs = self._lines(W, fixed_x)
        self.ys = self._lines(H, fixed_y)
        self.hocc = {}                      # iy -> set of ix (edge ix..ix+1)
        self.vocc = {}
        self.node_h = set()
        self.node_v = set()
        self.node_block = set()
        self.blocked = set()
        self.shared = set()                 # junction nodes open to the connector being routed
        self.trunks = {}                    # fixed port border -> nodes of the straight run next to it
        self.frame_h = set()                # nodes on a horizontal frame line
        self.frame_v = set()                # nodes on a vertical frame line
        for ix, x in enumerate(self.xs):
            for iy, y in enumerate(self.ys):
                for (a, b, c, d) in obstacles:
                    if a - CLR + 1 < x < c + CLR - 1 and b - CLR + 1 < y < d + CLR - 1:
                        self.blocked.add((ix, iy))
                        break
        self.xnear = [[j for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(self.xs)
                       and abs(self.xs[j] - self.xs[i]) < 8] for i in range(len(self.xs))]
        self.ynear = [[j for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(self.ys)
                       and abs(self.ys[j] - self.ys[i]) < 8] for i in range(len(self.ys))]
        for (x1, y1, x2, y2) in soft_lines:
            self._occupy_soft(x1, y1, x2, y2)

    def _lines(self, size, fixed):
        fixed = sorted(set(round(v, 1) for v in fixed))
        out = list(fixed)
        v = 0.0
        while v <= size:
            if all(abs(v - fv) >= 6 for fv in fixed):
                out.append(v)
            v += self.step
        return sorted(out)

    def ix(self, x):
        i = bisect.bisect_left(self.xs, x - 0.05)
        return i if i < len(self.xs) and abs(self.xs[i] - x) < 0.1 else None

    def iy(self, y):
        i = bisect.bisect_left(self.ys, y - 0.05)
        return i if i < len(self.ys) and abs(self.ys[i] - y) < 0.1 else None

    def _occupy_soft(self, x1, y1, x2, y2):
        if y1 == y2:
            iy = self.iy(y1)
            if iy is None:
                return
            a, b = sorted((x1, x2))
            for ix in range(len(self.xs) - 1):
                if self.xs[ix] >= a and self.xs[ix + 1] <= b:
                    self.hocc.setdefault(iy, set()).add(ix)
            self.frame_h.update((ix, iy) for ix, x in enumerate(self.xs) if a < x < b)
        elif x1 == x2:
            ix = self.ix(x1)
            if ix is None:
                return
            a, b = sorted((y1, y2))
            for iy in range(len(self.ys) - 1):
                if self.ys[iy] >= a and self.ys[iy + 1] <= b:
                    self.vocc.setdefault(ix, set()).add(iy)
            self.frame_v.update((ix, iy) for iy, y in enumerate(self.ys) if a < y < b)

    # ---------- escape nodes ----------
    def escape(self, port):
        """Grid node just outside the clearance zone, straight out from the port."""
        bx, by = port.border
        if port.out in (E, W):
            iy = self.iy(by)
            if iy is None:
                return None
            if port.out == E:
                i = bisect.bisect_left(self.xs, bx + CLR)
            else:
                i = bisect.bisect_right(self.xs, bx - CLR) - 1
            if not 0 <= i < len(self.xs):
                return None
            return (i, iy)
        ix = self.ix(bx)
        if ix is None:
            return None
        if port.out == S:
            i = bisect.bisect_left(self.ys, by + CLR)
        else:
            i = bisect.bisect_right(self.ys, by - CLR) - 1
        if not 0 <= i < len(self.ys):
            return None
        return (ix, i)

    def box_ports(self, rect, sides='LRTB', border=None, avoid_corner=16):
        """Candidate ports on the sides of a box, one per lane line."""
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        out = []
        for s in sides:
            if s in 'LR':
                for y in self.ys:
                    if y0 + avoid_corner <= y <= y1 - avoid_corner:
                        bx = x0 if s == 'L' else x1
                        pt = border(s, y) if border else (bx, y)
                        if pt:
                            out.append(Port(pt, W if s == 'L' else E, cost=abs(y - cy) * 0.15))
            else:
                for x in self.xs:
                    if x0 + avoid_corner <= x <= x1 - avoid_corner:
                        by = y0 if s == 'T' else y1
                        pt = border(s, x) if border else (x, by)
                        if pt:
                            out.append(Port(pt, N if s == 'T' else S, cost=abs(x - cx) * 0.15))
        return out

    # ---------- search ----------
    def _free(self, n):
        if n in self.shared:
            return True
        return 0 <= n[0] < len(self.xs) and 0 <= n[1] < len(self.ys) and n not in self.blocked \
            and n not in self.node_block

    def _search(self, starts, goals, final=True):
        """starts: list of (node, dir, cost). goals: node -> (inward dir or None, cost, payload)."""
        if not goals:
            return None
        gx = [self.xs[n[0]] for n in goals]
        gy = [self.ys[n[1]] for n in goals]
        bx0, bx1, by0, by1 = min(gx), max(gx), min(gy), max(gy)

        def h(n):
            x, y = self.xs[n[0]], self.ys[n[1]]
            dx = max(bx0 - x, 0, x - bx1)
            dy = max(by0 - y, 0, y - by1)
            return dx + dy

        pq = []
        best = {}
        came = {}
        cnt = 0
        for node, d, c in starts:
            if not self._free(node):
                continue
            st = (node, d)
            if c < best.get(st, 1e18):
                best[st] = c
                came[st] = None
                cnt += 1
                heapq.heappush(pq, (c + h(node), cnt, c, st))
        while pq:
            _, _, g, st = heapq.heappop(pq)
            if st == 'END':
                break
            if g > best.get(st, 1e18):
                continue
            node, d = st
            if node in goals:
                inward, gc, payload = goals[node]
                extra = gc + (BEND if (inward is not None and d != inward) else 0)
                tot = g + extra
                if tot < best.get('END', 1e18):
                    best['END'] = tot
                    came['END'] = (st, payload)
                    cnt += 1
                    heapq.heappush(pq, (tot, cnt, tot, 'END'))
            occupied_here = (node in self.node_h or node in self.node_v) and node not in self.shared
            for nd, (dx, dy) in DIRS.items():
                if d is not None and nd == OPP[d]:
                    continue
                if d is not None and nd != d and occupied_here:
                    continue          # no bends on another line
                nn = (node[0] + dx, node[1] + dy)
                if not self._free(nn):
                    continue
                if nd in (E, W):
                    e = min(node[0], nn[0])
                    if e in self.hocc.get(node[1], ()) or any(e in self.hocc.get(j, ()) for j in self.ynear[node[1]]):
                        continue
                    length = abs(self.xs[nn[0]] - self.xs[node[0]])
                    c = length
                    if nn in self.node_v:
                        c += CROSS
                    if nn in self.frame_v:
                        c += FRAME
                    if e in self.hocc.get(node[1] - 1, ()) or e in self.hocc.get(node[1] + 1, ()):
                        c += NEAR
                else:
                    e = min(node[1], nn[1])
                    if e in self.vocc.get(node[0], ()) or any(e in self.vocc.get(j, ()) for j in self.xnear[node[0]]):
                        continue
                    length = abs(self.ys[nn[1]] - self.ys[node[1]])
                    c = length
                    if nn in self.node_h:
                        c += CROSS
                    if nn in self.frame_h:
                        c += FRAME
                    if e in self.vocc.get(node[0] - 1, ()) or e in self.vocc.get(node[0] + 1, ()):
                        c += NEAR
                if d is not None and nd != d:
                    c += BEND
                ng = g + c
                ns = (nn, nd)
                if ng < best.get(ns, 1e18):
                    best[ns] = ng
                    came[ns] = st
                    cnt += 1
                    heapq.heappush(pq, (ng + h(nn), cnt, ng, ns))
        if 'END' not in came:
            return None
        st, payload = came['END']
        nodes = []
        while st is not None:
            nodes.append(st)
            st = came[st]
        nodes.reverse()
        return nodes, payload, best['END']

    def route(self, src_ports, dst_ports, via_regions=(), key=None):
        """Returns (points, src_port, dst_port, cost) or None.
        A fixed port that an earlier connector already uses is joined, not reused: the new
        connector meets the earlier one's straight run next to that port (a T junction)."""
        self.shared = set()
        self.key = key
        try:
            return self._route(src_ports, dst_ports, via_regions)
        finally:
            self.shared = set()

    def _route(self, src_ports, dst_ports, via_regions):
        starts = []
        smap = {}
        for p in src_ports:
            if p.fixed and (p.border, 'src', self.key) in self.trunks:
                for n in self.trunks[(p.border, 'src', self.key)]:
                    self.shared.add(n)
                    starts.append((n, None, 0))
                    smap.setdefault(n, Port((self.xs[n[0]], self.ys[n[1]]), None, join=True))
                continue
            n = self.escape(p)
            if n is None or not self._free(n):
                continue
            stub = abs(self.xs[n[0]] - p.border[0]) + abs(self.ys[n[1]] - p.border[1])
            starts.append((n, p.out, stub + p.cost))
            smap.setdefault(n, p)
        goals = {}
        for p in dst_ports:
            if p.fixed and (p.border, 'dst', self.key) in self.trunks:
                for n in self.trunks[(p.border, 'dst', self.key)]:
                    self.shared.add(n)
                    goals[n] = (None, 0, Port((self.xs[n[0]], self.ys[n[1]]), None, join=True))
                continue
            n = self.escape(p)
            if n is None or not self._free(n):
                continue
            stub = abs(self.xs[n[0]] - p.border[0]) + abs(self.ys[n[1]] - p.border[1])
            if n not in goals or goals[n][1] > stub + p.cost:
                goals[n] = (OPP[p.out], stub + p.cost, p)
        if not starts or not goals:
            return None
        chain = []
        cur = starts
        total = 0
        for region in via_regions:
            rg = {n: (None, 0, None) for n in region if self._free(n)}
            r = self._search(cur, rg)
            if not r:
                return None
            nodes, _, c = r
            chain += nodes if not chain else nodes[1:]
            last = nodes[-1]
            cur = [(last[0], last[1], 0)]
            total += c
        r = self._search(cur, goals)
        if not r:
            return None
        nodes, dst, c = r
        chain += nodes if not chain else nodes[1:]
        total += c
        first = chain[0][0]
        src = smap.get(first) or src_ports[0]
        pts = [(self.xs[n[0]], self.ys[n[1]]) for n, _ in chain]
        pts = list(reversed(src.tail)) + [src.border] + pts + [dst.border] + dst.tail
        pts = simplify(pts)
        self.occupy(chain)
        nodes_only = [n for n, _ in chain]
        if src.fixed and not src.join:
            self.trunks.setdefault((src.border, 'src', self.key), _run(nodes_only))
        if dst.fixed and not dst.join:
            self.trunks.setdefault((dst.border, 'dst', self.key), list(reversed(_run(list(reversed(nodes_only))))))
        return pts, src, dst, total

    def occupy(self, chain):
        nodes = [n for n, _ in chain]
        for k, n in enumerate(nodes):
            if k == 0 or k == len(nodes) - 1:
                self.node_block.add(n)
        for a, b in zip(nodes, nodes[1:]):
            if a[1] == b[1]:
                self.hocc.setdefault(a[1], set()).add(min(a[0], b[0]))
                self.node_h.update([a, b])
            else:
                self.vocc.setdefault(a[0], set()).add(min(a[1], b[1]))
                self.node_v.update([a, b])
        for k in range(1, len(nodes) - 1):
            p, n, q = nodes[k - 1], nodes[k], nodes[k + 1]
            if (p[0] == n[0]) != (n[0] == q[0]):
                self.node_block.add(n)


def _run(nodes):
    """The straight run at the start of a node list (without its far bend)."""
    if len(nodes) < 2:
        return list(nodes)
    vertical = nodes[0][0] == nodes[1][0]
    out = [nodes[0]]
    for a, b in zip(nodes, nodes[1:]):
        if (a[0] == b[0]) != vertical:
            break
        out.append(b)
    if len(out) < len(nodes):
        out = out[:-1]          # the bend node is blocked
    return out


def simplify(pts):
    """Drop repeated and collinear points."""
    out = []
    for p in pts:
        p = (round(p[0], 1), round(p[1], 1))
        if out and p == out[-1]:
            continue
        out.append(p)
    k = 1
    while k < len(out) - 1:
        a, b, c = out[k - 1], out[k], out[k + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            out.pop(k)
        else:
            k += 1
    return out


# ---------- labels ----------
def rects_overlap(a, b, pad=0):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def seg_rect(seg, r, pad=2):
    (x1, y1), (x2, y2) = seg
    return rects_overlap((min(x1, x2) - pad, min(y1, y2) - pad, max(x1, x2) + pad, max(y1, y2) + pad), r)


def place_label(text, size, pts, boxes, lines, taken, bold=False):
    """Find a spot beside the longest free segment. Returns (x, y, anchor, rect) or None."""
    w = text_width(text, size, bold=bold)
    hgt = size * 1.05
    segs = sorted([(a, b) for a, b in zip(pts, pts[1:])],
                  key=lambda s: -(abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1])))

    def free(r):
        if any(rects_overlap(r, b, 6) for b in boxes):
            return False
        if any(rects_overlap(r, t, 10) for t in taken):
            return False
        return not any(seg_rect(((l[0], l[1]), (l[2], l[3])), r, 4) for l in lines)

    for (a, b) in segs:
        L = abs(b[0] - a[0]) + abs(b[1] - a[1])
        if a[1] == b[1]:                     # horizontal
            if L < w + 24:
                continue
            x0, x1 = sorted((a[0], b[0]))
            for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.1, 0.9):
                cx = x0 + (x1 - x0) * t
                if cx - w / 2 < x0 + 10 or cx + w / 2 > x1 - 16:
                    continue
                for yb in (a[1] - 9, a[1] + size + 5):
                    r = (cx - w / 2, yb - size * 0.8, cx + w / 2, yb - size * 0.8 + hgt)
                    if free(r):
                        return cx, yb, 'middle', r
        else:                                # vertical
            if L < hgt + 18:
                continue
            y0, y1 = sorted((a[1], b[1]))
            for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.1, 0.9):
                yc = y0 + (y1 - y0) * t
                if yc - hgt / 2 < y0 + 4 or yc + hgt / 2 > y1 - 14:
                    continue
                yb = yc + size * 0.35
                for side in (1, -1):
                    if side == 1:
                        r = (a[0] + 8, yb - size * 0.8, a[0] + 8 + w, yb - size * 0.8 + hgt)
                        cand = (a[0] + 8, yb, 'start', r)
                    else:
                        r = (a[0] - 8 - w, yb - size * 0.8, a[0] - 8, yb - size * 0.8 + hgt)
                        cand = (a[0] - 8, yb, 'end', r)
                    if free(r):
                        return cand
    return None
