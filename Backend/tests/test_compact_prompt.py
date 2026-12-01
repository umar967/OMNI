import os
import unittest
from unittest.mock import patch


class CompactPromptTests(unittest.TestCase):
    def test_local_action_prompt_is_small_and_keeps_observed_ids(self):
        from Backend.agents.local_persona import next_action
        from unittest.mock import Mock
        request = Mock(return_value={'action':'fill','target':10,'value':'Visitor','reason':'Enter name'})
        observation = {'visible_text':'Signup', 'controls':[{'id':10,'tag':'input','type':'text','name':'Full name','value':'private-entered-value'}]}
        decision = next_action({'name':'Older user','task':'Try signup'}, observation, [], request)
        prompt, schema = request.call_args.args
        self.assertNotIn('private-entered-value', prompt)
        self.assertLess(len(prompt), 2000)
        self.assertIn('"id":10', prompt)
        self.assertEqual(decision['target'], 10)
        self.assertIn('action', schema['properties'])

    def test_local_experience_is_checked_against_real_executed_steps(self):
        from Backend.agents.local_persona import experience
        from Backend.agents.exploration_agent import clean_review
        from unittest.mock import Mock
        state = {'visible_text':'Full name', 'controls':[{'id':10,'name':'Full name'}]}
        row = {'step':1,'result':'executed','before':state,'after':state,'decision':{'action':'fill','target':10}}
        comment = {'comment':'I could find the name field.','step':1,'evidence':'Full name'}
        request = Mock(return_value={'impression':comment,'helpful':comment,'improvement':comment})
        review = clean_review(experience({'name':'Visitor'}, [row], request), [row])
        self.assertIsNotNone(review['persona_feedback']['overall_impression'])
        self.assertEqual(review['review_validation']['excluded_items'], [])

    def test_already_filled_control_is_not_offered_again(self):
        from Backend.agents.local_persona import next_action
        from unittest.mock import Mock
        control = {'id':10,'tag':'input','type':'text','name':'Full name'}
        state = {'controls':[control], 'visible_text':'Full name'}
        history = [{'result':'executed','decision':{'action':'fill','target':10},
                    'before':state,'observed_change':{'controls':True}}]
        request = Mock(return_value={'action':'stop','target':-1,'value':'','reason':'Done'})
        next_action({'name':'Visitor'},state,history,request)
        self.assertEqual(request.call_args.args[1]['properties']['target']['enum'], [-1])

    def test_legacy_provider_setting_cannot_select_network_transport(self):
        from Backend.agents.exploration_agent import request_json
        with patch.dict(os.environ, {'OMNI_MODEL_PROVIDER':'ollama'}), patch(
            'Backend.agents.exploration_agent.generate_json', return_value={'action':'stop'}
        ) as gemini, patch('urllib.request.urlopen') as local:
            self.assertEqual(request_json('prompt', {}), {'action':'stop'})
            gemini.assert_called_once()
            local.assert_not_called()
