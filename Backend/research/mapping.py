"""Offline experiment on Zenodo 8009445 v1.0.0. No runtime activation."""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image, ImageDraw

from Backend.persona_engine.registry import CalibrationRegistry
from .attention import baseline_grid
from .preparation import prepare

SOURCE = 'https://zenodo.org/records/8009445'
MD5 = 'b60a7247ad2deace286849cec9a71999'
FIT = ('S1', 'S2', 'S3')
TEST = ('S4', 'S5')
SIZE = 4
UNIFORM_MIX = .2
CENTER_SIGMA = .25


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key {key}')
        result[key] = value
    return result


def scenario(name):
    match = re.fullmatch(r'(S[1-5])_screenshot_[0-9]+\.jpeg', name)
    if not match:
        raise ValueError(f'Unknown stimulus name {name}')
    return match[1]


def mapping_rows(shard, data, role, counts):
    groups = json.loads(data, object_pairs_hook=unique)
    if groups.keys() != shard.members.keys():
        raise ValueError('Fixation keys differ from declared membership')
    for key, group in groups.items():
        member = shard.members[key]
        if member.group != scenario(key) or member.role != role:
            raise ValueError('Scenario split mismatch')
        for point, record in group['fixation_points'].items():
            counts['input'] += 1
            try:
                x, y = map(float, point.split('#'))
                duration, start, end = (float(record[k]) for k in ('duration','ms_start','ms_end'))
                if not all(map(math.isfinite, (x,y,duration,start,end))):
                    raise ValueError()
            except (TypeError, ValueError, KeyError):
                counts['invalid_fields'] += 1
                continue
            if not (0 <= x < shard.width and 0 <= y < shard.height):
                counts['outside_frame'] += 1
                continue
            if duration <= 0 or not math.isclose(duration, end-start, abs_tol=1e-5):
                counts['invalid_duration'] += 1
                continue
            yield dict(scenario=member.group, source_key=key, exact_image=key in shard.screenshots,
                       u=x/shard.width, v=y/shard.height, duration_ms=duration)


def duration_map(rows):
    mass = [0.] * SIZE**2
    for row in rows:
        index = int(row['v']*SIZE)*SIZE + int(row['u']*SIZE)
        mass[index] += row['duration_ms']
    total = sum(mass)
    if total <= 0:
        raise ValueError('Empty scenario')
    return [weight/total for weight in mass]


def fit(maps):
    if set(maps) != set(FIT):
        raise ValueError('Expected only designated training scenarios')
    return [(1-UNIFORM_MIX)*sum(values)/len(FIT) + UNIFORM_MIX/SIZE**2
            for values in zip(*(maps[key] for key in FIT))]


def score(observed, predicted):
    return sum(weight*math.log2(prob*SIZE**2) for weight, prob in zip(observed, predicted))


def check_overlay(archive, rows):
    """Descriptive alignment check on exact joins only, after scoring."""
    checks = Counter()
    with ZipFile(archive) as z:
        for key in sorted({r['source_key'] for r in rows if r['exact_image']}):
            path = 'output/post-filter/attention_maps/' + key
            with Image.open(io.BytesIO(z.read(path))) as image:
                width, height = image.size
                for row in rows:
                    if row['source_key'] == key:
                        red, green, blue = image.getpixel((round(row['u']*width), round(row['v']*height)))
                        checks['checked'] += 1
                        checks['red_dominant'] += red - max(green, blue) >= 64
    return dict(checks)


def heatmaps(maps, target):
    """Use shared linear color scale for all panels; label duration share per cell."""
    labels = list(maps)
    peak = max(max(values) for values in maps.values())
    image = Image.new('RGB', (3*220, 2*160+40), 'white')
    draw = ImageDraw.Draw(image)
    for index, name in enumerate(labels):
        left, top = index%3*220+10, index//3*160+22
        draw.text((left,top-17), name, fill='black')
        for i, value in enumerate(maps[name]):
            x, y = left+(i%SIZE)*48, top+(i//SIZE)*30
            depth = round(240*value/peak)
            draw.rectangle((x,y,x+46,y+28), fill=(250-depth,250-depth,250-depth//2))
            draw.text((x+3,y+8), f'{100*value:.0f}%', fill='white' if depth>140 else 'black')
    draw.text((10,320), 'Cell labels: duration share (rounded). Top-left origin; common linear scale.', fill='black')
    image.save(target)


def run(archive, output, extracted=None):
    if archive.stat().st_size != 24548918:
        raise ValueError('Unexpected archive length')
    payload = archive.read_bytes()
    if hashlib.md5(payload).hexdigest() != MD5:
        raise ValueError('Official MD5 mismatch')
    sha = hashlib.sha256(payload).hexdigest()
    dims = defaultdict(set)
    files = defaultdict(list)
    with ZipFile(io.BytesIO(payload)) as z:
        if z.testzip() is not None:
            raise ValueError('Invalid archive CRC')
        members = [m.filename for m in z.infolist() if not m.is_dir()]
        if extracted:
            for name in members:
                if (extracted/name).read_bytes() != z.read(name):
                    raise ValueError(f'Local member mismatch: {name}')
        for name in members:
            if name.startswith('input/screenshots/'):
                key = Path(name).name
                with Image.open(io.BytesIO(z.read(name))) as image:
                    dims[scenario(key)].add(image.size)
                files[scenario(key)].append(key)
        raw = json.loads(z.read('input/fixation.json'), object_pairs_hook=unique, parse_constant=lambda _: None)
    partitions = defaultdict(dict)
    for key, group in raw.items():
        partitions[scenario(key)][key] = group
    spec = dict(version='preparation-1', dataset='Mapping User Attention', dataset_version='1.0.0',
                data_kind='human', source=SOURCE, license='CC BY 4.0', shards=[],
                provenance=f'Archive SHA-256 {sha}; source provides gaze without viewer identifiers.')
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for group in FIT+TEST:
            if len(dims[group]) != 1 or not partitions[group]:
                raise ValueError('Missing gaze or ambiguous scenario resolution')
            width,height = next(iter(dims[group]))
            data = encoded(partitions[group])
            path = group+'.json'
            (root/path).write_bytes(data)
            member = dict(group=group, role='fit' if group in FIT else 'test', source_split='unassigned')
            spec['shards'].append(dict(adapter='mapping-v1', path=path, sha256=hashlib.sha256(data).hexdigest(),
                                       width=width, height=height, members=dict.fromkeys(partitions[group], member),
                                       screenshots=sorted(files[group])))
        train = prepare(spec, root, role='fit', data_kind='human')
        def by_scenario(rows, groups):
            return {g:duration_map([row for row in rows if row['scenario']==g]) for g in groups}
        maps = by_scenario(train['rows'], FIT)
        model = fit(maps)
        heldout = prepare(spec, root, role='test', data_kind='human')
    maps.update(by_scenario(heldout['rows'], TEST))
    candidates = dict(fitted=model, uniform=baseline_grid(SIZE),
                      center=baseline_grid(SIZE, center_sigma=CENTER_SIGMA))
    scores = {g:{k:score(maps[g], v) for k,v in candidates.items()} for g in TEST}
    macro = {k:sum(scores[g][k] for g in TEST)/len(TEST) for k in candidates}
    rows = train['rows'] + heldout['rows']
    report = dict(archive_sha256=sha, official_md5=MD5, files=len(members),
                  exact_overlay_check=check_overlay(io.BytesIO(payload), rows),
                  directory_inventory=dict(Counter(str(Path(n).parent.as_posix()) for n in members)),
                  spec=spec, manifest_sha256=train['manifest_sha256'], fit=FIT, test=TEST,
                  retained=dict(Counter(r['scenario'] for r in rows)),
                  duration_ms={g:sum(r['duration_ms'] for r in rows if r['scenario']==g) for g in maps},
                  exact_image_rows=sum(r['exact_image'] for r in rows),
                  counts={x['role']:x['declaration']['sample_counts'] for x in [train,heldout]},
                  size=SIZE, uniform_mix=UNIFORM_MIX, center_sigma=CENTER_SIGMA,
                  mass=model, scenario_duration_maps=maps, bits_over_uniform=scores, macro=macro)
    output.mkdir(parents=True, exist_ok=True)
    content = encoded(report)
    (output/'experiment.json').write_bytes(content)
    decl = dict(train['declaration'], artifact_id='mapping-attention-pilot', fit_split=','.join(FIT),
                artifact_sha256=hashlib.sha256(content).hexdigest(),
                fitting_method='Equal-scenario 4x4 duration histogram with 20% uniform mixture',
                sample_counts=dict(fit=len(train['rows']),test=len(heldout['rows'])),
                evaluation=dict(split=','.join(TEST), metrics=macro, report_source='experiment.json',
                                leakage_controls='Fixed scenario partition and parameters; no derived maps used in fitting.'),
                limitations=['Small scenario holdout; viewer identities unavailable.',
                             'Only exact filename matches support screenshot-specific analysis.'])
    declaration = encoded(decl)
    path = output/'declaration.json'
    path.write_bytes(declaration)
    CalibrationRegistry().load(path, hashlib.sha256(declaration).hexdigest())
    heatmaps(dict(maps, fitted=model), output/'duration-maps.png')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--extracted', type=Path)
    args = parser.parse_args()
    print(run(args.archive, args.output, args.extracted)['macro'])
