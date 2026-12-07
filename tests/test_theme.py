import pytest

from archflow.theme import Theme, ThemeError, contrast, BOX_KINDS, STORE_KINDS, ARROW_KINDS, BOUNDARY_KINDS


def test_default_theme_styles_every_kind():
    th = Theme.load()
    for k in BOX_KINDS + STORE_KINDS + ARROW_KINDS + BOUNDARY_KINDS:
        assert 'stroke' in th.k(k)
    assert th.dash('panel') == '12 4 2 4'
    assert th.dash('data') is None


def test_theme_file_overrides_per_kind(tmp_path):
    p = tmp_path / 't.yaml'
    p.write_text('kinds:\n  action: {fill: "#000000", dash: "3 3"}\nglobal: {spacing: 60}\n')
    th = Theme.load(str(p))
    assert th.k('action')['fill'] == '#000000'
    assert th.dash('action') == '3 3'
    assert th.g['spacing'] == 60
    assert th.k('component')['fill'] == '#FFFFFF'


def test_unknown_kind_is_an_error(tmp_path):
    p = tmp_path / 't.yaml'
    p.write_text('kinds:\n  widget: {fill: "#000000"}\n')
    with pytest.raises(ThemeError, match='kinds.widget'):
        Theme.load(str(p))


def test_contrast_ratio():
    assert round(contrast('#000000', '#FFFFFF'), 1) == 21.0
    assert contrast('#FFFFFF', '#FFFFFF') == 1


def test_default_kinds_differ_by_more_than_colour():
    th = Theme.load()
    groups = [BOX_KINDS + BOUNDARY_KINDS, STORE_KINDS, ['data', 'control_flow', 'reference', 'note_link']]
    for g in groups:
        sigs = [th.signature(k) for k in g]
        assert len(sigs) == len(set(sigs)), g


def test_crud_label_colours_are_legible():
    th = Theme.load()
    for k in ('create', 'read', 'update', 'delete'):
        assert contrast(th.k(k)['stroke'], '#FFFFFF') >= 4.5
