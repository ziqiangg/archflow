import json
import os
import sys

import pytest

from conftest import ROOT, EXAMPLE

sys.path.insert(0, os.path.join(ROOT, '.claude', 'skills', 'testing-rebuildability', 'scripts'))
import grade  # noqa: E402
import questions  # noqa: E402

FACTS = os.path.join(EXAMPLE, 'facts.yaml')
FACT_LIST = [
    {'id': 'A', 'fact': 'Retries stop after max_tries.', 'source': 'a.py:1', 'expect': ['max_tries']},
    {'id': 'B', 'fact': 'x', 'source': 'a.py:2', 'expect': ['dropped', 'unknown_ref'],
     'question': 'What happens to an unknown update?'},
]


def write(tmp_path, name, data):
    p = tmp_path / name
    p.write_text(json.dumps(data), encoding='utf-8')
    return str(p)


def facts_file(tmp_path):
    import yaml
    p = tmp_path / 'facts.yaml'
    p.write_text(yaml.safe_dump({'facts': FACT_LIST}), encoding='utf-8')
    return str(p)


def test_reads_the_mapping_form():
    assert grade.answers_map({'F01': 'a', 'outline': 'o'}) == {'F01': 'a'}


def test_reads_the_list_form_and_ignores_outline():
    data = {'outline': 'o', 'answers': [{'id': 'F01', 'answer': 'a'}, {'id': 'F02', 'answer': 'b'}]}
    assert grade.answers_map(data) == {'F01': 'a', 'F02': 'b'}


def test_list_form_rows_need_an_id():
    with pytest.raises(ValueError, match=r'answers\[0\]'):
        grade.answers_map({'answers': [{'answer': 'a'}]})


def test_questions_and_grader_agree_on_the_answer_form():
    data = json.loads(questions.ANSWER_FORM)
    assert grade.answers_map(data) == {'F01': '...'}


def test_exact_pass_ignores_case_spacing_and_curly_quotes():
    score, missed = grade.grade(FACT_LIST, {'A': 'MAX_TRIES', 'B': 'it is Dropped,  logged as ‘unknown_ref’'})
    assert score == 1 and missed == []


def test_worklist_holds_each_miss_with_its_expected_phrases():
    answers = {'A': 'max_tries', 'B': 'thrown away and logged'}
    _, missed = grade.grade(FACT_LIST, answers)
    assert grade.worklist(missed, answers) == [
        {'id': 'B', 'fact': 'x', 'expected': ['dropped', 'unknown_ref'], 'answer': 'thrown away and logged'}]


def test_verdicts_are_checked():
    with pytest.raises(ValueError, match='not a miss'):
        grade.load_verdicts([{'id': 'Z', 'verdict': 'lost', 'reason': 'r'}], {'B'})
    with pytest.raises(ValueError, match='verdict'):
        grade.load_verdicts([{'id': 'B', 'verdict': 'maybe', 'reason': 'r'}], {'B'})
    with pytest.raises(ValueError, match='reason'):
        grade.load_verdicts([{'id': 'B', 'verdict': 'lost'}], {'B'})


def test_cli_exact_then_merge(tmp_path, capsys):
    facts = facts_file(tmp_path)
    answers = write(tmp_path, 'answers.json', {'answers': [{'id': 'A', 'answer': 'max_tries'},
                                                           {'id': 'B', 'answer': 'discarded; logged'}]})
    work = str(tmp_path / 'misses.json')
    assert grade.main([facts, answers, '--worklist', work, '--pass', '0.9']) == 1
    assert [m['id'] for m in json.load(open(work, encoding='utf-8'))] == ['B']
    assert 'exact score 50%' in capsys.readouterr().out

    verdicts = write(tmp_path, 'verdicts.json',
                     [{'id': 'B', 'verdict': 'recovered', 'reason': 'discarded means dropped'}])
    assert grade.main([facts, answers, '--merge', verdicts, '--pass', '0.9']) == 0
    out = capsys.readouterr().out
    assert 'recovered B' in out and 'final score 100%' in out


def test_merge_keeps_a_miss_without_a_verdict_lost(tmp_path, capsys):
    facts = facts_file(tmp_path)
    answers = write(tmp_path, 'answers.json', {'A': 'nope', 'B': 'nope'})
    verdicts = write(tmp_path, 'verdicts.json', [{'id': 'A', 'verdict': 'recovered', 'reason': 'r'}])
    assert grade.main([facts, answers, '--merge', verdicts]) == 1
    out = capsys.readouterr().out
    assert 'lost B' in out and 'final score 50%' in out


def test_bad_verdicts_file_exits_2(tmp_path):
    facts = facts_file(tmp_path)
    answers = write(tmp_path, 'answers.json', {'A': 'nope'})
    verdicts = write(tmp_path, 'verdicts.json', {'A': 'recovered'})
    assert grade.main([facts, answers, '--merge', verdicts]) == 2


def test_example_questions_cover_every_fact(tmp_path):
    out = str(tmp_path / 'q.json')
    assert questions.main([FACTS, '-o', out]) == 0
    import yaml
    ids = [f['id'] for f in yaml.safe_load(open(FACTS, encoding='utf-8'))['facts']]
    assert [q['id'] for q in json.load(open(out, encoding='utf-8'))] == ids
