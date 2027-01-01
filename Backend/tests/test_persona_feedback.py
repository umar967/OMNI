"""Check evidence handling for simulated persona experience reports."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from Backend.agents.exploration_agent import apply_review, clean_review, review_run


def interaction(result='executed'):
    before = {
        'url': 'http://example.test/', 'visible_text': 'Explore the collection',
        'controls': [{'id': 0, 'name': 'Explore the collection'}],
    }
    after = {
        'url': 'http://example.test/products', 'visible_text': 'The everyday edit.',
        'controls': [],
    }
    return {
        'step': 1, 'decision': {'action': 'click', 'target': 0, 'value': '',
                              'reason': 'I want to see the products.'},
        'result': result, 'before': before, 'after': after,
        'observed_change': {'url': True, 'visible_text': True},
    }


def review():
    comment = {
        'comment': 'I would understand where to begin browsing.',
        'steps': [1], 'evidence': 'Explore the collection',
    }
    return {
        'persona_feedback': {
            'overall_impression': deepcopy(comment),
            'what_worked_well': [deepcopy(comment)],
            'difficult_moments': [], 'suggested_improvements': [],
        },
        'findings': [], 'flow_assessments': [],
        'coverage_gaps': ['No coverage gaps observed'],
    }


class PersonaFeedbackTests(unittest.TestCase):
    def test_feedback_is_retained_without_any_defect(self):
        result = clean_review(review(), [interaction()])
        report = {'actions_recorded': 1, 'coverage': {'flows': [
            {'name': 'Search the collection', 'status': 'untested'},
        ]}}
        apply_review(report, result)
        self.assertTrue(report['persona_feedback']['what_worked_well'])
        self.assertEqual(report['findings'], [])
        self.assertEqual(report['feedback_type'], 'simulated_persona_experience')
        self.assertIn('not measured human feelings', report['feedback_note'])
        self.assertEqual(report['coverage_gaps'],
                         ['Search the collection: untested in the recorded visit.'])

    def test_partial_log_supports_uncited_persona_preference(self):
        row = interaction()
        row.update(after={}, screenshots={}, evidence_errors={'after_screenshot':'TimeoutError'})
        comment = {'comment':'I would prefer a quantity selector next to Add to cart.'}
        raw = {'findings':[], 'persona_feedback':{'suggested_improvements':[comment]}}
        cleaned = clean_review(raw, [row])
        item = cleaned['persona_feedback']['suggested_improvements'][0]
        self.assertEqual(item['comment'],comment['comment'])
        self.assertEqual(item['evidence_assessment'],'unconfirmed')
        self.assertEqual(cleaned['findings'],[])

    def test_historical_subjective_rejection_recovered_on_read(self):
        from Backend.finding_validation import report_claim_view, VERSION
        reason = 'Missing executed evidence or mismatched quotation.'
        report = dict(finding_validation_version=VERSION, review_status='unavailable', review_disposition='all_rejected',
                      findings=[], persona_feedback={}, review_validation=dict(excluded_items=['difficult_moments: '+reason]),
                      unsupported_claims=[dict(reason=reason, proposal={'comment':'I would prefer a clearer label.'})])
        projected = report_claim_view(report,[interaction()])
        self.assertEqual(projected['persona_feedback']['difficult_moments'][0]['evidence_assessment'],'unconfirmed')
        self.assertEqual(report['persona_feedback'],{})

    def test_journal_notes_survive_multiple_steps_and_screen_failures(self):
        from Backend.action_journal import ActionJournal
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'history.json'
            journal = ActionJournal(path, [])
            for step in (1,2):
                row = journal.begin(step, interaction()['before'], dict(action='click', target=0,
                    experience_note='I expected to see the collection.'), 0)
                journal.capture(row, Mock(), Path(directory), 'before', Mock(side_effect=RuntimeError()))
            saved = json.loads(path.read_text(encoding='utf8'))
            self.assertEqual([r['experience_note'] for r in saved], ['I expected to see the collection.']*2)
            self.assertTrue(all('before_screenshot' in r['evidence_errors'] for r in saved))

    def test_invented_quote_and_unknown_step_are_excluded(self):
        candidate = review()
        candidate['persona_feedback']['difficult_moments'] = [
            {'comment': 'I might be unsure.', 'steps': [1], 'evidence': 'Made up label'},
            {'comment': 'I might be unsure.', 'steps': [99], 'evidence': 'Explore'},
        ]
        result = clean_review(candidate, [interaction()])
        self.assertEqual([i['evidence'] for i in result['persona_feedback']['difficult_moments']], ['', ''])
        self.assertEqual(result['review_validation']['excluded_items'], [])

    def test_tool_failure_cannot_support_website_feedback(self):
        result = clean_review(review(), [interaction('automation_error')])
        self.assertIsNone(result['persona_feedback']['overall_impression'])
        self.assertEqual(result['persona_feedback']['what_worked_well'], [])

    def test_no_clear_issue_placeholder_is_not_a_defect(self):
        candidate = review()
        candidate['findings'] = [
            {'issue': 'No clear issue', 'steps': [1],
             'evidence': 'Explore the collection'},
        ]
        result = clean_review(candidate, [interaction()])
        self.assertEqual(result['findings'], [])

    def test_review_request_uses_experience_schema_and_preserves_reason(self):
        with patch.dict('os.environ', {'OMNI_MODEL_PROVIDER':'gemini'}), patch('Backend.agents.exploration_agent.request_json', return_value=review()) as request:
            review_run({'name': 'First-Time User'}, [interaction()])
        prompt, schema = request.call_args.args
        self.assertIn('persona_feedback', schema['required'])
        self.assertIn('never measured emotions', prompt)
        self.assertIn('I want to see the products.', prompt)
        json.dumps(schema)

    def test_feedback_catalog_and_dispositions(self):
        from Backend.finding_validation import feedback_catalog
        history = [interaction()]
        anchor = next(v for v in feedback_catalog(history).values() if v['control_id'] == 0)
        item = dict(comment='The website loaded successfully.', steps=[1],
                    evidence=anchor['excerpt'], evidence_id=anchor['id'])
        def check(items):
            raw = {'findings':[], 'persona_feedback':{'what_worked_well':items}}
            with patch('Backend.agents.exploration_agent.request_json', return_value=raw) as request:
                response = review_run({}, history)
            self.assertIn(anchor['id'], request.call_args.args[0])
            result = {}
            apply_review(result, clean_review(response, history))
            return result
        accepted = check([item])
        self.assertEqual(accepted['review_disposition'], 'accepted')
        self.assertEqual(accepted['persona_feedback']['what_worked_well'][0]['evidence_id'], anchor['id'])
        for changes in [dict(evidence='Invented'), dict(evidence_id='unknown'), dict(steps=[2]), dict(steps=[True]),
                        dict(comment='Search and menu buttons were clearly labeled.'),
                        dict(comment='The menu was present.'), dict(comment='The purchase succeeded.'),
                        dict(comment="The user's goal was achieved."),dict(comment='The requested task was completed successfully.')]:
            invalid = {**item, **changes}
            rejected = check([invalid])
            self.assertEqual(rejected['review_disposition'], 'all_rejected')
            self.assertTrue(rejected['unsupported_claims'])
            self.assertEqual(check([item,invalid])['review_disposition'], 'partially_accepted')
        result = {}
        apply_review(result, clean_review({'findings':'broken'}, history))
        self.assertEqual(result['review_disposition'], 'invalid_response')

    def test_decision_memory_after_fill_is_safe_and_actionable(self):
        from Backend.agents.exploration_agent import compact_history, explore_next
        before = dict(url='https://shop.test', visible_text='Search', controls=[
            dict(id=2, name='Search', tag='input', type='search', filled=False)])
        after = {**before, 'controls':[{**before['controls'][0], 'filled':True}]}
        row = dict(step=1, before=before, after=after, result='executed', action_status='executed',
                   decision=dict(action='fill',target=2,value='private-fixture'), observed_change={})
        memory = compact_history([row])[0]
        self.assertFalse(memory['target_before']['filled'])
        self.assertTrue(memory['matching_controls_after'][0]['filled'])
        self.assertNotIn('private-fixture',json.dumps(memory))
        for status in ('executed','blocked','outcome_unknown'):
            with patch('Backend.agents.exploration_agent.request_json',return_value={'action':'press','target':2,'value':'Enter'}) as request:
                explore_next({}, after, [{**row,'action_status':status}])
            prompt = request.call_args.args[0]
            actions = json.loads(prompt.split('PREVIOUS ACTIONS AND RESULTS: ',1)[1].splitlines()[0])
            self.assertEqual(actions[0]['action_status'], status)
            self.assertIn('Currently populated search inputs (consider Enter if appropriate): [2]',prompt)
            self.assertNotIn('private-fixture',prompt)

    def test_saved_run_reviewer_persists_feedback_without_browser_actions(self):
        from Backend.review_saved_run import main
        with tempfile.TemporaryDirectory() as folder:
            run_dir = Path(folder)
            for name, data in (
                ('persona.json', {'name': 'First-Time User'}),
                ('history.json', [interaction()]),
                ('report.json', {'review_status': 'not_completed', 'findings': [],
                                 'limitations': ['Review failed; retry needed.']}),
            ):
                (run_dir / name).write_text(json.dumps(data), encoding='utf-8')
            with patch('sys.argv', ['review_saved_run.py', '--run', folder]), \
                    patch('Backend.review_saved_run.review_run', return_value=review()):
                main()
            report = json.loads((run_dir / 'report.json').read_text(encoding='utf-8'))
            self.assertEqual(report['review_status'], 'completed')
            self.assertTrue(report['persona_feedback']['what_worked_well'])
            self.assertEqual(report['findings'], [])
            self.assertEqual(report['limitations'], [])


if __name__ == '__main__':
    unittest.main()
