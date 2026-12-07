from archflow.spec import loads
from archflow.render import build, make_theme
from archflow.svg import Canvas
from archflow.theme import Theme


def spec_of(text):
    return loads(text)


def canvas(spec=None):
    th = make_theme(spec) if spec else Theme.load()
    if not spec:
        th._tagdefs = {}
    return Canvas(th)


def diagram(text):
    return build(loads(text))
