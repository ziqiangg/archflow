"""Text measuring and wrapping.

Widths are estimated from the character count, with one width factor per face:
0.52 of the font size for regular text, 0.56 for bold and 0.55 for monospace.
Only monospace text breaks long words (code has no spaces to break at).
"""
import textwrap

K_REGULAR = 0.52
K_BOLD = 0.56
K_MONO = 0.55


def factor(mono=False, bold=False):
    if mono:
        return K_MONO
    return K_BOLD if bold else K_REGULAR


def text_width(t, size, mono=False, bold=False):
    """Estimated width of one line of text in pixels."""
    return len(t) * size * factor(mono, bold)


def chars_for(width, size, mono=False, bold=False):
    """How many characters fit in `width` pixels (at least 8)."""
    return max(8, int(width / (size * factor(mono, bold))))


def wrapw(t, width, size, mono=False, bold=False, indent=''):
    """Wrap `t` to `width` pixels. Returns at least one line."""
    n = chars_for(width, size, mono, bold)
    return textwrap.wrap(t, n, subsequent_indent=indent, drop_whitespace=not mono,
                         break_long_words=mono) or ['']


def fits(t, width, size, mono=False, bold=False):
    return len(t) <= chars_for(width, size, mono, bold)
