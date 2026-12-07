"""archflow command line: render, check, trace, crops, questions, grade."""
import argparse
import os
import sys

from .flow import FlowError
from .layout import LayoutError
from .spec import load, SpecError
from .theme import Theme, ThemeError


def _theme(args, spec):
    if getattr(args, 'theme', None):
        return Theme.load(args.theme, override={'global': spec.get('settings') or {}})
    return None


def _build(args):
    from .render import build
    spec = load(args.spec)
    return spec, build(spec, _theme(args, spec))


def cmd_render(args):
    from .render import to_png
    spec, d = _build(args)
    base = os.path.splitext(args.spec)[0]
    out = args.out or (base + '.svg')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(d.svg)
    print(f'wrote {out} ({d.W:.0f} x {d.H:.0f})')
    if args.png:
        to_png(d.svg, args.png, scale=args.scale)
        print(f'wrote {args.png} (scale {args.scale})')
    if d.failed:
        print(f'{len(d.failed)} connector(s) could not be routed; run archflow check', file=sys.stderr)
    return 0


def cmd_check(args):
    from .check import check, summary
    spec, d = _build(args)
    fs = check(spec, d)
    for x in fs:
        print(x)
    print(f'check: {summary(fs)}')
    bad = [x for x in fs if x.level == 'error' or args.strict]
    return 1 if bad else 0


def cmd_trace(args):
    from .trace import load_facts, trace
    spec = load(args.spec)
    facts = load_facts(args.facts)
    res = trace(spec, facts)
    missing = [r for r in res if r[2]]
    for ft, eid, miss in res:
        if miss:
            print(f'MISSING {ft["id"]} ({ft["source"]}): {ft["fact"]}\n    not found: {", ".join(miss)}')
        elif args.verbose:
            print(f'found {ft["id"]} in {eid}')
    print(f'trace: {len(res)} facts, {len(res) - len(missing)} found, {len(missing)} missing')
    return 1 if missing else 0


def cmd_crops(args):
    from .render import crops, build
    if args.src.endswith('.svg'):
        with open(args.src, encoding='utf-8') as fh:
            svg = fh.read()
    else:
        spec = load(args.src)
        svg = build(spec, _theme(args, spec)).svg
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(args.src)), 'crops')
    paths = crops(svg, out, args.rows, args.cols, scale=args.scale)
    for p in paths:
        print(p)
    return 0


def _file_error(ex):
    """A file named on the command line is missing or unreadable: one line, exit 2."""
    what = 'file not found' if isinstance(ex, FileNotFoundError) else (ex.strerror or str(ex))
    print(f'error: {ex.filename or ""}: {what}', file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in ('questions', 'grade'):
        from importlib import import_module
        try:
            return import_module(f'.{argv[0]}', __package__).main(argv[1:])
        except OSError as ex:
            return _file_error(ex)
    ap = argparse.ArgumentParser(prog='archflow', description='Draw architecture component and data flow '
                                                              'diagrams from a YAML spec.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('render', help='write the SVG, and the PNG with --png')
    r.add_argument('spec')
    r.add_argument('-o', '--out', help='SVG path (default: next to the spec)')
    r.add_argument('--png', help='also write a PNG here (needs playwright and Chrome or Edge)')
    r.add_argument('--scale', type=float, default=2, help='PNG device scale factor (default 2)')
    r.add_argument('--theme', help='theme YAML (overrides the spec theme)')
    r.set_defaults(fn=cmd_render)
    c = sub.add_parser('check', help='lint the spec and its layout against the style guide')
    c.add_argument('spec')
    c.add_argument('--theme')
    c.add_argument('--strict', action='store_true', help='fail on warnings too')
    c.set_defaults(fn=cmd_check)
    t = sub.add_parser('trace', help='check that every fact in facts.yaml appears in the spec')
    t.add_argument('spec')
    t.add_argument('facts')
    t.add_argument('-v', '--verbose', action='store_true')
    t.set_defaults(fn=cmd_trace)
    k = sub.add_parser('crops', help='screenshot the diagram in overlapping tiles for review')
    k.add_argument('src', help='spec YAML or rendered SVG')
    k.add_argument('--out', help='folder (default: crops/ next to the source)')
    k.add_argument('--rows', type=int, default=3)
    k.add_argument('--cols', type=int, default=3)
    k.add_argument('--scale', type=float, default=1.5)
    k.add_argument('--theme')
    k.set_defaults(fn=cmd_crops)
    for name, help_ in (('questions', 'write the blind-test questions for a facts file'),
                        ('grade', 'grade blind-test answers against a facts file')):
        sub.add_parser(name, help=help_ + f' (archflow {name} --help)')
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (SpecError, ThemeError, FlowError, LayoutError) as ex:
        print(f'error: {ex}', file=sys.stderr)
        return 2
    except OSError as ex:
        return _file_error(ex)
    except RuntimeError as ex:
        print(f'error: {ex}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
