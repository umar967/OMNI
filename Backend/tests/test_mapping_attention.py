import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

from Backend.persona_engine.registry import CalibrationRegistry
from Backend.research.mapping import FIT, duration_map, fit, mapping_rows, score
from Backend.research.preparation import MappingShard


class MappingTests(unittest.TestCase):
    def test_partial_source_join_and_duration_validation(self):
        key = 'S1_screenshot_0050.jpeg'
        shard = MappingShard(adapter='mapping-v1', path='test', sha256='a'*64,
                             width=100, height=50, screenshots=[], members={key:dict(
                                 source_split='unassigned', role='fit', group='S1')})
        valid = dict(duration='200', ms_start=100, ms_end=300)
        points = {'50#25':valid, '100#0':valid, 'x#3':valid, '2#2':dict(valid,duration=12)}
        counts = Counter()
        rows = list(mapping_rows(shard, json.dumps({key:dict(fixation_points=points)}),
                                 'fit', counts))
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['u'], rows[0]['v'], rows[0]['exact_image']), (.5,.5,False))
        self.assertEqual(counts, dict(input=4, outside_frame=1, invalid_fields=1, invalid_duration=1))

    def test_weights_and_split(self):
        mass = duration_map([dict(u=0,v=0,duration_ms=1),dict(u=.5,v=.5,duration_ms=3)])
        self.assertEqual((mass[0], mass[10]), (.25,.75))
        maps = dict.fromkeys(FIT, mass)
        self.assertAlmostEqual(sum(fit(maps)), 1)
        with self.assertRaises(ValueError):
            fit(dict(maps,S4=mass))
        self.assertEqual(score(mass,[1/16]*16), 0)

    def test_published_result_integrity(self):
        root = Path(__file__).resolve().parents[1]/'research'/'mapping_pilot'
        content = (root/'experiment.json').read_bytes()
        decl = CalibrationRegistry().register(json.loads((root/'declaration.json').read_bytes()))
        self.assertEqual(decl['artifact_sha256'], hashlib.sha256(content).hexdigest())
        result = json.loads(content)
        self.assertEqual(result['exact_image_rows'],21)
        self.assertEqual(decl['status'],'provisional')
        self.assertEqual(set(result['fit']) & set(result['test']),set())
        self.assertEqual(decl['sample_counts'], dict(fit=41,test=29))
