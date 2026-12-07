"""Left-to-right activity flows.

The main line runs left to right along one axis. A decision's `down` branch is the next
element to the right; `right` branches go below the decision and `left` branches above.
Loops and merges run in lanes under (right) or over (left) the row. Parallel lanes are
top-down only.
"""
from .blocks import block_layout, block_draw, tags_width, draw_tags, draw_tag_lines, DS
from .flow import FlowError, LS, PAD, _labels
from .svg import draw_paths
from .textfit import wrapw, text_width

GAPX = 56


def flow_lr(cv, x, y, w, el):
    th = cv.th
    elems = el['flow']
    _labels(elems, el.get('numbered'), [0])
    for e in elems:
        if e['k'] == 'parallel':
            raise FlowError(f'{e["path"]}: parallel lanes need a top-down flow')
    weights = [{'start': 0.35, 'end': 0.8, 'decision': 0.9}.get(e['k'], 1.0) for e in elems]
    avail = w - 2 * PAD - GAPX * (len(elems) - 1)
    unit = avail / sum(weights)
    if unit < 120:
        raise FlowError(f'{el["path"]}: {w:.0f} px is too narrow for {len(elems)} elements left to right; '
                        f'widen the column or use a top-down flow')
    widths = [wt * unit for wt in weights]
    xs = []
    xx = x + PAD
    for ew in widths:
        xs.append(xx)
        xx += ew + GAPX
    tags = el.get('tags') or {}
    subl = [ln for t in el.get('sub') or [] for ln in wrapw(t, w - 40, 16)]
    own = bool(tags) and text_width(el['title'], 21, bold=True) + tags_width(cv, tags) + 40 > w
    head = 46 + (20 * len(tags) if own else 0) + len(subl) * 21 + 20
    wrapped = []
    # ---- measure ----
    meas = []
    for i, e in enumerate(elems):
        ew = widths[i]
        m = dict(e=e, w=ew, x=xs[i])
        if e['k'] in ('action', 'control'):
            inner = ew - 24
            m['ll'] = wrapw(e['_label'], inner, LS, bold=True)
            et = e.get('tags') or {}
            m['town'] = bool(et)
            if e['k'] == 'action':
                m['lay'], dh, wr = block_layout(e['detail'], inner)
                wrapped.extend(wr)
            else:
                m['subw'] = wrapw(e['checks'], inner, DS) if e['checks'] else []
                m['al'] = wrapw(e['actions'], inner, DS)
                dh = 20 * (len(m['subw']) + len(m['al'])) + 2
            m['h'] = 12 + len(m['ll']) * 22 + 20 * len(et) + dh + 12
        elif e['k'] == 'decision':
            m['ql'] = wrapw(e['_label'], ew * 0.6, LS - 1)
            m['h'] = max(70, 34 + len(m['ql']) * 21)
        elif e['k'] == 'start':
            m['h'] = 20
        else:
            m['el'] = wrapw(e['_label'], ew, DS + 1)
            m['lay'], dh, wr = block_layout(e['detail'], ew)
            wrapped.extend(wr)
            m['h'] = 24 + len(m['el']) * 21 + dh
        meas.append(m)
    # branch items above (left) and below (right)
    zone = {'left': 0, 'right': 0}
    lanes = {'left': [], 'right': []}
    for i, m in enumerate(meas):
        e = m['e']
        if e['k'] != 'decision':
            continue
        m['items'] = {}
        for s in ('left', 'right'):
            its = []
            for b in e['branches']:
                if b['side'] != s:
                    continue
                if b['kind'] in ('loop', 'merge'):
                    lanes[s].append((i, b))
                    continue
                if b['kind'] == 'port':
                    if s == 'left':
                        raise FlowError(f'{b["path"]}: in a left-to-right flow a port leaves downwards; '
                                        f'put it on the right side')
                    its.append(dict(b=b, h=0))
                    continue
                iw = m['w'] + 40
                tw_ = iw - (30 if b['kind'] == 'end' else 20)
                sl = wrapw(b['title'], tw_, DS + 1, bold=b['kind'] == 'result')
                lay, dh, wr = block_layout(b['detail'], tw_)
                wrapped.extend(wr)
                its.append(dict(b=b, h=14 + len(sl) * 21 + dh + 10, sl=sl, lay=lay, tw=tw_, iw=iw))
            tot = sum((it['h'] or 10) + 36 for it in its)
            zone[s] = max(zone[s], tot)
            m['items'][s] = its
    lane_h = {s: (24 + 14 * len(lanes[s]) if lanes[s] else 0) for s in lanes}
    row_h = max(m['h'] for m in meas)
    top_row = y + head + zone['left'] + lane_h['left'] + 10
    axis = top_row + row_h / 2
    bottom = top_row + row_h + max(zone['right'], 0) + lane_h['right'] + 26
    if any(b['kind'] == 'port' for m in meas for its in (m.get('items') or {}).values() for b in
           [it['b'] for it in its]):
        bottom += 30
    # ---- draw ----
    cv.box(x, y, w, bottom - y, el['kind'], el['id'])
    cv.text(x + 16, y + 31, el['title'], th.k(el['kind'])['title_size'], True, th.text_color(el['kind']), late=True)
    if tags and own:
        draw_tag_lines(cv, x + 16, y + 31, tags)
    elif tags:
        draw_tags(cv, x + w - 14, y + 28, tags)
    yh = y + 31 + (20 * len(tags) if own else 0)
    for j, ln in enumerate(subl):
        cv.text(x + 16, yh + 25 + j * 21, ln, 16, color=th.color('muted'), late=True)
    paths, labels, ports, ids = [], [], {}, {}
    for i, m in enumerate(meas):
        e, ex, ew, h = m['e'], m['x'], m['w'], m['h']
        top = axis - h / 2
        m['top'] = top
        within = (ex, top, ex + ew, top + h)
        if e['k'] in ('action', 'control'):
            k = e['k']
            cv.box(ex, top, ew, h, k, e.get('id'))
            tx = ex + (12 if k == 'action' else 16)
            y2 = top + 6
            for line in m['ll']:
                y2 += 22
                cv.text(tx, y2, line, LS, True, within=within)
            if e.get('tags'):
                y2 = draw_tag_lines(cv, tx, y2, e['tags'])
            if k == 'action':
                block_draw(cv, tx, y2, ew - 24, m['lay'], within)
            else:
                for line in m['subw']:
                    y2 += 20
                    cv.text(tx, y2, line, DS, color=th.color('muted'), within=within)
                for line in m['al']:
                    y2 += 20
                    cv.text(tx, y2, line, DS, within=within)
            m['l'], m['r'] = ex, ex + ew
        elif e['k'] == 'start':
            cxs = ex + 10
            cv.dot(cxs, axis)
            if e['_label']:
                cv.text(ex, axis - 16, e['_label'], DS, color=th.color('muted'))
            m['l'], m['r'] = cxs - 9, cxs + 9
        elif e['k'] == 'end':
            cv.bullseye(ex + 11, axis)
            y2 = axis + 12
            for line in m['el']:
                y2 += 21
                cv.text(ex, y2, line, DS + 1)
            block_draw(cv, ex, y2, ew, m['lay'])
            m['l'], m['r'] = ex + 1, ex + 21
        else:
            st = th.k('decision')
            cxd = ex + ew / 2
            cv.path(f'M{ex:.1f},{axis:.1f} L{cxd:.1f},{top:.1f} L{ex+ew:.1f},{axis:.1f} L{cxd:.1f},{top+h:.1f} Z',
                    st['fill'], st['stroke'], st['width'], th.dash('decision'))
            cv.rec_box(ex, top, ew, h, 'decision', e.get('id'))
            y0 = axis - len(m['ql']) * 21 / 2 + 15
            for j, line in enumerate(m['ql']):
                cv.text(cxd, y0 + j * 21, line, LS - 1, anchor='middle', within=within)
            m['l'], m['r'] = ex, ex + ew
            for b in e['branches']:
                if b['side'] == 'down':
                    labels.append((ex + ew + 8, axis - 8, b['label'], 'start'))
            for s, its in m['items'].items():
                sg = 1 if s == 'right' else -1
                vy = top + h if s == 'right' else top
                yy = vy + 36 * sg
                for k, it in enumerate(its):
                    b = it['b']
                    if b['kind'] == 'port':
                        paths.append(dict(pts=[(cxd, vy), (cxd, bottom)]))
                        ports[b['title']] = ('bottom', cxd, bottom)
                        cv.text(cxd + 8, bottom - 10, b['title'], 16, color=th.color('muted'), late=True)
                        labels.append((cxd - 8, vy + 22, b['label'], 'end'))
                        continue
                    ih = it['h']
                    itop = yy if s == 'right' else yy - ih
                    ix = cxd + 16
                    stub = itop + min(ih / 2, 22)
                    paths.append(dict(pts=[(cxd, vy), (cxd, stub), (ix - 2, stub)]) if k == 0 else
                                 dict(pts=[(cxd, stub), (ix - 2, stub)]))
                    labels.append((cxd - 8, stub + 5, b['label'], 'end'))
                    if b['kind'] == 'end':
                        cv.bullseye(ix + 11, stub)
                        y2 = itop + 6
                        for line in it['sl']:
                            y2 += 21
                            cv.text(ix + 28, y2, line, DS + 1)
                        block_draw(cv, ix + 28, y2, it['tw'], it['lay'])
                    else:
                        cv.box(ix, itop, it['iw'], ih, 'result')
                        y2 = itop + 6
                        for line in it['sl']:
                            y2 += 21
                            cv.text(ix + 10, y2, line, DS + 1, True, within=(ix, itop, ix + it['iw'], itop + ih))
                        block_draw(cv, ix + 10, y2, it['iw'] - 20, it['lay'], (ix, itop, ix + it['iw'], itop + ih))
                        t = b.get('then_i')
                        if t is not None:
                            gx = meas[t]['x'] - GAPX / 2 if t <= i else meas[t]['x'] - GAPX / 2
                            ly = itop + ih + 12 if s == 'right' else itop - 12
                            edge = itop + ih if s == 'right' else itop
                            paths.append(dict(pts=[(ix + it['iw'] / 2, edge), (ix + it['iw'] / 2, ly), (gx, ly),
                                                   (gx, axis + (1 if s == 'right' else -1))]))
                    if k > 0:
                        pass
                    yy += (ih + 20) * sg
                if len(its) > 1:
                    paths.append(dict(pts=[(cxd, vy), (cxd, yy - 20 * sg)], head=False))
        if e.get('id'):
            ids[e['id']] = dict(top=top, h=h, xl=ex, xr=ex + ew, lr=True)
    # main line
    for i in range(1, len(meas)):
        p = meas[i - 1]
        pe = p['e']
        if pe['k'] == 'end' or (pe['k'] == 'decision' and not any(b['side'] == 'down' for b in pe['branches'])):
            continue
        paths.insert(0, dict(pts=[(p['r'], axis), (meas[i]['l'] - 1, axis)]))
    # lanes
    for s in ('left', 'right'):
        for k, (i, b) in enumerate(lanes[s]):
            m = meas[i]
            cxd = m['x'] + m['w'] / 2
            vy = m['top'] + m['h'] if s == 'right' else m['top']
            ly = (top_row + row_h + zone['right'] + 20 + 14 * k) if s == 'right' else \
                (top_row - 10 - 14 * k)
            t = b['then_i']
            gx = meas[t]['x'] - GAPX / 2 - (0 if b['kind'] == 'loop' else 6)
            paths.append(dict(pts=[(cxd, vy), (cxd, ly), (gx, ly), (gx, axis + (1 if s == 'right' else -1))]))
            labels.append((cxd + 8, vy + (20 if s == 'right' else -8), b['label'], 'start'))
    draw_paths(cv, paths)
    for lx_, ly_, t, anc in labels:
        cv.text(lx_, ly_, t, 16, color=th.color('muted'), anchor=anc, late=True)
    first, last = meas[0], meas[-1]
    le = last['e']
    has_exit = le['k'] in ('action', 'control', 'start') or (
        le['k'] == 'decision' and any(b['side'] == 'down' for b in le['branches']))
    return dict(paths=paths, h=bottom - y, bottom=bottom, ids=ids, ports=ports, wrapped=wrapped, lr=True,
                entry=(first['l'], axis), exit=(last['r'], axis) if has_exit else None, first=first['e']['k'],
                axis=axis)
