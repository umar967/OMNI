import unittest

from Backend.objectives import objective_report
from Backend.task_outcomes import TaskContract, attach_verification, evaluate_sample


class ObjectiveTests(unittest.TestCase):
    def test_root_landing_and_uncertain_click(self):
        report = dict(url='https://fixture.test',task='Book two tickets',
                      initial_navigation=dict(status='response',http_status=200))
        row = dict(step=1,before=dict(url='https://fixture.test/browsing',visible_text='Movies'),
                   target_label='Movies',action_status='outcome_unknown',automation_error='TimeoutError: click')
        result = objective_report(report,[row])
        self.assertEqual(result['objectives'][0]['status'],'Completed')
        self.assertIn('Movies', result['explanation'])
        self.assertIn('timed out',result['explanation'])
        self.assertEqual(result['executive_status'],'COMPLETION UNVERIFIED')
        for url in ('https://other.test','https://fixture.test/specific'):
            self.assertNotEqual(objective_report(dict(report,url=url),[row])['objectives'][0]['status'],'Completed')

    def test_play_is_not_episode_identity(self):
        result = objective_report(dict(self.report,task='Play 1st episode of Garden tour'),[self.row])
        self.assertIn('episode identity',result['explanation'])
        self.assertEqual(result['executive_status'],'COMPLETION UNVERIFIED')

    def setUp(self):
        self.report = dict(task='Play Garden tour', url='https://fixture.test/')
        self.row = dict(step=1, journal_version=1, before=dict(url=self.report['url'], visible_text='Videos'),
                        decision=dict(action='click'), target_label='Play', action_status='executed')
        self.contract = TaskContract(description=self.report['task'], endpoint=dict(strategy='video_playback',
            expected_title='Garden tour', title_selector='h1', expected_url='https://fixture.test/watch'))

    def sample(self, state):
        sample = dict(status=state, url_matches=True, url=self.contract.endpoint.expected_url,
                      title='Garden tour', start=1, end=2)
        result = evaluate_sample(self.contract, sample, step=1, final=True)
        attach_verification(self.report, self.contract, result)

    def result(self):
        return objective_report(self.report, [self.row])

    def test_all_verified(self):
        self.sample('playing')
        self.assertEqual(self.result()['verdict'], 'Task Completed')

    def test_requested_subject_must_match(self):
        self.sample('playing')
        self.report['task'] = 'Play Another clip'
        self.assertEqual(self.result()['verdict'], 'Completion Unverified')

    def test_stop_before_final_objective(self):
        self.row['decision']['action'] = 'stop'
        self.assertEqual(self.result()['objectives'][-1]['status'], 'Not attempted')

    def test_block(self):
        self.row.update(action_status='blocked', dispatch_state='not_dispatched', result='blocked: restricted form')
        item = self.result()['objectives'][-1]
        self.assertEqual(item['status'], 'Blocked')
        self.assertIn('restricted form', item['actual'])

    def test_media_error(self):
        self.sample('media_error')
        item = self.result()['objectives'][-1]
        self.assertEqual(item['status'], 'Not completed')
        self.assertIn('media_error', item['actual'])

    def test_execution_without_confirmation(self):
        self.assertEqual(self.result()['objectives'][-1]['status'], 'Unable to verify')

    def test_document_error_cannot_count_as_opening_site(self):
        self.report['initial_navigation'] = {'status':'response','http_status':503}
        item = self.result()['objectives'][0]
        self.assertEqual(item['status'], 'Not completed')
        self.assertIn('503', item['actual'])

    def test_abrupt_stop_without_history(self):
        self.assertTrue(all(s['status']=='Unable to verify' for s in objective_report(self.report,[])['objectives']))

    def test_comparison_needs_its_own_evidence(self):
        self.report['task']='Search for Tekken 7 and add the most expensive version to the cart.'
        items=self.result()['objectives']
        self.assertEqual(len(items),7)
        self.assertIn('full set',items[3]['actual'])
