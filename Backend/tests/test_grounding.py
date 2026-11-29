"""These fixtures are synthetic. No encrypted test examples are redistributed."""
import io
import json
import unittest
from pathlib import Path

from Backend.persona_engine.registry import CalibrationRegistry
from Backend.research.grounding import Ranker, digest, hits, new_stats, process, project
from Backend.research.mind2web_stream import events
from Backend.research.preparation import grounding_context


def candidate(n, tag):
    return dict(backend_node_id=str(n),tag=tag,attributes=json.dumps({'role':tag}))


def task():
    action=dict(action_uid='A',operation={'op':'CLICK'},pos_candidates=[candidate(1,'button')],
                neg_candidates=[candidate(2,'div')],cleaned_html='<body><button backend_node_id="1">Buy lamp</button></body>')
    return dict(website='example',domain='shop',annotation_id='T',confirmed_task='Find lamp',
                actions=[action,dict(action,action_uid='B',pos_candidates=[])])


def stream(value):
    return io.BytesIO(json.dumps(value).encode())


class GroundingTests(unittest.TestCase):
    def test_streaming_and_missing_targets(self):
        t=task()
        rows=list(events(stream([t])))
        self.assertIsNone(rows[0][2])
        self.assertEqual(rows[1][2],'CLICK')
        self.assertIsNone(rows[2][1])
        features,pos=project(grounding_context(rows[1][1],t['confirmed_task'],'CLICK'))
        self.assertFalse(pos)
        self.assertIn('2',features)

    def test_bounded_action_partitions(self):
        t=task()
        t['actions']=[dict(t['actions'][0],action_uid=str(i)) for i in range(220)]
        self.assertGreater(len(stream([t]).getvalue()),65536)
        self.assertEqual(sum(a is not None for _,a,_ in events(stream([t]),limit=1024)),220)
        with self.assertRaisesRegex(ValueError,'bounded'):
            list(events(stream([t]),limit=90))

    def test_duplicate_and_invalid_trailing_bytes(self):
        t=task()
        t['actions'][1]['action_uid']='A'
        with self.assertRaisesRegex(ValueError,'Duplicate action'):
            list(events(stream([t])))
        with self.assertRaisesRegex(ValueError,'Trailing'):
            list(events(io.BytesIO(b'[] garbage')))

    def test_feature_supervision_separation(self):
        t=task()
        ctx=grounding_context(t['actions'][0],t['confirmed_task'],None)
        features,pos=project(ctx)
        self.assertEqual(pos,{'1'})
        self.assertEqual(features['1'][4],1)
        # Switching labels cannot change the candidate features.
        swapped,opposite=project(dict(ctx,positives=ctx['negatives'],negatives=ctx['positives']))
        self.assertEqual(swapped,features)
        self.assertEqual(opposite,{'2'})
        ranker=Ranker()
        ranker.update(features,pos)
        ranker.freeze()
        with self.assertRaisesRegex(ValueError,'frozen'):
            ranker.update(features,opposite)

    def test_exact_ties(self):
        self.assertAlmostEqual(hits([1]*4,[0,1],1),.5)
        self.assertAlmostEqual(hits([1]*4,[0,1],2),5/6)
        self.assertEqual(hits([2,0,1],[1],2),0)
        self.assertEqual(hits([],[],5),0)

    def test_repeated_task_in_evaluation_is_rejected_before_scoring(self):
        owners={'T':'fit'}
        with self.assertRaisesRegex(ValueError,'split leakage'):
            process(stream([task()]),'test_task',Ranker(),set(),new_stats(),owners,{})

    def test_artifact_and_splits(self):
        p=Path(__file__).resolve().parents[1]/'research/mind2web_pilot'
        d=CalibrationRegistry().register(json.loads((p/'declaration.json').read_bytes()))
        self.assertEqual(d['artifact_sha256'],digest(p/'model.json'))
        loaded=Ranker.load(p/'model.json',d['artifact_sha256'])
        with self.assertRaisesRegex(ValueError,'checksum'):
            Ranker.load(p/'model.json','0'*64)
        with self.assertRaisesRegex(ValueError,'frozen'):
            loaded.update({},set())
        self.assertEqual(d['status'],'provisional')
        splits=json.loads((p/'evaluation.json').read_bytes())['splits']
        self.assertFalse(set(splits['fit']['websites']) & set(splits['validation']['websites']))
        self.assertFalse(set(splits['fit']['websites']) & set(splits['test_website']['websites']))
        self.assertFalse(set(splits['fit']['domains']) & set(splits['test_domain']['domains']))
