"""Offline geometry features and evaluation functions. All baselines are unfitted."""
import math


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def element_features(control, viewport):
    """CSS viewport-relative geometry; intersection ignores occlusion and ancestor clipping."""
    box = control.get('bounding_box') or {}
    missing = []
    for obj, keys, label in [(box, ('x', 'y', 'width', 'height'), 'box'),
                             (viewport or {}, ('width', 'height'), 'viewport')]:
        for key in keys:
            value = obj.get(key)
            if not _number(value) or (key in ('width', 'height') and value <= 0):
                missing.append(f'{label}.{key}')
    result = dict(id=control.get('id'), viewport=viewport, bounding_box=box, missing=missing,
                  center=None, visible_area_css2=None, viewport_share=None, visible_fraction=None,
                  occlusion=None, visual_salience=None)
    if missing:
        return result
    x, y, w, h = (box[k] for k in ('x', 'y', 'width', 'height'))
    vw, vh = viewport['width'], viewport['height']
    width = max(0, min(x+w, vw) - max(0, x))
    height = max(0, min(y+h, vh) - max(0, y))
    area = width * height
    result.update(center=((x+w/2)/vw, (y+h/2)/vh), visible_area_css2=area,
                  viewport_share=area/(vw*vh), visible_fraction=area/(w*h))
    return result


def baseline_grid(size, *, center_sigma=None):
    """Square grid, row-major probability masses on equal-area screenshot bins."""
    if type(size) is not int or not 1 <= size <= 256:
        raise ValueError('Expected grid size in [1, 256]')
    if center_sigma is not None and (not _number(center_sigma) or center_sigma <= 0):
        raise ValueError('Expected positive center width')
    weights = []
    for y in range(size):
        for x in range(size):
            radius = math.hypot((x+.5)/size-.5, (y+.5)/size-.5)
            weights.append(1 if center_sigma is None else math.exp(-.5*(radius/center_sigma)**2))
    total = sum(weights)
    if not total:
        raise ValueError('Center width too small for this grid')
    return [w/total for w in weights]


def spatial_gain(masses, fixation_rows):
    """Macro mean bits over uniform, first by participant/stimulus and then stimulus."""
    size = math.isqrt(len(masses))
    if not size or size**2 != len(masses) or not all(_number(m) and m > 0 for m in masses):
        raise ValueError('Expected square, positive, finite bin masses')
    if not math.isclose(sum(masses), 1):
        raise ValueError('Expected normalized bin masses')
    pairs = {}
    for row in fixation_rows:
        x, y = row['u'], row['v']
        if row['unit'] != 'fixation_event' or not (0 <= x < 1 and 0 <= y < 1):
            raise ValueError('Expected valid normalized fixation events')
        mass = masses[int(y*size)*size + int(x*size)]
        pairs.setdefault((row['stimulus'], row['participant']), []).append(math.log2(mass*len(masses)))
    images = {}
    for (image, _), values in pairs.items():
        images.setdefault(image, []).append(sum(values)/len(values))
    return dict(stimuli=len(images), participant_stimuli=len(pairs),
                bits_over_uniform=(sum(sum(v)/len(v) for v in images.values())/len(images)
                                   if images else None))


def rank_controls(features, method):
    """Rank eligible boxes by clipped area or distance from viewport top-left."""
    if method not in ('area', 'top_left'):
        raise ValueError('Unknown ranking baseline')
    eligible = [f for f in features if f['visible_area_css2'] and not f['missing']]
    def key(f):
        return -f['viewport_share'] if method == 'area' else math.hypot(*f['center'])
    return [f['id'] for f in sorted(eligible, key=key)]
