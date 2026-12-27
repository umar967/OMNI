import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from Backend.agents.exploration_agent import explore_next, review_run
from Backend.agents.persona_agent import evaluate_ux
from Backend.app import storage
from Backend.app.schemas import PlanInput
from Backend.app.server import app
from Backend.interaction_budget import InteractionBudget
from Backend.mobile.calculator import decide
from Backend.persona_engine.resolver import agent_persona, resolve_persona, compatibility_record
from Backend.planning import build_cases
from Backend.task_engine import PRESETS, UniversalTask, normalize_task, resolve_task
from Backend.tests.test_accounts import engineer_session
from Backend.tests.test_persona_feedback import interaction


PRIVATE = 'PRIVATE_CHECK_843'
URL = 'https://shop.test/'
PERSON = dict(name='Visitor', criteria=[PRIVATE], goal=PRIVATE, review_criteria=[PRIVATE])


class TaskEngineTests(unittest.TestCase):
    def test_library_matrix_matches_custom_equivalents(self):
        def outcome(profile, **source):
            plan = PlanInput(url=URL, persona_id='test', **source)
            task = normalize_task(plan.model_dump())
            try:
                status = resolve_task(task, profile, plan.url)
            except ValueError as exc:
                if task.method != 'mobile':
                    raise
                return 'rejected', str(exc)
            cases = build_cases(task.contract.description, compatibility_record(profile), task.method)
            return status, [{k:v for k,v in case.items() if k != 'id'} for case in cases]

        for path in (storage.DEFAULT_ROOT/'personas').glob('*.json'):
            raw = json.loads(path.read_text(encoding='utf8'))
            custom = resolve_persona(raw).persona.model_dump()
            custom['provenance']['origin'] = 'custom'
            for key, definition in PRESETS.items():
                with self.subTest(persona=path.stem, preset=key):
                    self.assertEqual(outcome(raw, preset_id=key),
                                     outcome(custom, task_definition=definition.model_dump()))

    def test_preset_and_custom_normalize_identically(self):
        for key, definition in PRESETS.items():
            args = dict(url=URL, persona_id='visitor')
            built = PlanInput(**args, preset_id=key)
            custom = PlanInput(**args, task_definition=definition)
            legacy = PlanInput(**args, method=definition.method, instructions=definition.contract.description)
            for body in (built, custom, legacy):
                self.assertEqual(normalize_task(body.model_dump()), definition)
        with self.assertRaises(ValidationError):
            PlanInput(url=URL, persona_id='visitor', preset_id='fake')
        with self.assertRaises(ValueError):
            normalize_task(dict(method='live', instructions='Something else', preset_id='shopping-cart'))
        with self.assertRaises(ValidationError):
            UniversalTask(method='live', contract={'description':' '}, status='ready')
        with self.assertRaises(ValidationError):
            UniversalTask(method='live', contract={'description':'Find help'}, schema_version='99')

    def test_readiness_is_derived(self):
        task = UniversalTask(method='live', contract=dict(description='Play Garden tour',
            endpoint=dict(strategy='video_playback', expected_url=URL+'watch',
                          expected_title='Garden tour', title_selector=PRIVATE)))
        self.assertEqual(resolve_task(task, PERSON, URL).status, 'ready')
        with self.assertRaises(ValueError):
            resolve_task(task, PERSON, 'https://other.test')
        task.contract.description = 'Play another video'
        self.assertEqual(resolve_task(task, PERSON, URL).status, 'review_required')
        self.assertEqual(resolve_task(PRESETS['registration'], PERSON, URL).verification, 'manual')
        self.assertEqual(resolve_task(PRESETS['product-search'], PERSON, URL).status, 'exploratory')
        keyboard = resolve_persona(PERSON).persona.model_dump()
        keyboard['profile']['environment']['input_method'] = 'keyboard_only'
        readiness = resolve_task(task, keyboard, URL)
        self.assertEqual(readiness.status, 'blocked')
        with self.assertRaises(ValueError):
            readiness.require_supported()

    def test_private_fields_never_reach_prompt_or_schema(self):
        goal = 'Find the garden'
        for person in [PERSON, resolve_persona(PERSON).persona.model_dump()]:
            projected = agent_persona(person, goal)
            self.assertNotIn(PRIVATE, json.dumps(projected))
            dirty = dict(projected, runtime_profile=PERSON, cases=[PRIVATE],
                         required_objectives=[PRIVATE], criteria=[PRIVATE])
            context = InteractionBudget(goal, 25, []).decision_context(dirty, [])
            self.assertEqual(context, projected)
            with patch('Backend.agents.exploration_agent.request_json', return_value={
                    'persona_feedback':{}, 'findings':[PRIVATE]}) as request:
                explore_next(dirty, {'controls':[]}, [])
                review = review_run(dirty, [interaction()], {'reason':PRIVATE})
                self.assertEqual(review['findings'], [])
                self.assertEqual(request.call_count, 2)
                for call in request.call_args_list:
                    self.assertNotIn(PRIVATE, json.dumps(call.args))
                    self.assertIn(goal, call.args[0])
                self.assertNotIn('findings', request.call_args.args[1]['properties'])
            with patch('Backend.mobile.calculator.request_json', return_value={'key':'7'}) as mobile:
                decide(dirty, ['7'], [])
                self.assertNotIn(PRIVATE, json.dumps(mobile.call_args.args))
            with tempfile.TemporaryDirectory() as folder, patch(
                    'Backend.agents.persona_agent.generate_json', return_value={'findings':[]}) as image:
                path = Path(folder)/'screen.png'
                path.write_bytes(b'fixture')
                evaluate_ux(person, goal, path)
                self.assertNotIn(PRIVATE, image.call_args.args[0][0])

    def test_optional_analyst_is_separate_and_cannot_replace_feedback(self):
        feedback = {'overall_impression':{'comment':'I found the link.'}}
        for second in (RuntimeError('offline'), {'findings':[], 'persona_feedback':{}}):
            with patch('Backend.agents.exploration_agent.request_json',
                       side_effect=[{'persona_feedback':feedback}, second]) as request:
                result = review_run(PERSON, [interaction()], technical_analysis=True)
                self.assertEqual(result['persona_feedback'], feedback)
                self.assertEqual(request.call_count, 2)
                self.assertNotIn('technical analyst', request.call_args_list[0].args[0])
                self.assertNotIn('Persona context', request.call_args_list[1].args[0])
                self.assertNotIn(PRIVATE, str(request.call_args_list))

    def test_api_plan_parity_and_no_write_validation(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, 'ROOT', Path(folder)):
            engineer_session(self)
            client = TestClient(app, headers={'X-OMNI-Client':'workspace'})
            preset = json.loads((storage.DEFAULT_ROOT/'personas/first_time_user.json').read_text(encoding='utf8'))
            storage.save_persona('builtin', preset)
            storage.save_persona('custom', resolve_persona(preset).persona.model_dump())
            task = client.get('/api/tasks/presets').json()['shopping-cart']
            self.assertIn('contract', client.get('/api/tasks/schema').json()['properties'])
            a = dict(url=URL, persona_id='builtin', preset_id='shopping-cart')
            b = dict(url=URL, persona_id='custom', task_definition=task, task_readiness={'status':'ready'})
            self.assertEqual(client.post('/api/tasks/validate', json=a).json(),
                             client.post('/api/tasks/validate', json=b).json())
            self.assertFalse(storage.records('plans'))
            plans = [client.post('/api/plans', json=body).json() for body in (a,b)]
            for plan in plans:
                self.assertEqual(plan['task_readiness']['status'], 'exploratory')
                self.assertEqual(plan['task_readiness']['active_calibration_ids'], [])
                for c in plan['cases']:
                    del c['id']
            self.assertEqual(plans[0]['cases'], plans[1]['cases'])
            self.assertEqual(client.post('/api/plans', json=dict(b, instructions='Other')).status_code, 422)
