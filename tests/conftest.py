import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
EXAMPLE = os.path.join(ROOT, 'examples', 'order-service')
LINT = os.path.join(ROOT, 'tests', 'lint')
GOLDEN = os.path.join(ROOT, 'tests', 'golden')
