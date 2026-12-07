"""Themes: styles per kind, global settings and legibility helpers."""
import copy
from importlib import resources

import yaml

DASHES = {'solid': None, 'dashed': '8 5', 'dotted': '2 4', 'dashdot': '12 4 2 4'}

BOX_KINDS = ['input', 'component', 'control', 'output', 'external', 'panel', 'note', 'ref']
FLOW_KINDS = ['action', 'tech', 'decision', 'result', 'start', 'end', 'bar']
BOUNDARY_KINDS = ['process', 'trust', 'network', 'scope']
STORE_KINDS = ['relational', 'key_value', 'document', 'vector', 'queue', 'blob', 'cache']
ARROW_KINDS = ['data', 'control_flow', 'create', 'read', 'update', 'delete', 'reference', 'note_link']
CRUD = ['create', 'read', 'update', 'delete']


class ThemeError(ValueError):
    pass


def _merge(base, over, path='theme'):
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v, f'{path}.{k}')
        else:
            base[k] = v
    return base


def default_data():
    txt = resources.files('archflow').joinpath('themes/default.yaml').read_text(encoding='utf-8')
    return yaml.safe_load(txt)


class Theme:
    def __init__(self, data):
        self.data = data
        self.g = data['global']
        self.colors = data['colors']
        self.fonts = data['fonts']

    @classmethod
    def load(cls, path=None, override=None):
        data = default_data()
        if path:
            with open(path, encoding='utf-8') as f:
                user = yaml.safe_load(f) or {}
            if not isinstance(user, dict):
                raise ThemeError(f'{path}: a theme file must be a mapping')
            unknown = set(user) - set(data)
            if unknown:
                raise ThemeError(f'{path}: unknown theme section(s): {", ".join(sorted(unknown))}')
            for k in (user.get('kinds') or {}):
                if k not in data['kinds']:
                    raise ThemeError(f'{path}: kinds.{k}: unknown kind')
            _merge(data, user)
        if override:
            _merge(data, copy.deepcopy(override))
        return cls(data)

    # -- per kind --
    def k(self, kind):
        st = dict(self.data['defaults'])
        st.update(self.data['kinds'].get(kind, {}))
        return st

    def dash(self, kind):
        d = self.k(kind).get('dash', 'solid')
        return DASHES.get(d, d)

    def color(self, name):
        return self.colors.get(name, name)

    def text_color(self, kind):
        return self.color(self.k(kind).get('text', 'dark'))

    def font(self, kind):
        return self.fonts[self.k(kind).get('font', 'sans')]

    def tag_color(self, tag_kind, order):
        tags = self.data.get('tags') or {}
        if tag_kind in tags:
            return tags[tag_kind]
        pal = self.data['tag_palette']
        return pal[order % len(pal)]

    def legend_text(self, kind):
        return self.data['legend'].get(kind, kind)

    def group_title(self, group):
        return self.data['legend_groups'].get(group, group)

    # -- legibility --
    def signature(self, kind):
        """What a kind looks like apart from colour."""
        st = self.k(kind)
        w = st.get('width', 2)
        wc = 'thin' if w < 1.8 else ('normal' if w < 2.8 else 'thick')
        return (st.get('shape'), self.dash(kind) or 'solid', wc, st.get('head'), st.get('font'))


def luminance(hexc):
    h = hexc.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)
