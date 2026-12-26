"""Offline conformance for the expanded Milestone 3 brief."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from fastapi.testclient import TestClient
from Backend.app.server import app
from Backend.persona_engine.schema import UniversalPersona
from Backend.persona_engine.resolver import resolve_persona
from Backend.persona_engine.registry import CalibrationRegistry
from Backend.persona_engine.form_metadata import form_specification


def artifact(**updates):
    return dict(artifact_id='synthetic-test',dataset='SYNTHETIC TEST ONLY',dataset_version='fixture-1',
        source='test fixture',license='test only',fitting_method='no fitting',data_kind='synthetic',
        parameter_paths=['profile.perception.attention'],**updates)


class FoundationExtensionTests(unittest.TestCase):
    def test_provenance_covers_every_profile_leaf_and_never_activates_declarations(self):
        r=resolve_persona({'profile':{'name':'Visitor'},'calibration':[artifact()]})
        def leaves(value,path='profile'):
            if isinstance(value,dict):
                return set().union(*(leaves(v,path+'.'+k) for k,v in value.items()))
            return {path}
        self.assertEqual(set(r.parameter_provenance),leaves(r.persona.profile.model_dump()))
        record=r.parameter_provenance['profile.perception.attention']
        self.assertEqual(record.status,'provisional')
        self.assertFalse(record.artifact_references[0]['active'])
        self.assertEqual(r.engine.active_calibration_ids,[])
        self.assertEqual(resolve_persona(r.persona).model_dump(),r.model_dump())

    def test_registry_load_duplicate_missing_tampered_and_incompatible(self):
        registry=CalibrationRegistry()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'synthetic.json'
            path.write_text(json.dumps(artifact()))
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError,'checksum'):
                registry.load(path,'0'*64)
            registry.load(path,digest)
            with self.assertRaisesRegex(ValueError,'already registered'):
                registry.load(path,digest)
        config={'profile':{'name':'Visitor'},'calibration':[artifact()]}
        resolve_persona(config,calibration_registry=registry)
        with self.assertRaisesRegex(ValueError,'not registered'):
            resolve_persona(config,calibration_registry=CalibrationRegistry())
        config['calibration'][0]['source']='changed'
        with self.assertRaisesRegex(ValueError,'differs'):
            resolve_persona(config,calibration_registry=registry)
        invalid=artifact()
        invalid['parameter_paths']=['profile.missing']
        with self.assertRaises(ValueError): registry.register(invalid)
        result=registry.get('synthetic-test')
        result['source']='mutated'
        self.assertEqual(registry.get('synthetic-test')['source'],'test fixture')

    def test_extended_requests_are_explicitly_unsupported(self):
        r=resolve_persona({'profile':{'name':'Visitor','environment':{'zoom':2,'network':'slow'},
            'accessibility':{'text_scale':2,'motor_requirements':['large_targets'],
                             'assistive_technology':['magnifier']}}})
        self.assertEqual(len(r.unsupported_capabilities),5)
        with self.assertRaises(ValueError): r.require_supported()
        self.assertEqual(r.parameter_provenance['profile.environment.zoom'].status,'unsupported')

    def test_form_schema_and_metadata_share_all_dimensions(self):
        spec=form_specification()
        self.assertEqual(spec['schema'],UniversalPersona.model_json_schema())
        self.assertEqual(set(spec['field_metadata']),set(resolve_persona({'profile':{'name':'Visitor'}}).parameter_provenance))
        from Backend.tests.test_accounts import engineer_session
        engineer_session(self)
        response=TestClient(app).get('/api/personas/form-spec')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.json()['compatibility']['calibration_activation'])

    def test_identity_origin_and_credentials_cannot_change_engine_parameters(self):
        a={'profile':{'name':'Built in'},'provenance':{'origin':'built_in'}}
        b=deepcopy(a);b['profile']['name']='Custom';b['provenance']['origin']='custom'
        self.assertEqual(resolve_persona(a).engine,resolve_persona(b).engine)
        for data in ({**a,'api_key':'secret'},{'profile':{**a['profile'],'provider_credentials':{'key':'secret'}}}):
            with self.assertRaises(ValueError): resolve_persona(data)

    def test_recovery_conflicts_and_new_presets(self):
        with self.assertRaisesRegex(ValueError,'retry_limit'):
            resolve_persona({'profile':{'name':'Visitor','recovery':{'retry_limit':3,'recovery_budget':1}}})
        root=Path(__file__).parents[1]/'personas'
        for name in ('mobile_user','keyboard_only_user','low_vision_user'):
            r=resolve_persona(json.loads((root/(name+'.json')).read_text()))
            self.assertTrue(r.unsupported_capabilities)
            with self.assertRaises(ValueError): r.require_supported()
        resolve_persona(json.loads((root/'low_tech_user.json').read_text())).require_supported()

