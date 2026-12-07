"""Lint a spec and its rendered geometry against the style guide (docs/style-guide.md)."""
import math
import re

from .legend import used_kinds
from .render import build, rect_hits_poly
from .route import rects_overlap, seg_rect
from .spec import iter_texts, _walk_flow
from .theme import (contrast, CRUD, BOX_KINDS, FLOW_KINDS, STORE_KINDS, BOUNDARY_KINDS, ARROW_KINDS)
from .node import natural_width as node_nat
from .store import natural_width as store_nat
from .svg import Canvas

RULES = {
    'AF01': ('error', 'overlap', 'boxes, frames and the legend do not overlap'),
    'AF02': ('error', 'text-overflow', 'text stays inside its box'),
    'AF03': ('error', 'dangling-arrow', 'no arrow ends on nothing, no port leads nowhere'),
    'AF04': ('error', 'line-through-box', 'lines do not cross boxes'),
    'AF05': ('error', 'semicolon', 'no ";" delimiters in text'),
    'AF06': ('error', 'value-in-decision', 'decisions name settings, not values'),
    'AF07': ('error', 'crud-word', 'every CRUD arrow carries its word'),
    'AF08': ('warning', 'unused-legend', 'every renamed kind, parameter, term and tag kind is used'),
    'AF09': ('warning', 'aspect', 'the layout is near square'),
    'AF10': ('warning', 'empty-area', 'boxes fill a fair share of the canvas'),
    'AF11': ('warning', 'legibility', 'fonts big enough, text contrast high enough'),
    'AF12': ('error', 'orphan-box', 'every box is linked to something'),
    'AF13': ('error', 'label-on-line', 'labels sit beside lines, never on them'),
    'AF14': ('warning', 'formula-wrapped', 'technical lines are not wrapped'),
    'AF15': ('error', 'colour-only', 'kinds differ by more than colour'),
    'AF16': ('warning', 'box-fit', 'boxes are sized to their content'),
    'AF17': ('warning', 'control-outcome', 'every outcome a control point lists has an exit or a note'),
}

ACTIONS_RE = re.compile(r'^\s*actions\s*:\s*', re.I)
WORD_RE = re.compile(r'[a-z0-9_]+')
NUM_RE = re.compile(r'(?<![A-Za-z_])\d+(?:[.,]\d+)?(?![A-Za-z_])')
SETTING_RE = re.compile(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b')


class Finding:
    def __init__(self, rule, where, msg):
        self.rule, self.where, self.msg = rule, where, msg
        self.level = RULES[rule][0]

    def __str__(self):
        return f'{self.level.upper()} {self.rule} {RULES[self.rule][1]} {self.where}: {self.msg}'

    def __repr__(self):
        return str(self)


def check(spec, diagram=None, theme=None):
    d = diagram or build(spec, theme)
    th = d.theme
    out = []

    def add(rule, where, msg):
        out.append(Finding(rule, where, msg))

    placed = d.lay['placed']
    E = spec['elements']
    # AF01 overlap
    ids = list(placed)
    for i, a in enumerate(ids):
        pa = placed[a]
        ra = (pa['x'], pa['y'], pa['x'] + pa['w'], pa['y'] + pa['h'])
        for b in ids[i + 1:]:
            pb = placed[b]
            rb = (pb['x'], pb['y'], pb['x'] + pb['w'], pb['y'] + pb['h'])
            if rects_overlap(ra, rb, -1):
                add('AF01', E[a]['path'], f'overlaps {b}')
        if d.legend:
            lr = (d.legend['x'], d.legend['y'], d.legend['x'] + d.legend['w'], d.legend['y'] + d.legend['h'])
            if rects_overlap(ra, lr):
                add('AF01', E[a]['path'], 'overlaps the legend')
    from .layout import members
    mem = members(spec)
    for bid, fr in d.lay['frames'].items():
        for a in ids:
            if a in mem[bid] or E[a]['kind'] == 'note':
                continue          # notes annotate, they may sit anywhere
            pa = placed[a]
            ra = (pa['x'] + 1, pa['y'] + 1, pa['x'] + pa['w'] - 1, pa['y'] + pa['h'] - 1)
            if rect_hits_poly(ra, fr['poly']):
                add('AF01', fr['b']['path'], f'frame "{fr["b"]["label"]}" overlaps {a}, which is not inside it')
    # AF02 text overflow
    for t in d.cv.texts:
        w = t['within']
        if not w:
            continue
        if t['x0'] < w[0] - 1 or t['x1'] > w[2] + 2 or t['y0'] < w[1] - 1 or t['y1'] > w[3] + 1:
            add('AF02', f'text "{t["text"][:40]}"', 'runs outside its box')
    # AF03 dangling
    for r in d.routes:
        if r['failed']:
            add('AF03', r['lk']['path'], 'no route found; the line was drawn straight and may end on nothing')
    used_ports = set()
    for c in spec['connectors']:
        used_ports.add(c['a'])
        used_ports.add(c['b'])
    for eid, el in E.items():
        for pname in sorted(el.get('ports') or []):
            if f'{eid}.{pname}' not in used_ports:
                add('AF03', el['path'], f'port "{pname}" leads nowhere: add a connector from {eid}.{pname}')
        flow = el.get('flow') or []
        reached = set()
        for i, e in enumerate(flow):
            for b in e.get('branches') or []:
                if b.get('then_i') is not None:
                    reached.add(b['then_i'])
        for i, e in enumerate(flow[:-1]):
            stops = e['k'] == 'end' or (e['k'] == 'decision' and not any(b['side'] == 'down' for b in e['branches']))
            if stops and i + 1 not in reached:
                add('AF03', flow[i + 1]['path'], 'nothing leads to this element (the one before it does not go down)')
    # AF04 lines through boxes
    rects = {eid: (p['x'], p['y'], p['x'] + p['w'], p['y'] + p['h']) for eid, p in placed.items()}
    for r in d.routes:
        own = {r['lk']['a'].split('.')[0], r['lk']['b'].split('.')[0]}
        pts = r['pts']
        for eid, rc in rects.items():
            inner = (rc[0] + 2, rc[1] + 2, rc[2] - 2, rc[3] - 2)
            segs = list(zip(pts, pts[1:]))
            if eid in own:
                continue
            if any(seg_rect(s, inner, 0) for s in segs):
                add('AF04', r['lk']['path'], f'crosses {eid}')
        if d.legend:
            lr = (d.legend['x'], d.legend['y'], d.legend['x'] + d.legend['w'], d.legend['y'] + d.legend['h'])
            if any(seg_rect(s, lr, 0) for s in zip(pts, pts[1:])):
                add('AF04', r['lk']['path'], 'crosses the legend')
    # AF05, AF06 text rules
    texts = list(iter_texts(spec))
    for path, eid, t in texts:
        if ';' in t:
            add('AF05', path, f'";" in "{t[:50]}": split it into separate lines or items')
    params = {n for g in spec['parameters'] for n in g['names']}
    for eid, el in E.items():
        for e in _walk_flow(el.get('flow') or []):
            if e['k'] != 'decision':
                continue
            m = NUM_RE.search(e['label'])
            if m:
                add('AF06', e['path'], f'"{m.group(0)}" in a decision: name the setting that holds it '
                                       f'(such as max_items) and list it under parameters')
            if params:
                for s in SETTING_RE.findall(e['label']):
                    if s not in params:
                        add('AF06', e['path'], f'setting "{s}" is not listed under parameters')
    # AF07 CRUD words
    for lab in d.labels:
        if lab['kind'] in CRUD:
            word = th.k(lab['kind']).get('word') or lab['kind'].title()
            if not lab['text'].startswith(word):
                add('AF07', lab['path'], f'a {lab["kind"]} arrow must carry the word "{word}"')
    for r in d.routes:
        k = r['lk']['kind']
        if k in CRUD and not any(lab['path'] == r['lk']['path'] for lab in d.labels):
            add('AF07', r['lk']['path'], f'a {k} arrow has no label with its word')
    # AF08 unused legend entries
    u = used_kinds(spec, ['crossing'] if d.crossings else [])
    all_used = {k for v in u.values() for k in v}
    for k in spec['labels']:
        if k not in all_used:
            add('AF08', f'labels.{k}', f'"{k}" is renamed but not used in this diagram')
    alltext = ' '.join(t for p, _, t in texts if not p.startswith('terms'))
    for g in spec['parameters']:
        for n in g['names']:
            if not re.search(r'\b' + re.escape(n) + r'\b', alltext):
                add('AF08', 'parameters', f'"{n}" is listed but named nowhere in the diagram')
    for t in spec['terms']:
        if t['term'].lower() not in alltext.lower():
            add('AF08', 'terms', f'term "{t["term"]}" is defined but used nowhere')
    for k in spec['tags']:
        if k not in u['tags']:
            add('AF08', f'tags.{k}', 'tag kind declared but used nowhere')
    # AF09 aspect, AF10 empty area
    asp = d.W / d.H
    tgt, tol = th.g['aspect'], th.g['aspect_tolerance']
    if asp > tgt * (1 + tol) or asp < tgt / (1 + tol):
        add('AF09', 'columns', f'canvas is {d.W:.0f} x {d.H:.0f} (ratio {asp:.2f}); aim for {tgt:.2f}: '
                               f'move items between columns or split a tall column')
    area = sum(p['w'] * p['h'] for p in placed.values())
    if d.legend:
        area += d.legend['w'] * d.legend['h']
    fill = area / (d.W * d.H)
    if fill < th.g['min_fill']:
        add('AF10', 'columns', f'boxes cover {fill:.0%} of the canvas (at least {th.g["min_fill"]:.0%} wanted): '
                               f'close up gaps or use beside: to fill empty space')
    # AF11 legibility
    small = sorted({t['size'] for t in d.cv.texts if t['size'] < th.g['min_font']})
    if small:
        add('AF11', 'theme', f'text sizes {small} are below min_font {th.g["min_font"]}')
    out += legibility(th, all_used)
    # AF12 orphans
    linked = set()
    for c in spec['connectors'] + spec['references']:
        linked.add(c['a'].split('.')[0])
        linked.add(c['b'].split('.')[0])
    for el in E.values():
        if el.get('about'):
            linked.add(el['id'])
            linked.add(el['about'].split('.')[0])
    for eid, el in E.items():
        if eid not in linked:
            add('AF12', el['path'], 'no arrow, reference or note links this box' +
                (' (give the note an about:)' if el['kind'] == 'note' else ''))
    # AF13 labels
    lines = [(l[0], l[1], l[2], l[3]) for l in d.cv.lines] + d.frame_lines
    for lab in d.labels:
        if not lab['placed']:
            add('AF13', lab['path'], f'no free spot beside the line for "{lab["text"]}": widen a gutter or '
                                     f'shorten the label')
        elif any(seg_rect(((a, b), (c, e)), lab['rect'], 0) for a, b, c, e in lines):
            add('AF13', lab['path'], f'label "{lab["text"]}" sits on a line')
    # AF14 wrapped formulas
    for t in d.wrapped:
        add('AF14', f'tech "{t[:40]}"', 'this technical line is wrapped: widen the column, shorten the line or '
                                        'split it where a reader would')
    # AF15 colour only
    for g in (BOX_KINDS + FLOW_KINDS + BOUNDARY_KINDS, STORE_KINDS, ARROW_KINDS):
        ks = [k for k in g if k in all_used or (k == 'data' and 'data' in all_used)]
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                if a in CRUD or b in CRUD:
                    continue          # each carries its word
                if th.signature(a) == th.signature(b):
                    add('AF15', 'theme', f'"{a}" and "{b}" differ only by colour: give one another shape, '
                                         f'line style or width')
    # AF16 box fit
    cv = Canvas(th)
    cv.tagdefs = th._tagdefs
    for eid, p in placed.items():
        el = E[eid]
        if el.get('flow') is not None:
            continue
        nat = store_nat(cv, el, 5000) if el['kind'] == 'store' else node_nat(cv, el, 5000)
        if p['w'] > nat * 1.5 and p['w'] - nat > 120:
            add('AF16', el['path'], f'box is {p["w"]:.0f} px wide for content about {nat:.0f} px wide')
    # AF17 control point outcomes
    for where, ref, outcomes, cands in control_exits(spec):
        words = set(WORD_RE.findall(' '.join(cands).lower()))
        for o in outcomes:
            first = (WORD_RE.findall(o.lower()) or [''])[0]
            if first and not any(w.startswith(first) for w in words):
                add('AF17', where, f'outcome "{o}" has no exit: label a line from {ref} or a branch of the '
                                   f'decision after it with "{first}...", or add a note about {ref} that says '
                                   f'where it goes')
    return out


def outcomes_of(actions):
    """The outcomes a control point lists: its actions text without an "Actions:" lead,
    split at commas."""
    text = ', '.join(actions if isinstance(actions, list) else [actions or ''])
    return [o.strip() for o in ACTIONS_RE.sub('', text).split(',') if o.strip()]


def control_exits(spec):
    """Yield (YAML path, reference, outcomes, exit texts) for every control point: box or inline.
    Exit texts are the labels of connectors leaving it, the branch labels and titles of a decision
    right after an inline one, and the text of notes about it."""
    E = spec['elements']
    notes = {}
    for el in E.values():
        if el['kind'] == 'note' and el.get('about'):
            notes.setdefault(el['about'], []).extend(el['sub'])
    labels = {}
    for c in spec['connectors']:
        labels.setdefault(c['a'], []).append(c['label'])
    for eid, el in E.items():
        if el['kind'] == 'control':
            yield el['path'], eid, outcomes_of(el.get('actions') or []), labels.get(eid, []) + notes.get(eid, [])
        flows = [el.get('flow') or []]
        flows += [lane for e in el.get('flow') or [] if e['k'] == 'parallel' for lane in e['lanes']]
        for flow in flows:
            for i, e in enumerate(flow):
                if e['k'] != 'control':
                    continue
                ref = f'{eid}.{e["id"]}' if e.get('id') else eid
                cands = list(notes.get(ref, [])) + (labels.get(ref, []) if e.get('id') else [])
                nxt = flow[i + 1] if i + 1 < len(flow) else None
                if nxt is not None and nxt['k'] == 'decision':
                    for b in nxt['branches']:
                        cands += [b['label'], b.get('title') or '']
                yield e['path'], ref, outcomes_of(e['actions']), cands


def legibility(th, used):
    out = []
    mc = th.g['min_contrast']
    white = th.color('background')
    for k in sorted(used):
        if k not in th.data['kinds']:
            continue
        st = th.k(k)
        fill = st.get('fill', white)
        if fill in ('none', None) or not str(fill).startswith('#'):
            continue
        if st.get('shape') in ('dot', 'bullseye', 'bar', 'arrow'):
            continue
        for name in ('dark', 'muted'):
            c = contrast(th.color(name), fill)
            if c < mc:
                out.append(Finding('AF11', f'theme.kinds.{k}', f'{name} text on fill {fill}: contrast {c:.1f} '
                                                              f'(at least {mc} wanted)'))
    for k in CRUD:
        if k in used:
            c = contrast(th.k(k)['stroke'], white)
            if c < mc:
                out.append(Finding('AF11', f'theme.kinds.{k}', f'"{th.k(k).get("word")}" label colour: contrast '
                                                              f'{c:.1f} (at least {mc} wanted)'))
    for k, colr in (th.data.get('tags') or {}).items():
        c = contrast(colr, white)
        if c < mc:
            out.append(Finding('AF11', f'theme.tags.{k}', f'tag colour contrast {c:.1f} (at least {mc} wanted)'))
    return out


def summary(findings):
    e = sum(1 for x in findings if x.level == 'error')
    w = sum(1 for x in findings if x.level == 'warning')
    return f'{e} error(s), {w} warning(s)'
