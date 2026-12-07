"""Content blocks: grey explanatory text, white monospace technical boxes, and tags.

A detail list holds ('text', str), ('tech', [lines]) and ('tag', kind, text) items.
block_layout measures, block_draw draws.
"""
from .textfit import wrapw, fits, text_width

DS = 16          # explanatory text size
TS = 15          # technical text and tag size
TAG_SIZE = 15


def tag_text(cv, kind, text):
    prefix, _ = cv.tagdefs.get(kind, (f'{kind}:', None))
    return f'{prefix} {text}'


def tag_color(cv, kind):
    return cv.tagdefs.get(kind, (None, cv.th.color('muted')))[1]


def tags_width(cv, tags):
    return sum(text_width(tag_text(cv, k, t), TAG_SIZE, mono=True) + 12 for k, t in tags.items())


def block_layout(detail, width):
    """Returns ([(kind, lines, extra)], height, wrapped_tech_lines)."""
    out, h, wrapped = [], 0, []
    for d in detail:
        if d[0] == 'tag':
            out.append(('tag', [d[2]], d[1]))
            h += 20
        elif d[0] == 'tech':
            ls = []
            for line in d[1]:
                if not fits(line, width - 20, TS, mono=True):
                    wrapped.append(line)
                ls += wrapw(line, width - 20, TS, mono=True, indent='    ')
            out.append(('tech', ls, None))
            h += 6 + 10 + len(ls) * 19 + 6 + 4
        else:
            ls = wrapw(d[1], width, DS)
            out.append(('text', ls, None))
            h += len(ls) * 20
    return out, h, wrapped


def block_draw(cv, x, y, width, layout, within=None):
    yy = y
    for kind, ls, extra in layout:
        if kind == 'tag':
            yy += 20
            cv.text(x, yy, tag_text(cv, extra, ls[0]), TAG_SIZE, color=tag_color(cv, extra), mono=True, within=within)
        elif kind == 'text':
            for line in ls:
                yy += 20
                cv.text(x, yy, line, DS, color=cv.th.color('muted'), within=within)
        else:
            yy += 6
            hh = 10 + len(ls) * 19 + 6
            cv.box(x, yy, width, hh, 'tech', record=False)
            for i, line in enumerate(ls):
                cv.text(x + 10, yy + 22 + i * 19, line, TS, mono=True, color=cv.th.text_color('tech'),
                        within=within)
            yy += hh + 4
    return yy


def draw_tags(cv, x_right, y, tags, own_line_x=None, late=True):
    """Tags right-aligned on a title row, ending at x_right."""
    xx = x_right
    for k, t in reversed(list(tags.items())):
        s = tag_text(cv, k, t)
        cv.text(xx, y, s, TAG_SIZE, color=tag_color(cv, k), anchor='end', mono=True, late=late)
        xx -= text_width(s, TAG_SIZE, mono=True) + 12


def draw_tag_lines(cv, x, y, tags, late=True):
    """Tags on their own lines, starting below baseline y. Returns the last baseline."""
    for k, t in tags.items():
        y += 20
        cv.text(x, y, tag_text(cv, k, t), TAG_SIZE, color=tag_color(cv, k), mono=True, late=late)
    return y
