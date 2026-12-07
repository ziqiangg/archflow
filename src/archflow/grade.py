"""Grade blind-test answers against a facts file.

Usage:
  archflow grade facts.yaml answers.json [--pass 0.9] [--worklist misses.json]
  archflow grade facts.yaml answers.json --merge verdicts.json [--pass 0.9]

answers.json is the blind agent's file. The form questions.py asks for is
  {"answers": [{"id": "F01", "answer": "..."}, ...]}
and a plain mapping {"F01": "..."} is read too. Other top-level keys (such as
"outline") are ignored.

First pass (exact): a fact counts as recovered when its answer contains every
phrase it is graded on (case, spacing and curly quotes ignored): all `expect`
phrases for a fact with a `question` key, otherwise the phrases its cloze
question blanked. Each miss is written to the worklist, a JSON list of
{"id", "fact", "expected", "answer"}, for a grader agent to judge by meaning.

Second pass (--merge): verdicts.json is the grader agent's list
  [{"id": "F08", "verdict": "recovered" | "lost", "reason": "..."}]
A miss marked recovered counts; a miss with no verdict stays lost.

Prints one line per lost fact and the score; exits 1 when the score is below
--pass, or 2 when the answers or verdicts file is malformed.
"""
import argparse
import json
import re
import sys

import yaml

from .questions import graded_phrases

VERDICTS = ('recovered', 'lost')


def norm(s):
    s = str(s)
    for a, b in (('’', "'"), ('‘', "'"), ('“', '"'), ('”', '"')):
        s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip().lower()


def answers_map(data):
    """Read either answers form into {id: answer text}."""
    if isinstance(data, dict) and isinstance(data.get('answers'), list):
        out = {}
        for i, row in enumerate(data['answers']):
            if not isinstance(row, dict) or 'id' not in row:
                raise ValueError(f'answers[{i}] needs an "id" and an "answer"')
            out[str(row['id'])] = str(row.get('answer', ''))
        return out
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()
                if k != 'outline' and not isinstance(v, (dict, list))}
    raise ValueError('answers file must be a JSON object')


def grade(facts, answers):
    """Exact pass. Returns (score, [(fact, lost phrases)])."""
    missed = []
    for ft in facts:
        ans = norm(answers.get(ft['id'], ''))
        lost = [p for p in graded_phrases(ft) if norm(p) not in ans]
        if lost:
            missed.append((ft, lost))
    score = 1 - len(missed) / len(facts) if facts else 0.0
    return score, missed


def worklist(missed, answers):
    return [{'id': ft['id'], 'fact': str(ft['fact']), 'expected': graded_phrases(ft),
             'answer': answers.get(ft['id'], '')} for ft, _ in missed]


def load_verdicts(data, miss_ids):
    """Check the grader agent's verdicts; returns {id: (verdict, reason)}."""
    if not isinstance(data, list):
        raise ValueError('verdicts file must be a JSON list')
    out = {}
    for i, row in enumerate(data):
        if not isinstance(row, dict):
            raise ValueError(f'verdicts[{i}] must be an object')
        fid, v = str(row.get('id', '')), row.get('verdict')
        why = str(row.get('reason', '')).strip()
        if fid not in miss_ids:
            raise ValueError(f'verdicts[{i}].id: "{fid}" is not a miss of the exact pass')
        if v not in VERDICTS:
            raise ValueError(f'verdicts[{i}].verdict: must be one of {", ".join(VERDICTS)}')
        if not why:
            raise ValueError(f'verdicts[{i}].reason: give a one-line reason')
        out[fid] = (v, why)
    return out


def merge(facts, missed, verdicts):
    """Final score once the grader agent has judged each miss."""
    lost = [(ft, ph) for ft, ph in missed
            if verdicts.get(ft['id'], ('lost', ''))[0] != 'recovered']
    score = 1 - len(lost) / len(facts) if facts else 0.0
    return score, lost


def main(argv=None):
    ap = argparse.ArgumentParser(prog='archflow grade')
    ap.add_argument('facts')
    ap.add_argument('answers')
    ap.add_argument('--pass', dest='threshold', type=float, default=0.9)
    ap.add_argument('--worklist', default='misses.json', help='where the exact-pass misses go')
    ap.add_argument('--merge', metavar='VERDICTS', help="the grader agent's verdicts on the misses")
    a = ap.parse_args(argv)
    with open(a.facts, encoding='utf-8') as fh:
        facts = (yaml.safe_load(fh) or {}).get('facts') or []
    with open(a.answers, encoding='utf-8') as fh:
        try:
            answers = answers_map(json.load(fh))
        except ValueError as e:
            print(f'error: {a.answers}: {e}')
            return 2
    score, missed = grade(facts, answers)
    n = len(facts)
    if not a.merge:
        for ft, lost in missed:
            print(f"missed {ft['id']} ({ft['source']}): {ft['fact']} -- lost: {', '.join(lost)}")
        with open(a.worklist, 'w', encoding='utf-8') as fh:
            json.dump(worklist(missed, answers), fh, indent=2, ensure_ascii=False)
        print(f'exact score {score:.0%} ({n - len(missed)}/{n} facts recovered); '
              f'{len(missed)} miss(es) written to {a.worklist}')
        return 0 if score >= a.threshold else 1
    with open(a.merge, encoding='utf-8') as fh:
        try:
            verdicts = load_verdicts(json.load(fh), {ft['id'] for ft, _ in missed})
        except ValueError as e:
            print(f'error: {a.merge}: {e}')
            return 2
    for ft, _ in missed:
        v, why = verdicts.get(ft['id'], ('lost', 'no verdict given'))
        print(f"{v} {ft['id']} ({ft['source']}): {why}")
    final, lost = merge(facts, missed, verdicts)
    print(f'exact score {score:.0%}; final score {final:.0%} ({n - len(lost)}/{n} facts recovered)')
    return 0 if final >= a.threshold else 1


if __name__ == '__main__':
    sys.exit(main())
