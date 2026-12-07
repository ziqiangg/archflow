"""Write the blind-test questions for a facts file.

Usage: archflow questions facts.yaml [-o questions.json]

Each fact becomes one question: its `question` key when given, otherwise the
`fact` sentence with every `expect` phrase replaced by ____. A fact whose
sentence contains none of its phrases needs a `question` key; it is reported
and skipped. The output holds ids and questions only, never the answers.

The blind agent writes its answers in this one form, which grade.py reads:
  {"answers": [{"id": "F01", "answer": "..."}, ...]}
"""
import argparse
import json
import re
import sys

import yaml

ANSWER_FORM = '{"answers": [{"id": "F01", "answer": "..."}]}'


def expect_of(ft):
    ex = ft['expect']
    return [str(x) for x in (ex if isinstance(ex, list) else [ex])]


def graded_phrases(ft):
    """The phrases an answer must contain: all of them for a `question` key,
    otherwise the ones the cloze sentence blanks."""
    if ft.get('question'):
        return expect_of(ft)
    return [p for p in expect_of(ft) if re.search(re.escape(p), str(ft['fact']), re.I)]


def make_questions(facts):
    out, skipped = [], []
    for ft in facts:
        if ft.get('question'):
            out.append({'id': ft['id'], 'question': str(ft['question'])})
            continue
        text, blanked = str(ft['fact']), 0
        for ph in sorted(expect_of(ft), key=len, reverse=True):
            text, n = re.subn(re.escape(ph), '____', text, flags=re.I)
            blanked += n
        if blanked:
            out.append({'id': ft['id'],
                        'question': f'Fill each ____ from the figure: {text}'})
        else:
            skipped.append(ft['id'])
    return out, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(prog='archflow questions')
    ap.add_argument('facts')
    ap.add_argument('-o', '--out', default='questions.json')
    a = ap.parse_args(argv)
    with open(a.facts, encoding='utf-8') as fh:
        facts = (yaml.safe_load(fh) or {}).get('facts') or []
    qs, skipped = make_questions(facts)
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(qs, fh, indent=2)
    print(f'{len(qs)} question(s) written to {a.out}')
    print(f'the blind agent writes its answers as {ANSWER_FORM}')
    for fid in skipped:
        print(f'skipped {fid}: no expect phrase in its fact sentence; add a question key')
    return 1 if skipped else 0


if __name__ == '__main__':
    sys.exit(main())
