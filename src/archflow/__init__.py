"""archflow: architecture component and data flow diagrams from a YAML spec."""
__version__ = '0.1.0'

from .spec import load, loads, SpecError          # noqa: F401
from .render import build                          # noqa: F401
