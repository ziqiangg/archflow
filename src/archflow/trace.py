"""Facts coverage: every fact in facts.yaml must appear in some spec element.

facts.yaml:
    facts:
      - id: F1
        fact: one sentence a reader should learn from the diagram
        source: path/to/file.py:42          # where the fact comes from
        expect: [phrase, another phrase]   # all must appear in one element's text
        in: element_id                      # optional: the element that must hold them
"""
import re

import yaml

from .spec import iter_texts, SpecError

SRC_RE = re.compile(r'^.+:\d+(-\d+)?$')


def load_facts(path):
    with open(path, encoding='utf-8') as fh:
        data = yaml.safe_load(fh) or {}
    errs = []
    facts = data.get('facts') if isinstance(data, dict) else None
    if not isinstance(facts, list) or not facts:
        raise SpecError([f'{path}: facts: give a non-empty list of facts'])
    seen = set()
    for i, ft in enumerate(facts):
        p = f'facts[{i}]'
        if not isinstance(ft, dict):
            errs.append(f'{p}: expected a mapping')
            continue
        for k in ('id', 'fact', 'source', 'expect'):
            if k not in ft:
                errs.append(f'{p}: missing "{k}"')
        if ft.get('id') in seen:
            errs.append(f'{p}.id: duplicate id "{ft.get("id")}"')
        seen.add(ft.get('id'))
        if 'source' in ft and not SRC_RE.match(str(ft['source'])):
            errs.append(f'{p}.source: give file:line, such as src/app.py:42')
        ex = ft.get('expect')
        if isinstance(ex, str):
            ft['expect'] = [ex]
        elif ex is not None and (not isinstance(ex, list) or not ex):
            errs.append(f'{p}.expect: give a phrase or a list of phrases')
    if errs:
        raise SpecError(errs)
    return facts


def _norm(s):
    return re.sub(r'\s+', ' ', s.replace('’', "'")).strip().lower()


def trace(spec, facts):
    """Returns a list of (fact, element id or None, missing phrases)."""
    by_el = {}
    for path, eid, t in iter_texts(spec):
        key = eid or path.split('.')[0].split('[')[0]
        by_el.setdefault(key, []).append(_norm(t))
    joined = {k: ' | '.join(v) for k, v in by_el.items()}
    out = []
    for ft in facts:
        phrases = [_norm(str(x)) for x in ft['expect']]
        cands = [ft['in']] if ft.get('in') else list(joined)
        best, best_missing = None, phrases
        for k in cands:
            txt = joined.get(k, '')
            missing = [p for p in phrases if p not in txt]
            if len(missing) < len(best_missing):
                best, best_missing = k, missing
            if not missing:
                break
        out.append((ft, best if not best_missing else None, best_missing))
    return out
