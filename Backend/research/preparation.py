"""Offline, manifest-driven preparation of reviewed local sample shards."""
import csv
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, HttpUrl, TypeAdapter, model_validator

from Backend.persona_engine.schema import CalibrationArtifact, Contract, ShortText, Text

Digest = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]
Positive = Annotated[float, Field(gt=0)]
Role = Literal['fit', 'validation', 'test']
MAX_SHARD = 32 * 1024 * 1024


class Presentation(Contract):
    screen_width: Positive
    screen_height: Positive
    image_width: Positive
    image_height: Positive
    left: float
    top: float
    displayed_width: Positive
    displayed_height: Positive
    evidence: Text

    @model_validator(mode='after')
    def fits_screen(self):
        if (self.left < 0 or self.top < 0 or
                self.left + self.displayed_width > self.screen_width or
                self.top + self.displayed_height > self.screen_height):
            raise ValueError('Only fully displayed stimuli are supported')
        return self

    def transform(self, x, y):
        if not (0 <= x < 1 and 0 <= y < 1):
            raise ValueError('outside_screen')
        u = (x * self.screen_width - self.left) / self.displayed_width
        v = (y * self.screen_height - self.top) / self.displayed_height
        if not (0 <= u < 1 and 0 <= v < 1):
            raise ValueError('outside_stimulus')
        return dict(u=u, v=v, image_x=u*self.image_width, image_y=v*self.image_height)


class Membership(Contract):
    source_split: Literal['train', 'test', 'test_task', 'test_website', 'test_domain', 'unassigned']
    role: Role
    group: Text  # reviewed duplicate/template family or demonstration group

    @model_validator(mode='after')
    def protect_holdout(self):
        if self.source_split != 'unassigned' and self.source_split.startswith('test') != (self.role == 'test'):
            raise ValueError('Official test membership must be preserved')
        return self


class Shard(Contract):
    path: Text
    sha256: Digest
    members: dict[Text, Membership] = Field(min_length=1)


class Columns(Contract):
    stimulus: Text
    x: Text
    y: Text
    valid: Text
    event_id: Text | None = None
    duration_seconds: Text | None = None


class GazeShard(Shard):
    adapter: Literal['ueyes-v1']
    participant: ShortText
    block: ShortText
    metadata_sha256: Digest | None = None
    image_sha256: dict[Text, Digest] = Field(default_factory=dict)
    categories: dict[Text, Text] = Field(default_factory=dict)
    columns: Columns
    presentation: dict[Text, Presentation]
    unit: Literal['gaze_sample', 'fixation_event']

    @model_validator(mode='after')
    def check_mapping(self):
        if set(self.members) != set(self.presentation):
            raise ValueError('Every stimulus requires explicit presentation geometry')
        names = list(self.columns.model_dump(exclude_none=True).values())
        if len(set(names)) != len(names):
            raise ValueError('Ambiguous column mapping')
        if self.unit == 'fixation_event' and not self.columns.event_id:
            raise ValueError('Fixation events require a reviewed unique event ID')
        if self.unit == 'gaze_sample' and self.columns.duration_seconds:
            raise ValueError('Streaming samples cannot supply event duration weights')
        return self


class ActionShard(Shard):
    adapter: Literal['mind2web-v1']


class MappingShard(Shard):
    adapter: Literal['mapping-v1']
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    screenshots: list[Text]


class Manifest(Contract):
    version: Literal['preparation-1']
    dataset: Literal['UEyes', 'Mind2Web', 'Mapping User Attention']
    dataset_version: ShortText
    source: HttpUrl
    license: Text
    data_kind: Literal['human', 'synthetic']
    provenance: Text
    shards: list[Annotated[GazeShard | ActionShard | MappingShard, Field(discriminator='adapter')]] = Field(min_length=1)

    @model_validator(mode='after')
    def isolate(self):
        groups, identities, hashes, sessions = {}, {}, set(), set()
        image_roles = {}
        for shard in self.shards:
            expected = {'UEyes': GazeShard, 'Mind2Web': ActionShard, 'Mapping User Attention': MappingShard}
            if not isinstance(shard, expected[self.dataset]):
                raise ValueError('Dataset and adapter disagree')
            if shard.sha256 in hashes:
                raise ValueError('Duplicate shard content')
            if len({m.role for m in shard.members.values()}) != 1:
                raise ValueError('Partition mixed-role files before intake')
            hashes.add(shard.sha256)
            if isinstance(shard, GazeShard) and self.data_kind == 'human':
                keys = set(shard.members)
                if (not shard.metadata_sha256 or set(shard.image_sha256) != keys or
                        set(shard.categories) != keys):
                    raise ValueError('Human intake requires reviewed image and metadata hashes and categories')
            for key, member in shard.members.items():
                if (member.source_split == 'unassigned') != isinstance(shard, MappingShard):
                    raise ValueError('Preserve official membership for datasets with published splits')
                if isinstance(shard, GazeShard) and key in shard.image_sha256:
                    digest = shard.image_sha256[key]
                    if image_roles.setdefault(digest, member.role) != member.role:
                        raise ValueError('Identical image crosses split')
                if member != identities.setdefault(key, member):
                    raise ValueError('Conflicting membership')
                if groups.setdefault(member.group, member.role) != member.role:
                    raise ValueError('Group crosses split')
                session = (key, shard.participant, shard.block) if isinstance(shard, GazeShard) else (key,)
                if session in sessions:
                    raise ValueError('Repeated participant/block/stimulus or task')
                sessions.add(session)
        return self


def _gaze(shard, data, role, counts):
    reader = csv.DictReader(io.StringIO(data, newline=''), strict=True)
    names = reader.fieldnames or []
    cols = shard.columns
    if len(names) != len(set(names)) or set(cols.model_dump(exclude_none=True).values()) - set(names):
        raise ValueError('Missing or ambiguous CSV headers')
    seen = set()
    observed = set()
    for row in reader:
        key = row[cols.stimulus]
        if key not in shard.members:
            raise ValueError('Unmapped stimulus')
        observed.add(key)
        if shard.members[key].role != role:
            continue
        counts['input'] += 1
        if None in row or None in row.values():
            counts['malformed'] += 1
            continue
        if row[cols.valid] != '1':
            counts['invalid_flag' if row[cols.valid] == '0' else 'unknown_validity'] += 1
            continue
        try:
            x, y = float(row[cols.x]), float(row[cols.y])
            duration = float(row[cols.duration_seconds]) if cols.duration_seconds else None
            if not all(map(math.isfinite, (x, y))) or (duration is not None and
                                                      (not math.isfinite(duration) or duration < 0)):
                raise ValueError()
        except ValueError:
            counts['missing_or_invalid_number'] += 1
            continue
        try:
            point = shard.presentation[key].transform(x, y)
        except ValueError as exc:
            counts[str(exc)] += 1
            continue
        event = row[cols.event_id].strip() if cols.event_id else None
        if shard.unit == 'fixation_event':
            if not event or (key, event) in seen:
                raise ValueError('Missing or repeated fixation ID; audit event aggregation')
            seen.add((key, event))
        yield dict(stimulus=key, participant=shard.participant, block=shard.block,
                   category=shard.categories.get(key), unit=shard.unit, event_id=event,
                   duration_seconds=duration, **point)
    if observed != set(shard.members):
        raise ValueError('Declared stimuli missing from shard')


class Projection(Contract, extra='ignore'):
    """Only parse documented fields needed for offline grounding."""


class Candidate(Projection):
    backend_node_id: Text
    tag: str | None = None
    attributes: str | dict | None = None


class Operation(Projection):
    op: Literal['CLICK', 'TYPE', 'SELECT']


class Action(Projection):
    action_uid: Text
    operation: Operation
    pos_candidates: list[Candidate]
    neg_candidates: list[Candidate] = Field(default_factory=list)
    cleaned_html: str | None = None
    raw_html: str | None = None


class Task(Projection):
    annotation_id: Text
    actions: list[Action]
    confirmed_task: str | None = None
    website: str | None = None
    domain: str | None = None


def grounding_context(action, description, previous_op):
    """Keep supervision separate from pre-action context. Never expose current action_repr."""
    return dict(description=description, previous_operation=previous_op, visual_visibility=None,
                cleaned_html=action.get('cleaned_html'), operation=action['operation']['op'],
                positives=action['pos_candidates'], negatives=action.get('neg_candidates', []))


def _actions(shard, data, role, counts):
    visited = set()
    for task in TypeAdapter(list[Task]).validate_json(data):
        key = task.annotation_id
        if key not in shard.members or key in visited:
            raise ValueError('Unexpected or repeated task')
        visited.add(key)
        if shard.members[key].role != role:
            continue
        steps = set()
        previous = None
        for action in task.actions:
            if action.action_uid in steps:
                raise ValueError('Repeated action UID')
            steps.add(action.action_uid)
            counts['input'] += 1
            targets = sorted({p.backend_node_id for p in action.pos_candidates})
            if not targets:
                counts['missing_target'] += 1
            yield dict(task=key, action=action.action_uid, operation=action.operation.op,
                       positive_target_ids=targets, website=task.website, domain=task.domain,
                       grounding=grounding_context(action.model_dump(), task.confirmed_task, previous))
            previous = action.operation.op
    if visited != set(shard.members):
        raise ValueError('Declared tasks missing from shard')


def prepare(manifest, root, *, role: Role, data_kind):
    """One data kind and one split per result. Small, already extracted files only."""
    spec = Manifest.model_validate(manifest)
    if role not in ('fit', 'validation', 'test') or spec.data_kind != data_kind:
        raise ValueError('Requested split or provenance class mismatch')
    root = Path(root).resolve(strict=True)
    rows, counts = [], Counter()
    for shard in sorted(spec.shards, key=lambda item: item.path):
        if not any(member.role == role for member in shard.members.values()):
            continue
        path = (root / shard.path).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > MAX_SHARD:
            raise ValueError('Expected a bounded file under the dataset directory')
        with path.open('rb') as stream:
            data = stream.read(MAX_SHARD + 1)
        if len(data) > MAX_SHARD or hashlib.sha256(data).hexdigest() != shard.sha256:
            raise ValueError('Shard size or SHA-256 mismatch')
        if isinstance(shard, MappingShard):
            from .mapping import mapping_rows
            adapter = mapping_rows
        else:
            adapter = _gaze if isinstance(shard, GazeShard) else _actions
        rows.extend(adapter(shard, data.decode('utf-8-sig'), role, counts))
    counts['retained'] = len(rows)
    canonical = json.dumps(spec.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    declaration = CalibrationArtifact(
        artifact_id=f'prepared-{digest[:16]}-{role}', dataset=spec.dataset,
        dataset_version=spec.dataset_version, source=str(spec.source), license=spec.license,
        fitting_method='Preparation only', data_kind=data_kind, sample_counts=dict(counts),
        preprocessing=[spec.version, f'manifest-sha256={digest}', f'role={role}'],
        parameter_paths=['profile.perception.attention' if spec.dataset != 'Mind2Web'
                         else 'profile.navigation.preferred_actions'], limitations=[spec.provenance, 'Unfitted; inactive'])
    return dict(declaration=declaration.model_dump(), manifest_sha256=digest, role=role, rows=rows)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('role', choices=['fit', 'validation', 'test'])
    parser.add_argument('data_kind', choices=['human', 'synthetic'])
    args = parser.parse_args()
    spec = json.loads(args.manifest.read_text(encoding='utf-8'))
    print(json.dumps(prepare(spec, args.manifest.parent, role=args.role, data_kind=args.data_kind),
                     sort_keys=True, allow_nan=False))
