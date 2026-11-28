"""All generated rows are synthetic and held in a temporary directory."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from Backend.persona_engine.registry import CalibrationRegistry
from Backend.research.preparation import Manifest, prepare
from Backend.research.attention import baseline_grid, element_features, rank_controls, spatial_gain


class PreparationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.member = dict(source_split='train', role='fit', group='family-a')
        geometry = dict(screen_width=200, screen_height=100, image_width=50, image_height=50,
                        left=50, top=0, displayed_width=100, displayed_height=100, evidence='fixture')
        self.shard = dict(adapter='ueyes-v1', path='fixture.csv', participant='p', block='b',
                          columns=dict(stimulus='name', x='x', y='y', valid='ok',
                                       event_id='id', duration_seconds='seconds'),
                          members={'image': self.member}, presentation={'image': geometry},
                          unit='fixation_event')
        self.spec = dict(version='preparation-1', dataset='UEyes', dataset_version='fixture-1',
                         source='https://example.org/fixture', license='test only',
                         data_kind='synthetic', provenance='generated for arithmetic tests',
                         shards=[self.shard])
        self.write('name,x,y,ok,id,seconds\nimage,.5,.25,1,1,.3\n')

    def write(self, content):
        data = content.encode()
        (self.root / self.shard['path']).write_bytes(data)
        self.shard['sha256'] = hashlib.sha256(data).hexdigest()

    def run_prepare(self, **opts):
        return prepare(self.spec, self.root, role='fit', **({'data_kind':'synthetic'} | opts))

    def test_coordinates_and_declaration(self):
        result = self.run_prepare()
        self.assertEqual(result, self.run_prepare())
        row, = result['rows']
        self.assertEqual((row['u'], row['v'], row['image_x'], row['image_y']), (.5,.25,25,12.5))
        self.assertEqual(row['duration_seconds'], .3)
        decl = CalibrationRegistry().register(result['declaration'])
        self.assertEqual((decl['status'], decl['data_kind']), ('provisional','synthetic'))
        self.assertEqual(decl['sample_counts'], {'input':1, 'retained':1})

    def test_missing_invalid_and_bounds(self):
        self.write('name,x,y,ok,id,seconds\nimage,.25,0,1,a,.1\nimage,.75,0,1,b,.1\n'
                   'image,1,0,1,c,.1\nimage,,0,1,d,.1\nimage,.5,0,0,e,.1\nimage,.5,0,,f,.1\n')
        result = self.run_prepare()
        self.assertEqual(result['rows'][0]['u'], 0)
        self.assertEqual(result['declaration']['sample_counts'], dict(input=6, retained=1,
                         outside_stimulus=1, outside_screen=1, missing_or_invalid_number=1,
                         invalid_flag=1, unknown_validity=1))

    def test_integrity_and_class(self):
        with self.assertRaisesRegex(ValueError, 'provenance'):
            self.run_prepare(data_kind='human')
        self.shard['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.run_prepare()

    def test_bad_schema_and_duplicate_event(self):
        self.write('x,y\n0,0\n')
        with self.assertRaisesRegex(ValueError, 'headers'):
            self.run_prepare()
        self.write('name,x,y,ok,id,seconds\n' + 'image,.5,.5,1,a,.1\n'*2)
        with self.assertRaisesRegex(ValueError, 'repeated fixation'):
            self.run_prepare()
        self.shard['unit'] = 'gaze_sample'
        with self.assertRaisesRegex(ValueError, 'duration weights'):
            self.run_prepare()

    def test_human_requires_reviewed_stimulus_provenance(self):
        self.spec['data_kind'] = 'human'
        with self.assertRaisesRegex(ValueError, 'metadata hashes'):
            Manifest.model_validate(self.spec)

    def test_heldout_never_opened(self):
        self.member.update(role='test', source_split='test')
        (self.root / self.shard['path']).unlink()
        self.assertEqual(self.run_prepare()['rows'], [])
        self.member.update(role='fit')
        with self.assertRaisesRegex(ValueError, 'membership'):
            self.run_prepare()

    def test_group_leak(self):
        import copy
        other = copy.deepcopy(self.shard)
        other.update(path='test.csv', sha256='f'*64, participant='q')
        other['members'] = {'heldout':dict(source_split='test', role='test', group='family-a')}
        other['presentation'] = {'heldout':other['presentation']['image']}
        self.spec['shards'].append(other)
        with self.assertRaisesRegex(ValueError, 'crosses split'):
            Manifest.model_validate(self.spec)

    def test_action_projection(self):
        self.shard = dict(adapter='mind2web-v1', members={'task':self.member}, path='task.json')
        self.spec.update(shards=[self.shard], dataset='Mind2Web')
        action = dict(action_uid='a', operation={'op':'CLICK','value':''},
                      pos_candidates=[{'backend_node_id':'10','tag':'button'}], raw_html='fixture')
        self.write(json.dumps([dict(annotation_id='task', actions=[action, dict(action,
                                   action_uid='b', pos_candidates=[])])]))
        result = self.run_prepare()
        self.assertEqual(result['rows'][0]['positive_target_ids'], ['10'])
        decl = CalibrationRegistry().register(result['declaration'])
        self.assertEqual(decl['sample_counts'], dict(input=2, retained=2, missing_target=1))

    def test_spatial_baselines(self):
        row = self.run_prepare()['rows'][0]
        self.assertEqual(spatial_gain(baseline_grid(3), [row])['bits_over_uniform'], 0)
        self.assertGreater(baseline_grid(3, center_sigma=.2)[4], 1/9)
        with self.assertRaises(ValueError):
            spatial_gain([1], [dict(row, unit='gaze_sample')])

    def test_geometry_baselines(self):
        viewport = dict(width=100, height=100)
        def feature(i, x, y, w, h):
            return element_features(dict(id=i, bounding_box=dict(x=x,y=y,width=w,height=h)), viewport)
        a, b = feature(5,-5,0,10,10), feature(2,40,40,20,20)
        self.assertEqual((a['visible_area_css2'], a['visible_fraction']), (50,.5))
        missing = element_features({}, {})
        self.assertIn('viewport.width', missing['missing'])
        self.assertEqual(rank_controls([a,b,missing], 'area'), [2,5])
        self.assertEqual(rank_controls([b,a], 'top_left'), [5,2])
