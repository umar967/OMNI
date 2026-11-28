"""Offline declaration registry. Registration never grants runtime activation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from .schema import CalibrationArtifact, UniversalPersona


class CalibrationRegistry:
    def __init__(self):
        self._artifacts = {}

    def register(self, declaration):
        artifact = CalibrationArtifact.model_validate(declaration)
        # Use the universal validator for actual parameter-path compatibility.
        UniversalPersona.model_validate({'profile':{'name':'Registry validation'},
                                        'calibration':[artifact.model_dump()]})
        key = (artifact.artifact_id, artifact.artifact_version)
        if key in self._artifacts:
            raise ValueError('Artifact ID/version already registered; register a new version.')
        self._artifacts[key] = artifact.model_dump()
        return self.get(*key)

    def get(self, artifact_id, version='1'):
        key = (artifact_id, version)
        if key not in self._artifacts:
            raise ValueError(f'Calibration artifact not registered: {artifact_id}@{version}')
        return deepcopy(self._artifacts[key])

    def load(self, path, expected_sha256):
        if len(expected_sha256) != 64:
            raise ValueError('A SHA-256 digest is required for local declaration loading.')
        path = Path(path)
        if path.stat().st_size > 1_048_576:
            raise ValueError('Calibration declaration exceeds 1 MiB.')
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != expected_sha256:
            raise ValueError('Calibration declaration checksum mismatch.')
        return self.register(json.loads(content))

    def check(self, artifact):
        registered = self.get(artifact.artifact_id, artifact.artifact_version)
        if registered != artifact.model_dump():
            raise ValueError('Persona calibration declaration differs from registered artifact.')
        return registered
