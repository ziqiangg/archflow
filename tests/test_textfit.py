from archflow.textfit import wrapw, text_width, fits, K_BOLD, K_MONO, K_REGULAR


def test_factors_match_the_source_engine():
    assert (K_REGULAR, K_BOLD, K_MONO) == (0.52, 0.56, 0.55)


def test_width_grows_with_bold_and_mono():
    t = 'abcdef'
    assert text_width(t, 10) < text_width(t, 10, bold=True)
    assert text_width(t, 10, mono=True) == len(t) * 10 * 0.55


def test_regular_text_never_breaks_words():
    lines = wrapw('a verylongunbreakableword here', 60, 16)
    assert 'verylongunbreakableword' in lines


def test_mono_breaks_long_words_and_indents():
    lines = wrapw('x' * 80, 200, 15, mono=True, indent='    ')
    assert len(lines) > 1 and lines[1].startswith('    ')


def test_a_line_that_fits_is_not_wrapped():
    line = 'q = embed(text)'
    assert fits(line, text_width(line, 15, mono=True) + 1, 15, mono=True)
    assert wrapw(line, text_width(line, 15, mono=True) + 1, 15, mono=True) == [line]


def test_empty_text_gives_one_line():
    assert wrapw('', 100, 16) == ['']
