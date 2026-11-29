"""Offline FiWI tests; the original 208 MiB archive is optional."""
import json
import unittest
from pathlib import Path

from PIL import Image

from Backend.research.fiwi import compare, coverage, frozen, group, normalize, support


class FiwiTests(unittest.TestCase):
    def test_colored_footprint_keeps_dim_pixels(self):
        im = Image.new('RGB',(16,8))
        im.paste((0,0,1),(4,2,8,4))
        fractions = coverage(support(im))
        self.assertEqual(fractions[5],1)
        self.assertEqual(sum(fractions),1)

    def test_metrics_and_empty_masks(self):
        self.assertIsNone(normalize([0]*16))
        self.assertIsNone(compare([1,0],[.5,.5])['cc'])
        self.assertEqual(compare([1,0],[0,1])['intersection'],0)
        self.assertAlmostEqual(compare([.2,.8],[.2,.8])['cc'],1)
        self.assertEqual(group(0,0),'unknown')
        self.assertEqual(group(.1,.2),'mixed')

    def test_frozen_grid_and_published_denominators(self):
        grid, center = frozen()
        self.assertAlmostEqual(sum(grid),1)
        self.assertEqual(len(center),16)
        data = json.loads((Path(__file__).resolve().parents[1]/'research/fiwi_external/evaluation.json').read_bytes())
        ids = {p['id'] for p in data['pages']}
        self.assertEqual(len(ids),87)
        self.assertFalse(ids.intersection(data['excluded']))
        self.assertEqual(len(data['excluded']),62)
        self.assertEqual(sum(g['n'] for g in data['mask_groups'].values()),87)
