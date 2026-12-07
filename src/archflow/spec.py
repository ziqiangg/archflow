"""Load and validate a diagram spec. Every error names its YAML path."""
import os
import re

import yaml

from .theme import STORE_KINDS, BOUNDARY_KINDS

NODE_KINDS = ['input', 'component', 'control', 'output', 'external', 'panel', 'note', 'ref']
ELEMENT_KINDS = NODE_KINDS + ['store']
CONNECTOR_KINDS = {'data': 'data', 'control': 'control_flow', 'create': 'create', 'read': 'read',
                   'update': 'update', 'delete': 'delete'}
CARD_ENDS = ['1', '0..1', 'n', '1..n', '0..n']
SIDES = ['down', 'left', 'right']
ID_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_-]*$')


class SpecError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__('\n'.join(errors))


class _V:
    """Collects errors while normalising."""

    def __init__(self):
        self.errors = []

    def err(self, path, msg):
        self.errors.append(f'{path}: {msg}')

    def mapping(self, v, path, allowed=None, required=()):
        if not isinstance(v, dict):
            self.err(path, f'expected a mapping, got {type(v).__name__}')
            return {}
        if allowed is not None:
            for k in v:
                if k not in allowed:
                    self.err(f'{path}.{k}', f'unknown key (allowed: {", ".join(allowed)})')
        for k in required:
            if k not in v:
                self.err(path, f'missing required key "{k}"')
        return v

    def text(self, v, path, required=False):
        if v is None:
            if required:
                self.err(path, 'missing text')
            return ''
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return str(v)
        if not isinstance(v, str):
            self.err(path, f'expected text, got {type(v).__name__}')
            return ''
        return v

    def lines(self, v, path):
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        if not isinstance(v, list):
            self.err(path, 'expected text or a list of text')
            return []
        return [self.text(x, f'{path}[{i}]') for i, x in enumerate(v)]

    def tags(self, v, path, tag_kinds):
        if v is None:
            return {}
        v = self.mapping(v, path)
        out = {}
        for k, t in v.items():
            if tag_kinds is not None and k not in tag_kinds:
                self.err(f'{path}.{k}', f'unknown tag kind (declare it under tags:; known: '
                                        f'{", ".join(tag_kinds) or "none"})')
            out[k] = self.text(t, f'{path}.{k}')
        return out

    def detail(self, e, path, tag_kinds):
        """Detail items: ('text', str), ('tech', [lines]), ('tag', kind, text)."""
        out = [('text', t) for t in self.lines(e.get('text'), f'{path}.text')]
        if e.get('tech') is not None:
            out.append(('tech', self.lines(e.get('tech'), f'{path}.tech')))
        for i, d in enumerate(e.get('detail') or []):
            p = f'{path}.detail[{i}]'
            if isinstance(d, str):
                out.append(('text', d))
            elif isinstance(d, dict) and 'tech' in d:
                out.append(('tech', self.lines(d['tech'], f'{p}.tech')))
            elif isinstance(d, dict) and 'tag' in d:
                tg = self.tags(d['tag'], f'{p}.tag', tag_kinds)
                for k, t in tg.items():
                    out.append(('tag', k, t))
            else:
                self.err(p, 'expected text, {tech: [lines]} or {tag: {kind: text}}')
        return out


def parse_card(v, path, V):
    s = str(v).replace(' ', '')
    parts = s.split(':')
    if len(parts) != 2 or any(p not in CARD_ENDS for p in parts):
        V.err(path, f'cardinality "{v}" must be A:B with A and B from {", ".join(CARD_ENDS)} (such as 1:n)')
        return ('1', 'n')
    return tuple(parts)


FLOW_KEYS = {
    'start': ['start', 'id'],
    'action': ['action', 'id', 'text', 'tech', 'detail', 'tags'],
    'control': ['control', 'id', 'checks', 'actions', 'tags'],
    'decision': ['decision', 'id', 'branches', 'tags'],
    'end': ['end', 'id', 'text', 'tech', 'detail', 'tags'],
    'parallel': ['parallel', 'id', 'labels'],
}
BRANCH_KEYS = ['label', 'side', 'result', 'end', 'port', 'loop', 'merge']


def _flow(V, items, path, ctx, lanes_ok=True):
    out = []
    if not isinstance(items, list) or not items:
        V.err(path, 'a flow must be a non-empty list')
        return out
    for i, e in enumerate(items):
        p = f'{path}[{i}]'
        if not isinstance(e, dict):
            V.err(p, 'each flow element must be a mapping with one of: ' + ', '.join(FLOW_KEYS))
            continue
        types = [t for t in FLOW_KEYS if t in e]
        if len(types) != 1:
            V.err(p, 'needs exactly one of: ' + ', '.join(FLOW_KEYS))
            continue
        t = types[0]
        V.mapping(e, p, FLOW_KEYS[t])
        el = dict(k=t, id=e.get('id'), path=p, tags=V.tags(e.get('tags'), f'{p}.tags', ctx['tag_kinds']))
        if el['id'] is not None:
            if not isinstance(el['id'], str) or not ID_RE.match(el['id']):
                V.err(f'{p}.id', 'ids are letters, digits, _ and -, starting with a letter or _')
            elif el['id'] in ctx['ids']:
                V.err(f'{p}.id', f'duplicate id "{el["id"]}" in this component')
            else:
                ctx['ids'].add(el['id'])
        if t == 'parallel':
            if not lanes_ok:
                V.err(p, 'lanes cannot be nested')
                continue
            lanes = e['parallel']
            if not isinstance(lanes, list) or len(lanes) < 2:
                V.err(f'{p}.parallel', 'give a list of at least 2 lanes, each a list of flow elements')
                continue
            el['lanes'] = []
            for j, lane in enumerate(lanes):
                sub = _flow(V, lane, f'{p}.parallel[{j}]', ctx, lanes_ok=False)
                for s in sub:
                    if s['k'] not in ('action', 'control'):
                        V.err(s['path'], 'lanes hold actions and control points only')
                el['lanes'].append(sub)
            el['labels'] = V.lines(e.get('labels'), f'{p}.labels')
            if el['labels'] and len(el['labels']) != len(lanes):
                V.err(f'{p}.labels', 'give one label per lane')
            out.append(el)
            continue
        el['label'] = V.text(e[t], f'{p}.{t}', required=(t != 'start'))
        if t in ('action', 'end'):
            el['detail'] = V.detail(e, p, ctx['tag_kinds'])
        elif t == 'control':
            el['checks'] = V.text(e.get('checks'), f'{p}.checks')
            el['actions'] = V.text(e.get('actions'), f'{p}.actions', required=True)
        elif t == 'decision':
            el['branches'] = []
            brs = e.get('branches')
            if not isinstance(brs, list) or len(brs) < 2:
                V.err(f'{p}.branches', 'a decision needs a list of at least 2 branches')
                brs = brs if isinstance(brs, list) else []
            for j, b in enumerate(brs):
                el['branches'].append(_branch(V, b, f'{p}.branches[{j}]', j, ctx))
            downs = [b for b in el['branches'] if b['side'] == 'down']
            if len(downs) > 1:
                V.err(f'{p}.branches', 'at most one branch can go down (the next element)')
            for side in ('left', 'right'):
                lanes = [b for b in el['branches'] if b['side'] == side and b['kind'] in ('loop', 'merge')]
                boxes = [b for b in el['branches'] if b['side'] == side and b['kind'] in ('result', 'end', 'port')]
                if len(lanes) > 1 or (lanes and boxes):
                    V.err(f'{p}.branches', f'the {side} side holds either one loop or merge, or any number of '
                                           f'results, ends and ports; move a branch to the other side')
        out.append(el)
    return out


def _branch(V, b, p, j, ctx):
    b = V.mapping(b, p, BRANCH_KEYS, required=['label'])
    targets = [k for k in ('result', 'end', 'port', 'loop', 'merge') if k in b]
    if len(targets) > 1:
        V.err(p, 'a branch has at most one of result, end, port, loop, merge')
    kind = targets[0] if targets else 'down'
    side = b.get('side') or ('down' if kind == 'down' else ('right' if j % 2 == 1 else 'left'))
    if side not in SIDES:
        V.err(f'{p}.side', f'side must be one of {", ".join(SIDES)}')
    if kind == 'down' and side != 'down':
        V.err(p, 'a branch going left or right needs a result, end, port, loop or merge')
    if kind != 'down' and side == 'down':
        V.err(f'{p}.side', 'only the branch to the next element goes down; use left or right')
    br = dict(label=V.text(b.get('label'), f'{p}.label', True), side=side, kind=kind, path=p)
    if kind == 'result':
        r = b['result']
        if isinstance(r, str):
            r = {'title': r}
        r = V.mapping(r, f'{p}.result', ['title', 'text', 'tech', 'detail', 'then'], required=['title'])
        br['title'] = V.text(r.get('title'), f'{p}.result.title', True)
        br['detail'] = V.detail(r, f'{p}.result', ctx['tag_kinds'])
        br['then'] = r.get('then')
    elif kind == 'end':
        r = b['end']
        if isinstance(r, str):
            r = {'outcome': r}
        r = V.mapping(r, f'{p}.end', ['outcome', 'text', 'tech', 'detail'], required=['outcome'])
        br['title'] = V.text(r.get('outcome'), f'{p}.end.outcome', True)
        br['detail'] = V.detail(r, f'{p}.end', ctx['tag_kinds'])
    elif kind == 'port':
        br['title'] = V.text(b['port'], f'{p}.port', True)
        if not ID_RE.match(br['title'] or '_'):
            V.err(f'{p}.port', 'a port name is an id (letters, digits, _ and -); connectors use it as '
                               '<component>.<port>')
        ctx['ports'].add(br['title'])
    elif kind in ('loop', 'merge'):
        br['then'] = b[kind]
    return br


def _check_flow_targets(V, flow, ctx):
    """loop targets must be earlier (or self); merge targets any later element, the next one included."""
    index = {}
    for i, e in enumerate(flow):
        if e.get('id'):
            index[e['id']] = i
    for i, e in enumerate(flow):
        if e['k'] == 'parallel':
            for lane in e['lanes']:
                for s in lane:
                    if s.get('id'):
                        index.setdefault(s['id'], i)
    for i, e in enumerate(flow):
        if e['k'] != 'decision':
            continue
        for b in e['branches']:
            t = b.get('then')
            if b['kind'] == 'loop':
                if t == 'self':
                    b['then_i'] = i
                elif t not in index:
                    V.err(f'{b["path"]}.loop', f'"{t}" is not an element id in this flow')
                elif index[t] > i:
                    V.err(f'{b["path"]}.loop', f'"{t}" comes later; use merge for a later element')
                else:
                    b['then_i'] = index[t]
            elif b['kind'] == 'merge':
                if t not in index:
                    V.err(f'{b["path"]}.merge', f'"{t}" is not an element id in this flow')
                elif index[t] <= i:
                    V.err(f'{b["path"]}.merge', f'"{t}" must come later (use loop for an earlier '
                                                f'element)')
                else:
                    b['then_i'] = index[t]
            elif b['kind'] == 'result' and t is not None:
                if t == 'self':
                    b['then_i'] = i
                elif t not in index:
                    V.err(f'{b["path"]}.result.then', f'"{t}" is not an element id in this flow '
                                                      f'(use self, an earlier id or a later id)')
                else:
                    b['then_i'] = index[t]


def _element(V, eid, e, path, tag_kinds):
    if not ID_RE.match(eid):
        V.err(path, 'element ids are letters, digits, _ and -, starting with a letter or _')
    e = V.mapping(e, path, required=['kind'])
    kind = e.get('kind')
    if kind not in ELEMENT_KINDS:
        V.err(f'{path}.kind', f'"{kind}" is not a kind (one of: {", ".join(ELEMENT_KINDS)})')
        return None
    el = dict(id=eid, kind=kind, path=path, title=V.text(e.get('title'), f'{path}.title', kind != 'note'),
              tags=V.tags(e.get('tags'), f'{path}.tags', tag_kinds), width=e.get('width'))
    common = ['kind', 'title', 'tags', 'width']
    if kind == 'store':
        V.mapping(e, path, common + ['store', 'sub', 'scope', 'tables', 'relations', 'items'])
        sk = e.get('store', 'relational')
        if sk not in STORE_KINDS:
            V.err(f'{path}.store', f'"{sk}" is not a store kind (one of: {", ".join(STORE_KINDS)})')
        el['store'] = sk
        el['sub'] = V.lines(e.get('sub'), f'{path}.sub')
        el['scope'] = V.text(e.get('scope'), f'{path}.scope')
        el['items'] = V.lines(e.get('items'), f'{path}.items')
        el['tables'] = []
        tnames = {}
        for i, t in enumerate(e.get('tables') or []):
            tp = f'{path}.tables[{i}]'
            t = V.mapping(t, tp, ['name', 'columns'], required=['name', 'columns'])
            cols = []
            for j, c in enumerate(t.get('columns') or []):
                cp = f'{tp}.columns[{j}]'
                if isinstance(c, str):
                    c = {'name': c}
                c = V.mapping(c, cp, ['name', 'pk', 'fk', 'type'], required=['name'])
                cols.append(dict(name=V.text(c.get('name'), f'{cp}.name', True), pk=bool(c.get('pk')),
                                 fk=c.get('fk'), type=V.text(c.get('type'), f'{cp}.type'), path=cp))
            name = V.text(t.get('name'), f'{tp}.name', True)
            if name in tnames:
                V.err(f'{tp}.name', f'duplicate table "{name}"')
            tnames[name] = cols
            el['tables'].append(dict(name=name, columns=cols, path=tp))
        if el['tables'] and sk != 'relational':
            V.err(f'{path}.tables', f'tables belong in a relational store; a {sk} store lists items')
        for t in el['tables']:
            for c in t['columns']:
                if c['fk']:
                    tt = str(c['fk']).split('.')
                    if len(tt) != 2 or tt[0] not in tnames or tt[1] not in [x['name'] for x in tnames[tt[0]]]:
                        V.err(f'{c["path"]}.fk', f'"{c["fk"]}" must be <table>.<column> in this store '
                                                 f'(cross-store links go under references:)')
        el['relations'] = []
        for i, r in enumerate(e.get('relations') or []):
            rp = f'{path}.relations[{i}]'
            r = V.mapping(r, rp, ['from', 'to', 'card'], required=['from', 'to', 'card'])
            for k in ('from', 'to'):
                if r.get(k) not in tnames:
                    V.err(f'{rp}.{k}', f'"{r.get(k)}" is not a table in this store')
            el['relations'].append(dict(a=r.get('from'), b=r.get('to'), card=parse_card(r.get('card'), f'{rp}.card', V),
                                        path=rp))
        el['_tables'] = tnames
        return el
    allowed = common + ['items', 'sub']
    if kind in ('component', 'panel'):
        allowed += ['flow', 'numbered', 'direction', 'side_width']
    if kind == 'control':
        allowed += ['checks', 'actions']
    if kind == 'note':
        allowed += ['text', 'about']
    V.mapping(e, path, allowed)
    el['items'] = V.lines(e.get('items'), f'{path}.items')
    el['sub'] = V.lines(e.get('sub'), f'{path}.sub')
    if kind == 'control':
        if e.get('checks'):
            el['sub'] = [V.text(e.get('checks'), f'{path}.checks')] + el['sub']
        el['actions'] = V.lines(e.get('actions'), f'{path}.actions')
        el['items'] = el['actions'] + el['items']
    if kind == 'note':
        el['sub'] = V.lines(e.get('text'), f'{path}.text') + el['sub']
        el['about'] = e.get('about')
    el['flow'] = None
    el['ports'] = set()
    el['flow_ids'] = set()
    if e.get('flow') is not None:
        ctx = dict(ids=set(), ports=set(), tag_kinds=tag_kinds)
        el['flow'] = _flow(V, e['flow'], f'{path}.flow', ctx)
        _check_flow_targets(V, el['flow'], ctx)
        el['ports'] = ctx['ports']
        el['flow_ids'] = ctx['ids']
        el['numbered'] = bool(e.get('numbered'))
        d = e.get('direction')
        if d not in (None, 'top-down', 'left-to-right'):
            V.err(f'{path}.direction', 'direction is top-down or left-to-right')
        el['direction'] = d
        sw = e.get('side_width')
        if isinstance(sw, (int, float)):
            sw = {'right': sw}
        el['side_width'] = V.mapping(sw, f'{path}.side_width', ['left', 'right']) if sw is not None else {}
        if el['items']:
            V.err(f'{path}.items', 'a box holds a flow or items, not both')
    return el


TOP_KEYS = ['archflow', 'title', 'theme', 'settings', 'labels', 'legend', 'tags', 'parameters', 'terms',
            'columns', 'elements', 'boundaries', 'connectors', 'references']


def load(path):
    with open(path, encoding='utf-8') as fh:
        try:
            data = yaml.safe_load(fh)
        except yaml.YAMLError as ex:
            raise SpecError([f'{path}: not valid YAML: {ex}'])
    spec = normalise(data, os.path.dirname(os.path.abspath(path)))
    spec['file'] = path
    return spec


def loads(text, base='.'):
    return normalise(yaml.safe_load(text), base)


def normalise(data, base='.'):
    V = _V()
    d = V.mapping(data, 'spec', TOP_KEYS, required=['columns', 'elements'])
    if V.errors:
        raise SpecError(V.errors)
    spec = dict(title=V.text(d.get('title'), 'title'), base=base)
    th = d.get('theme')
    spec['theme'] = os.path.join(base, th) if th else None
    spec['settings'] = V.mapping(d.get('settings') or {}, 'settings',
                                 ['spacing', 'gutter', 'lane', 'margin', 'aspect', 'aspect_tolerance',
                                  'canvas_width', 'legend', 'legend_width', 'direction', 'min_font',
                                  'min_contrast', 'min_fill'])
    spec['labels'] = {k: V.text(v, f'labels.{k}') for k, v in V.mapping(d.get('labels') or {}, 'labels').items()}
    lg = V.mapping(d.get('legend') or {}, 'legend', ['groups', 'placement', 'title'])
    spec['legend'] = dict(groups=V.mapping(lg.get('groups') or {}, 'legend.groups',
                                           ['boxes', 'flow', 'arrows', 'stores', 'tags', 'parameters', 'terms']),
                          placement=lg.get('placement'), title=lg.get('title', 'Legend'))
    if spec['legend']['placement'] not in (None, 'auto', 'bottom', 'right', 'left'):
        V.err('legend.placement', 'placement is auto, bottom, right or left')
    spec['tags'] = {}
    for k, t in V.mapping(d.get('tags') or {}, 'tags').items():
        if isinstance(t, str):
            t = {'meaning': t}
        t = V.mapping(t, f'tags.{k}', ['prefix', 'meaning'], required=['meaning'])
        spec['tags'][k] = dict(prefix=V.text(t.get('prefix') or f'{k}:', f'tags.{k}.prefix'),
                               meaning=V.text(t.get('meaning'), f'tags.{k}.meaning'))
    tag_kinds = list(spec['tags'])
    spec['parameters'] = []
    for i, g in enumerate(d.get('parameters') or []):
        g = V.mapping(g, f'parameters[{i}]', ['group', 'names'], required=['group', 'names'])
        spec['parameters'].append(dict(group=V.text(g.get('group'), f'parameters[{i}].group', True),
                                       names=V.lines(g.get('names'), f'parameters[{i}].names')))
    spec['terms'] = []
    for i, t in enumerate(d.get('terms') or []):
        t = V.mapping(t, f'terms[{i}]', ['term', 'text'], required=['term', 'text'])
        spec['terms'].append(dict(term=V.text(t.get('term'), f'terms[{i}].term', True),
                                  text=V.text(t.get('text'), f'terms[{i}].text', True)))
    # elements
    spec['elements'] = {}
    els = V.mapping(d.get('elements'), 'elements')
    for eid, e in els.items():
        el = _element(V, str(eid), e, f'elements.{eid}', tag_kinds)
        if el:
            spec['elements'][str(eid)] = el
    E = spec['elements']
    # columns
    spec['columns'] = []
    placed = {}
    cols = d.get('columns')
    if not isinstance(cols, list) or not cols:
        V.err('columns', 'give a non-empty list of columns')
        cols = []
    for ci, c in enumerate(cols):
        cp = f'columns[{ci}]'
        c = V.mapping(c, cp, ['id', 'width', 'items'], required=['items'])
        col = dict(id=c.get('id') or f'c{ci}', width=c.get('width'), items=[], path=cp)
        for ii, it in enumerate(c.get('items') or []):
            ip = f'{cp}.items[{ii}]'
            if isinstance(it, str):
                it = {'id': it}
            it = V.mapping(it, ip, ['id', 'row', 'widths', 'beside', 'align', 'gap'])
            ids = [it['id']] if 'id' in it else list(it.get('row') or [])
            if not ids:
                V.err(ip, 'an item is an element id, {id: ...} or {row: [ids]}')
            for x in ids:
                if x not in E:
                    V.err(ip, f'"{x}" is not an element id')
                elif x in placed:
                    V.err(ip, f'"{x}" is already placed at {placed[x]}')
                else:
                    placed[x] = ip
            widths = it.get('widths')
            if widths is not None and (not isinstance(widths, list) or len(widths) != len(ids)):
                V.err(f'{ip}.widths', 'give one width weight per element in the row')
                widths = None
            if it.get('align', 'centre') not in ('centre', 'center', 'top'):
                V.err(f'{ip}.align', 'align is centre or top')
            col['items'].append(dict(ids=ids, widths=widths, beside=it.get('beside'),
                                     align=it.get('align', 'centre'), gap=it.get('gap'), path=ip))
        spec['columns'].append(col)
    for eid in E:
        if eid not in placed:
            V.err(f'elements.{eid}', 'not placed in any column (add it to columns[].items)')

    def check_ref(ref, path, allow_port=True):
        if not isinstance(ref, str):
            V.err(path, 'expected an element reference such as orders_db or intake.save')
            return
        parts = ref.split('.')
        if parts[0] not in E:
            V.err(path, f'"{parts[0]}" is not an element id')
            return
        el = E[parts[0]]
        if len(parts) == 1:
            return
        if el['kind'] == 'store':
            if parts[1] not in el['_tables']:
                V.err(path, f'"{parts[1]}" is not a table of {parts[0]}')
            elif len(parts) == 3 and parts[2] not in [c['name'] for c in el['_tables'][parts[1]]]:
                V.err(path, f'"{parts[2]}" is not a column of {parts[0]}.{parts[1]}')
            elif len(parts) > 3:
                V.err(path, 'a store reference is <store>.<table> or <store>.<table>.<column>')
        elif el.get('flow') is not None:
            if len(parts) > 2:
                V.err(path, 'a component reference is <component> or <component>.<flow id or port>')
            elif parts[1] not in el['flow_ids'] and parts[1] not in el['ports']:
                V.err(path, f'"{parts[1]}" is not a flow element id or port of {parts[0]}')
        else:
            V.err(path, f'{parts[0]} has no flow or tables to point into')

    for i, it in ((i, it) for c in spec['columns'] for i, it in enumerate(c['items'])):
        if it['beside'] is not None:
            check_ref(it['beside'], f'{it["path"]}.beside')
    for eid, el in E.items():
        if el['kind'] == 'note':
            if el.get('about') is not None:
                check_ref(el['about'], f'{el["path"]}.about')
    # connectors
    spec['connectors'] = []
    for i, c in enumerate(d.get('connectors') or []):
        p = f'connectors[{i}]'
        c = V.mapping(c, p, ['from', 'to', 'kind', 'label', 'async', 'two_way', 'via'], required=['from', 'to'])
        kind = c.get('kind', 'data')
        if kind not in CONNECTOR_KINDS:
            V.err(f'{p}.kind', f'"{kind}" is not a connector kind (one of: {", ".join(CONNECTOR_KINDS)})')
            kind = 'data'
        check_ref(c.get('from'), f'{p}.from')
        check_ref(c.get('to'), f'{p}.to')
        via = c.get('via') or []
        if isinstance(via, str):
            via = [via]
        for j, v in enumerate(via):
            m = re.match(r'^(left|right|above|below):(.+)$', str(v))
            if not m or m.group(2) not in E:
                V.err(f'{p}.via[{j}]', 'a via hint is left:<id>, right:<id>, above:<id> or below:<id>')
        spec['connectors'].append(dict(a=c.get('from'), b=c.get('to'), kind=CONNECTOR_KINDS[kind],
                                       label=V.text(c.get('label'), f'{p}.label'), async_=bool(c.get('async')),
                                       two_way=bool(c.get('two_way')), via=via, path=p))
    spec['references'] = []
    for i, r in enumerate(d.get('references') or []):
        p = f'references[{i}]'
        r = V.mapping(r, p, ['from', 'to', 'card', 'label'], required=['from', 'to', 'card'])
        for k in ('from', 'to'):
            check_ref(r.get(k), f'{p}.{k}')
            ref = str(r.get(k))
            if ref.split('.')[0] in E and E[ref.split('.')[0]]['kind'] != 'store':
                V.err(f'{p}.{k}', 'references link store tables (<store>.<table>[.<column>])')
        spec['references'].append(dict(a=r.get('from'), b=r.get('to'), card=parse_card(r.get('card'), f'{p}.card', V),
                                       label=V.text(r.get('label'), f'{p}.label'), path=p))
    # boundaries
    spec['boundaries'] = []
    bids = set()
    for i, b in enumerate(d.get('boundaries') or []):
        p = f'boundaries[{i}]'
        b = V.mapping(b, p, ['id', 'kind', 'label', 'contains', 'shape'], required=['id', 'kind', 'label', 'contains'])
        if b.get('kind') not in BOUNDARY_KINDS:
            V.err(f'{p}.kind', f'"{b.get("kind")}" is not a boundary kind (one of: {", ".join(BOUNDARY_KINDS)})')
        if b.get('shape', 'auto') not in ('auto', 'rect'):
            V.err(f'{p}.shape', 'shape is auto (L-shaped or notched when that saves space) or rect')
        bids.add(b.get('id'))
        spec['boundaries'].append(dict(id=b.get('id'), kind=b.get('kind'), label=V.text(b.get('label'), f'{p}.label'),
                                       contains=list(b.get('contains') or []), shape=b.get('shape', 'auto'), path=p))
    for b in spec['boundaries']:
        for j, x in enumerate(b['contains']):
            if x not in E and x not in bids:
                V.err(f'{b["path"]}.contains[{j}]', f'"{x}" is not an element or boundary id')
    # nesting must be a tree
    parent = {}
    for b in spec['boundaries']:
        for x in b['contains']:
            if x in parent:
                V.err(b['path'], f'"{x}" is already inside boundary "{parent[x]}"; nest boundaries instead')
            parent[x] = b['id']
    spec['boundary_parent'] = parent
    if V.errors:
        raise SpecError(V.errors)
    return spec


def iter_texts(spec):
    """Yield (path, element id, text) for every text a reader sees."""
    if spec.get('title'):
        yield 'title', None, spec['title']
    pre = {k: v['prefix'] for k, v in spec['tags'].items()}
    for eid, el in spec['elements'].items():
        p = el['path']
        if el.get('title'):
            yield f'{p}.title', eid, el['title']
        for k, t in el.get('tags', {}).items():
            yield f'{p}.tags.{k}', eid, f'{pre.get(k, k + ":")} {t}'
        for i, t in enumerate(el.get('sub') or []):
            yield f'{p}.sub[{i}]', eid, t
        for i, t in enumerate(el.get('items') or []):
            yield f'{p}.items[{i}]', eid, t
        if el.get('scope'):
            yield f'{p}.scope', eid, el['scope']
        for t in el.get('tables') or []:
            yield t['path'] + '.name', eid, t['name']
            for c in t['columns']:
                yield c['path'], eid, c['name'] + (f' {c["type"]}' if c['type'] else '')
        for e in _walk_flow(el.get('flow') or []):
            yield from _flow_texts(e, eid, pre)
    for c in spec['connectors']:
        if c['label']:
            yield c['path'] + '.label', None, c['label']
    for r in spec['references']:
        if r['label']:
            yield r['path'] + '.label', None, r['label']
    for b in spec['boundaries']:
        yield b['path'] + '.label', None, b['label']
    for i, t in enumerate(spec['terms']):
        yield f'terms[{i}]', None, f'{t["term"]}: {t["text"]}'


def _walk_flow(flow):
    for e in flow:
        yield e
        if e['k'] == 'parallel':
            for lane in e['lanes']:
                yield from _walk_flow(lane)


def _flow_texts(e, eid, pre):
    p = e['path']
    if e.get('label'):
        yield f'{p}.{e["k"]}', eid, e['label']
    for k, t in e.get('tags', {}).items():
        yield f'{p}.tags.{k}', eid, f'{pre.get(k, k + ":")} {t}'
    for i, d in enumerate(e.get('detail') or []):
        if d[0] == 'text':
            yield f'{p}.detail[{i}]', eid, d[1]
        elif d[0] == 'tech':
            for j, t in enumerate(d[1]):
                yield f'{p}.tech[{j}]', eid, t
        else:
            yield f'{p}.detail[{i}]', eid, f'{pre.get(d[1], d[1] + ":")} {d[2]}'
    if e.get('checks'):
        yield f'{p}.checks', eid, e['checks']
    if e.get('actions'):
        yield f'{p}.actions', eid, e['actions']
    for i, t in enumerate(e.get('labels') or []):
        yield f'{p}.labels[{i}]', eid, t
    for b in e.get('branches') or []:
        yield b['path'] + '.label', eid, b['label']
        if b.get('title'):
            yield b['path'] + '.' + b['kind'], eid, b['title']
        for i, d in enumerate(b.get('detail') or []):
            if d[0] == 'text':
                yield f'{b["path"]}.detail[{i}]', eid, d[1]
            elif d[0] == 'tech':
                for j, t in enumerate(d[1]):
                    yield f'{b["path"]}.tech[{j}]', eid, t
