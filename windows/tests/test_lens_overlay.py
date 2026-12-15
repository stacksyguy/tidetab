"""Regression for the Qt rounded rectangle overload used by TideLens."""
import ast
from pathlib import Path
import unittest

class LensOverlayTests(unittest.TestCase):
    def test_painter_overloads(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / 'lens_tools.py').read_text(encoding='utf-8'))
        selector = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'RegionSelector')
        paint = next(n for n in selector.body if isinstance(n, ast.FunctionDef) and n.name == 'paintEvent')
        calls = [n for n in ast.walk(paint) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'drawRoundedRect']
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertIn(len(call.args), (3, 6), 'Qt requires both xRadius and yRadius')
        coords = next(c for c in calls if len(c.args) == 6)
        self.assertEqual([ast.literal_eval(a) for a in coords.args], [12,12,300,34,17,17])
