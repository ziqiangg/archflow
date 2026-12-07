"""Activity flows inside a component box.

Elements: start, action, inline control point, decision (2 to N branches), end, and
parallel lanes between fork and join bars. A decision branch goes down to the next
element, or to the left or right side, where it ends in a result box, an end, a port
out of the box, a loop back to an earlier element or a merge down to a later one.
Result boxes go on to `then`: themselves, an earlier element or a later one. Two or
more results on one side that go on to the same later element share a result bus.
Actions widen into the side area when no line runs beside them.
"""
from .blocks import (block_layout, block_draw, tags_width, draw_tags, draw_tag_lines, DS)
from .svg import draw_paths
from .textfit import wrapw, text_width

LS = 18          # action label size
GAPF = 44        # gap between flow elements
PAD = 16         # inner padding of the component box
TRUNK = 14       # from the side area's inner edge to the branch trunk


class FlowError(ValueError):
    pass


def _labels(elems, numbered, counter):
    for e in elems:
        if e['k'] in ('action', 'control'):
            counter[0] += 1
            e['_label'] = f'{counter[0]}. {e["label"]}' if numbered else e['label']
        elif e['k'] == 'parallel':
            for lane in e['lanes']:
                _labels(lane, numbered, counter)
        else:
            e['_label'] = e.get('label') or ''


def _side_items_width(e_list, side):
    best = 0
    for e in e_list:
        if e['k'] != 'decision':
            continue
        for b in e['branches']:
            if b['side'] == side and b['kind'] in ('result', 'end'):
                w = text_width(b['title'], DS + 1, bold=b['kind'] == 'result') + (36 if b['kind'] == 'end' else 26)
                for d in b['detail']:
                    if d[0] == 'text':
                        w = max(w, min(text_width(d[1], DS) + 30, 320))
                    elif d[0] == 'tech':
                        w = max(w, max(text_width(t, 15, mono=True) for t in d[1] or ['']) + 44)
                best = max(best, w)
    return best


def flow(cv, x, y, w, el):
    """Draw a component box with its flow at (x, y), width w. Returns geometry."""
    direction = el.get('direction') or cv.th.g.get('direction', 'top-down')
    if direction == 'left-to-right':
        from .flow_lr import flow_lr
        return flow_lr(cv, x, y, w, el)
    th = cv.th
    elems = el['flow']
    _labels(elems, el.get('numbered'), [0])
    kind = el['kind']
    sides = ('left', 'right')
    # ---- what each side holds ----
    nl = {s: 0 for s in sides}
    lab_l = {s: 0 for s in sides}
    lab_i = {s: 0 for s in sides}
    items = {s: False for s in sides}
    ports_only = {s: True for s in sides}
    port_lab = {s: 0 for s in sides}
    for e in elems:
        if e['k'] != 'decision':
            continue
        for b in e['branches']:
            s = b['side']
            if s == 'down':
                continue
            lw = text_width(b['label'], 16)
            if b['kind'] in ('loop', 'merge'):
                nl[s] += 1
                lab_l[s] = max(lab_l[s], lw)
            else:
                items[s] = True
                lab_i[s] = max(lab_i[s], lw)
                if b['kind'] != 'port':
                    ports_only[s] = False
                else:
                    port_lab[s] = max(port_lab[s], text_width(b['title'], 16))
    # buses: two or more results on one side going on to the same later element
    groups = {}
    for i, e in enumerate(elems):
        if e['k'] == 'decision':
            for b in e['branches']:
                if b['kind'] == 'result' and b.get('then_i') is not None and b['then_i'] > i:
                    groups.setdefault((b['side'], b['then_i']), []).append((i, b))
    buses = {k: v for k, v in groups.items() if len(v) >= 2}
    nbus = {s: len([k for k in buses if k[0] == s]) for s in sides}
    lz = {s: (lab_l[s] + 24 if nl[s] else 0) for s in sides}
    gp = {s: (max(50, lab_i[s] + TRUNK + 22) if items[s] else 0) for s in sides}
    for s in sides:
        if items[s] and ports_only[s]:
            gp[s] = max(gp[s], port_lab[s] + 40)
    sw = {}
    for s in sides:
        if items[s] and not ports_only[s]:
            given = (el.get('side_width') or {}).get(s)
            sw[s] = given or int(min(max(_side_items_width(elems, s), 150), 0.36 * w))
        else:
            sw[s] = 0
    bm = {s: (14 * nbus[s] + 10 if nbus[s] else 0) for s in sides}
    used = sum(lz[s] + gp[s] + sw[s] + bm[s] for s in sides)
    LW = w - 2 * PAD - used
    if LW < 180:
        raise FlowError(f'{el["path"]}: the box is {w:.0f} px wide, too narrow for its flow and side '
                        f'branches (main column {LW:.0f} px); widen its column or set a smaller side_width')
    lx = x + PAD + bm['left'] + sw['left'] + gp['left'] + lz['left']
    rx = lx + LW
    cx = lx + LW / 2
    sx = {'right': rx + lz['right'] + gp['right'], 'left': lx - lz['left'] - gp['left'] - sw['left']}
    trunk = {'right': rx + lz['right'] + TRUNK, 'left': lx - lz['left'] - TRUNK}
    lane_x = {'right': rx + lab_l['right'] + 18, 'left': lx - lab_l['left'] - 18}
    limit = {'right': rx + lz['right'] + gp['right'] + sw['right'], 'left': lx - lz['left'] - gp['left'] - sw['left']}
    # ---- rows blocked from widening, per side ----
    blocked = {s: set() for s in sides}
    for i, e in enumerate(elems):
        if e['k'] != 'decision':
            continue
        for b in e['branches']:
            s, t = b['side'], b.get('then_i')
            if s == 'down' or t is None:
                continue
            if b['kind'] == 'loop' or (b['kind'] == 'result' and t <= i):
                blocked[s] |= set(range(t, i))
            elif b['kind'] == 'merge' or b['kind'] == 'result':
                blocked[s] |= set(range(i + 1, t))
    for (s, t), members in buses.items():
        blocked[s] |= set(range(min(i for i, _ in members), t + 1))
    # ---- header ----
    title = el['title']
    tags = el.get('tags') or {}
    subl = [ln for t in el.get('sub') or [] for ln in wrapw(t, w - 40, 16)]
    own = bool(tags) and text_width(title, 21, bold=True) + tags_width(cv, tags) + 40 > w
    top0 = y + 46 + (20 * len(tags) if own else 0) + len(subl) * 21 + 34
    yy = top0
    ops, pos, paths = [], [], []
    side_floor = {s: 0 for s in sides}
    wrapped = []

    def ext(i, e):
        if e['k'] in ('decision', 'end', 'start'):
            return lx, rx
        xl = limit['left'] if (sw['left'] and i not in blocked['left']) else lx
        xr = limit['right'] if (sw['right'] and i not in blocked['right']) else rx
        return xl, xr

    def box_el(e, top, xl, we):
        """Layout an action or inline control point; returns (h, draw)."""
        inner = we - 24
        ll = wrapw(e['_label'], inner, LS, bold=True)
        etags = e.get('tags') or {}
        town = bool(etags) and (e['k'] == 'control' or
                                text_width(ll[-1], LS, bold=True) + tags_width(cv, etags) + 24 > inner)
        if e['k'] == 'action':
            lay, dh, wr = block_layout(e['detail'], inner)
            wrapped.extend(wr)
            h = 12 + len(ll) * 22 + (20 * len(etags) if town else 0) + dh + 12
        else:
            subw = wrapw(e['checks'], inner, DS) if e['checks'] else []
            al = wrapw(e['actions'], inner, DS)
            h = 12 + len(ll) * 22 + (20 * len(etags) if town else 0) + len(subw) * 20 + len(al) * 20 + 14

        def draw(e=e, top=top, h=h, ll=ll, xl=xl, we=we):
            within = (xl, top, xl + we, top + h)
            k = 'action' if e['k'] == 'action' else 'control'
            cv.box(xl, top, we, h, k, e.get('id'))
            tx = xl + (12 if k == 'action' else 16)
            y2 = top + 6
            for line in ll:
                y2 += 22
                cv.text(tx, y2, line, LS, True, within=within)
            if etags and town:
                y2 = draw_tag_lines(cv, tx, y2, etags)
            elif etags:
                draw_tags(cv, xl + we - 10, top + 27, etags)
            if k == 'action':
                block_draw(cv, tx, y2, we - 24, lay, within)
            else:
                for line in subw:
                    y2 += 20
                    cv.text(tx, y2, line, DS, color=th.color('muted'), within=within)
                for line in al:
                    y2 += 20
                    cv.text(tx, y2, line, DS, within=within)
        return h, draw

    for i, e in enumerate(elems):
        xl, xr = ext(i, e)
        we = xr - xl
        geo = dict(xl=xl, xr=xr)
        if e['k'] in ('action', 'control'):
            h, draw = box_el(e, yy, xl, we)
            ops.append(draw)
        elif e['k'] == 'start':
            h = 22

            def draw(e=e, top=yy):
                cv.dot(cx, top + 10)
                if e['_label']:
                    cv.text(cx + 18, top + 16, e['_label'], DS, color=th.color('muted'))
            ops.append(draw)
        elif e['k'] == 'end':
            lw_ = rx - cx - 30
            el_ = wrapw(e['_label'], lw_, DS + 1)
            lay, dh, wr = block_layout(e['detail'], lw_)
            wrapped.extend(wr)
            h = max(24, 6 + len(el_) * 21 + dh + 4)

            def draw(e=e, top=yy, el_=el_, lay=lay, lw_=lw_):
                cv.bullseye(cx, top + 12)
                y2 = top + 1
                for line in el_:
                    y2 += 21
                    cv.text(cx + 20, y2, line, DS + 1)
                block_draw(cv, cx + 20, y2, lw_, lay)
            ops.append(draw)
        elif e['k'] == 'parallel':
            n = len(e['lanes'])
            lw_ = (we - 20 * (n - 1)) / n
            centres = [xl + k * (lw_ + 20) + lw_ / 2 for k in range(n)]
            fy = yy + 3
            lane_top = yy + 40
            lane_geo = []
            bottom = lane_top
            for k, lane in enumerate(e['lanes']):
                ly = lane_top
                lg = []
                for s_ in lane:
                    lxk = xl + k * (lw_ + 20)
                    hh, draw = box_el(s_, ly, lxk, lw_)
                    ops.append(draw)
                    lg.append((ly, hh, s_, lxk))
                    ly += hh + GAPF
                lane_geo.append(lg)
                bottom = max(bottom, ly - GAPF)
            jy = bottom + 24
            h = jy + 3 - yy
            for k, lg in enumerate(lane_geo):
                c = centres[k]
                paths.append(dict(pts=[(c, fy + 3), (c, lg[0][0] - 1)]))
                for (t1, h1, _, _), (t2, _, _, _) in zip(lg, lg[1:]):
                    paths.append(dict(pts=[(c, t1 + h1), (c, t2 - 1)]))
                last = lg[-1]
                paths.append(dict(pts=[(c, last[0] + last[1]), (c, jy - 3)]))
                for (t1, h1, s_, lxk) in lg:
                    if s_.get('id'):
                        geo.setdefault('lanes', {})[s_['id']] = (t1, h1, lxk, lxk + lw_, k)
            b1, b2 = max(xl, centres[0] - 40), min(xr, centres[-1] + 40)

            def draw(e=e, fy=fy, jy=jy, b1=b1, b2=b2, centres=centres):
                cv.bar(b1, b2, fy)
                cv.bar(b1, b2, jy)
                for k, lab in enumerate(e.get('labels') or []):
                    cv.text(centres[k] + 8, fy + 24, lab, 16, color=th.color('muted'), late=True)
            ops.append(draw)
            geo['join'] = jy
        else:   # decision
            ql = wrapw(e['_label'], LW * 0.5, LS - 1)
            h = max(66, 34 + len(ql) * 21)
            mid = yy + h / 2
            sgeo = {}
            shift = 0
            for s in sides:
                its = [b for b in e['branches'] if b['side'] == s and b['kind'] in ('result', 'end', 'port')]
                lst = []
                for b in its:
                    if b['kind'] == 'port':
                        lst.append(dict(b=b, h=0, sl=[], lay=[]))
                        continue
                    tw_ = sw[s] - (30 if b['kind'] == 'end' else 20)
                    sl = wrapw(b['title'], tw_, DS + 1, bold=b['kind'] == 'result')
                    lay, dh, wr = block_layout(b['detail'], tw_)
                    wrapped.extend(wr)
                    lst.append(dict(b=b, h=14 + len(sl) * 21 + dh + 10, sl=sl, lay=lay, tw=tw_))
                if lst:
                    first = lst[0]
                    st = max(mid - min(first['h'] / 2, 30), side_floor[s]) if first['h'] else max(mid, side_floor[s])
                    want = (mid - 14) if first['h'] else mid
                    shift = max(shift, st - want)
                sgeo[s] = lst
            yy += shift
            mid += shift
            for s in sides:
                lst = sgeo[s]
                cur = None
                for k, it in enumerate(lst):
                    if k == 0:
                        top_ = (max(mid - min(it['h'] / 2, 30), side_floor[s])) if it['h'] else mid
                        stub = mid
                    else:
                        top_ = cur + 14
                        stub = top_ + (min(it['h'] / 2, 22) if it['h'] else 10)
                    it['top'], it['stub'] = top_, stub
                    cur = top_ + (it['h'] if it['h'] else 20)
                if lst:
                    side_floor[s] = cur + 16
            geo['side'] = sgeo
            geo['mid'] = mid

            # a line that rejoins just below this decision from the left would run into the down
            # branch's label, so that label moves to the right of the main line
            left_in = any(b['side'] == 'left' and b.get('then_i') == i + 1 and b['kind'] in ('merge', 'result')
                          for b in e['branches'])

            def draw(e=e, top=yy, h=h, ql=ql, mid=mid, left_in=left_in):
                st_ = th.k('decision')
                cv.path(f'M{lx:.1f},{mid:.1f} L{cx:.1f},{top:.1f} L{rx:.1f},{mid:.1f} L{cx:.1f},{top+h:.1f} Z',
                        st_['fill'], st_['stroke'], st_['width'], th.dash('decision'))
                cv.rec_box(lx, top, LW, h, 'decision', e.get('id'))
                y0 = mid - (len(ql) * 21) / 2 + 15
                for j, line in enumerate(ql):
                    cv.text(cx, y0 + j * 21, line, LS - 1, anchor='middle', within=(lx, top, rx, top + h))
                for b in e['branches']:
                    if b['side'] == 'down':
                        cv.text(cx + 8 if left_in else cx - 8, top + h + 20, b['label'], 16,
                                color=th.color('muted'), anchor='start' if left_in else 'end', late=True)
            ops.append(draw)
        geo.update(top=yy, h=h, e=e, i=i)
        pos.append(geo)
        bottoms = [yy + h]
        for s, lst in (geo.get('side') or {}).items():
            for it in lst:
                bottoms.append(it['top'] + (it['h'] or 20))
        yy = max(bottoms) + GAPF
    bottom = yy - GAPF + 26
    # ---- container ----
    cv.box(x, y, w, bottom - y, kind, el['id'])
    tcol = th.text_color(kind)
    cv.text(x + 16, y + 31, title, th.k(kind)['title_size'], True, tcol, late=True)
    if tags and own:
        draw_tag_lines(cv, x + 16, y + 31, tags)
    elif tags:
        draw_tags(cv, x + w - 14, y + 28, tags)
    yh = y + 31 + (20 * len(tags) if own else 0)
    for j, ln in enumerate(subl):
        cv.text(x + 16, yh + 25 + j * 21, ln, 16, color=th.color('muted'), late=True)

    def gy(k):
        return pos[k]['top'] - GAPF / 2

    def bot(g):
        return g['join'] + 3 if 'join' in g else g['top'] + g['h']

    # ---- main line ----
    for i in range(1, len(pos)):
        p = pos[i - 1]
        pe = p['e']
        if pe['k'] == 'end':
            continue
        if pe['k'] == 'decision' and not any(b['side'] == 'down' for b in pe['branches']):
            continue
        paths.insert(0, dict(pts=[(cx, bot(p)), (cx, pos[i]['top'] - 1)]))
    for op in ops:
        op()
    # ---- branches ----
    ports = {}
    labels = []
    for i, g in enumerate(pos):
        e = g['e']
        if e['k'] != 'decision':
            continue
        mid = g['mid']
        for s in sides:
            sg = 1 if s == 'right' else -1
            vx = rx if s == 'right' else lx
            lane_b = [b for b in e['branches'] if b['side'] == s and b['kind'] in ('loop', 'merge')]
            for b in lane_b:
                X = lane_x[s]
                t = b['then_i']
                yt = gy(t)
                paths.append(dict(pts=[(vx, mid), (X, mid), (X, yt), (cx + sg, yt)]))
                labels.append((vx + 6 * sg, mid - 8, b['label'], 'start' if s == 'right' else 'end'))
            lst = g['side'].get(s) or []
            for k, it in enumerate(lst):
                b = it['b']
                stub = it['stub']
                lab_x = trunk[s] + 6 * sg
                labels.append((lab_x, stub - 8, b['label'], 'start' if s == 'right' else 'end'))
                start = [(vx, mid)] if k == 0 else [(vx, mid), (trunk[s], mid), (trunk[s], stub)]
                if k > 0:
                    start = [(trunk[s], stub)]
                if b['kind'] == 'port':
                    edge = x + w if s == 'right' else x
                    paths.append(dict(pts=start + [(edge, stub)], kind='data'))
                    ports[b['title']] = (s, edge, stub)
                    cv.text(edge - 10 * sg, stub + 21, b['title'], 16, color=th.color('muted'),
                            anchor='end' if s == 'right' else 'start', late=True)
                    continue
                bx = sx[s]
                near = bx - 2 if s == 'right' else bx + sw[s] + 2
                paths.append(dict(pts=start + [(near, stub)]))
                top_ = it['top']
                if b['kind'] == 'end':
                    ex = bx + 11 if s == 'right' else bx + sw[s] - 11
                    cv.bullseye(ex, stub)
                    tx = bx + 28 if s == 'right' else bx
                    y2 = top_ + 6
                    for line in it['sl']:
                        y2 += 21
                        cv.text(tx, y2, line, DS + 1)
                    block_draw(cv, tx, y2, it['tw'], it['lay'])
                else:
                    cv.box(bx, top_, sw[s], it['h'], 'result')
                    within = (bx, top_, bx + sw[s], top_ + it['h'])
                    y2 = top_ + 6
                    for line in it['sl']:
                        y2 += 21
                        cv.text(bx + 10, y2, line, DS + 1, True, within=within)
                    block_draw(cv, bx + 10, y2, sw[s] - 20, it['lay'], within)
            if len(lst) > 1:
                paths.append(dict(pts=[(vx, mid), (trunk[s], mid), (trunk[s], lst[-1]['stub'])], head=False))
        # result `then` lines
        for s in sides:
            sg = 1 if s == 'right' else -1
            lst = [it for it in (g['side'].get(s) or []) if it['b']['kind'] == 'result']
            backs = [it for it in lst if it['b'].get('then_i') is not None]
            for j, it in enumerate(backs):
                b = it['b']
                t = b['then_i']
                if (s, t) in buses and t > i:
                    continue
                bxc = sx[s] + sw[s] * (j + 1) / (len(backs) + 1)
                if t <= i:
                    paths.append(dict(pts=[(bxc, it['top']), (bxc, gy(t)), (cx + sg, gy(t))]))
                else:
                    paths.append(dict(pts=[(bxc, it['top'] + it['h']), (bxc, gy(t)), (cx + sg, gy(t))]))
    busy = {}
    for k_, ((s, t), members) in enumerate(sorted(buses.items(), key=lambda kv: (kv[0][0], kv[0][1]))):
        sg = 1 if s == 'right' else -1
        k = [kk for kk in sorted(buses) if kk[0] == s].index((s, t))
        xb = (sx[s] + sw[s] + 12 + 14 * k) if s == 'right' else (sx[s] - 12 - 14 * k)
        tg = pos[t]
        tmid = tg['top'] + min(tg['h'] / 2, 30)
        tedge = tg['xr'] + 1 if s == 'right' else tg['xl'] - 1
        ys = []
        for i, b in members:
            it = next(it for it in pos[i]['side'][s] if it['b'] is b)
            by = it['top'] + it['h'] / 2
            ys.append(by)
            edge = sx[s] + sw[s] if s == 'right' else sx[s]
            paths.append(dict(pts=[(edge, by), (xb, by)], head=False))
        paths.append(dict(pts=[(xb, min(ys)), (xb, tmid), (tedge, tmid)]))
        busy.setdefault(t, []).append((s, tmid))
    draw_paths(cv, paths)
    for lx_, ly_, t, anc in labels:
        cv.text(lx_, ly_, t, 16, color=th.color('muted'), anchor=anc, late=True)
    # ---- anchors for connectors ----
    ids = {}
    for g in pos:
        e = g['e']
        if e.get('id'):
            ids[e['id']] = dict(top=g['top'], h=g['h'], xl=g['xl'], xr=g['xr'], busy=busy.get(g['i'], []))
        nl_ = len(g['e'].get('lanes') or [])
        for lid, (t1, h1, a, b, k) in (g.get('lanes') or {}).items():
            sides_ = tuple(([] if k else ['left']) + (['right'] if k == nl_ - 1 else [])) or ('left', 'right')
            ids[lid] = dict(top=t1, h=h1, xl=a, xr=b, sides=sides_)
    last = pos[-1]
    le = last['e']
    has_exit = le['k'] in ('action', 'control', 'parallel', 'start') or (
        le['k'] == 'decision' and any(b['side'] == 'down' for b in le['branches']))
    return dict(paths=paths, h=bottom - y, bottom=bottom, cx=cx, lx=lx, LW=LW, top0=top0, ids=ids, ports=ports,
                entry=(cx, top0), exit=(cx, bot(last)) if has_exit else None, wrapped=wrapped,
                first=pos[0]['e']['k'], first_box=(pos[0]['xl'], pos[0]['xr'], pos[0]['top']),
                head_w=max([text_width(title, th.k(kind)['title_size'], bold=True)] +
                           [text_width(ln, 16) for ln in subl]) + 16)
