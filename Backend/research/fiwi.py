"""Independent FiWI evaluation on the binary footprint of published RGB heatmaps."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageDraw, ImageStat

from Backend.research.attention import baseline_grid

MD5 = 'afa0e238a37688d9e51620a02e77df78'
MODEL = 'f1566c60a082c9c918a19a8e30a53c332ccb08b9fc8643e439904aac445e3644'
ROOT = '[3]-FiWI/'
PILOT = Path(__file__).resolve().parent / 'mapping_pilot'


def frozen():
    data = (PILOT/'experiment.json').read_bytes()
    declaration = json.loads((PILOT/'declaration.json').read_bytes())
    if sha256(data).hexdigest() != MODEL or declaration['artifact_sha256'] != MODEL:
        raise ValueError('Frozen experiment checksum mismatch')
    model = json.loads(data)
    return model['mass'], baseline_grid(model['size'], center_sigma=model['center_sigma'])


def support(image):
    if image.mode == 'RGB':
        r, g, b = image.split()
        image = ImageChops.lighter(ImageChops.lighter(r, g), b)
    elif image.mode != 'L':
        raise ValueError('Unexpected raster format')
    return image.point(lambda v: 255 if v else 0)


def coverage(image):
    """Occupied fraction in each normalized cell, on the original pixel grid."""
    w, h = image.size
    cells = []
    for j in range(4):
        for i in range(4):
            rect = (i*w//4, j*h//4, (i+1)*w//4, (j+1)*h//4)
            cells.append(ImageStat.Stat(image.crop(rect)).mean[0]/255)
    return cells


def normalize(values):
    total = sum(values)
    return [v/total for v in values] if total else None


def compare(target, prediction):
    if prediction is None:
        return dict(cc=None, intersection=None)
    a = [v-mean(target) for v in target]
    b = [v-mean(prediction) for v in prediction]
    norm = math.sqrt(sum(v*v for v in a)*sum(v*v for v in b))
    return dict(cc=sum(x*y for x,y in zip(a,b))/norm if norm else None,
                intersection=sum(min(x,y) for x,y in zip(target,prediction)))


def group(text, image):
    if text > 2*image:
        return 'text'
    if image > 2*text:
        return 'pictorial'
    return 'mixed' if text+image else 'unknown'


def aggregate(rows):
    scores = {}
    for name in ('mapping','uniform','center','area'):
        scores[name] = {}
        for metric in ('cc','intersection'):
            values = [r['scores'][name][metric] for r in rows if r['scores'][name][metric] is not None]
            scores[name][metric] = dict(n=len(values), mean=mean(values) if values else None)
    return dict(n=len(rows), scores=scores)


def run(archive, out):
    with archive.open('rb') as f:
        if file_digest(f,'md5').hexdigest() != MD5:
            raise ValueError('ZIP differs from the official FiWI file')
        f.seek(0)
        digest = file_digest(f,'sha256').hexdigest()
    model, center = frozen()
    rows, exclusions, sizes = [], {}, Counter()
    canvas = Image.new('RGB',(660,430),'white')
    draw = ImageDraw.Draw(canvas)
    examples = {}
    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        names = [n[len(ROOT):] for n in z.namelist() if n.startswith(ROOT) and not n.endswith('/')]
        stems = sorted(Path(n).stem for n in names if n.startswith('data/'))
        expected = {'Readme.md'}
        image_paths = {key: f'imgmask/{key}_mask.png' if f'imgmask/{key}_mask.png' in names else f'imgmask/{key}.png' for key in stems}
        for key in stems:
            expected.update([f'data/{key}.png', f'label/{key}_pureheat.png', f'label/{key}_heatmap.png',
                             image_paths[key], f'textmask/{key}_mask.png'])
        if sorted(expected) != sorted(names):
            raise ValueError('Unexpected files or incomplete basename join')
        def load(path):
            with z.open(ROOT+path) as f, Image.open(f) as im:
                return im.copy()
        for key in stems:
            screen = load(f'data/{key}.png')
            heat = load(f'label/{key}_pureheat.png')
            sizes[str(screen.size)] += 1
            if screen.size != heat.size:
                exclusions[key] = 'screen_label_size_mismatch'
                continue
            masks = [load(f'textmask/{key}_mask.png'), load(image_paths[key])]
            w,h = screen.size
            if any(abs(m.height - h*m.width/w)>1 for m in masks):
                exclusions[key] = 'mask_aspect_mismatch'
                continue
            obs = normalize(coverage(support(heat)))
            if obs is None:
                exclusions[key] = 'empty_rendered_label'
                continue
            text, image = [coverage(support(m)) for m in masks]
            category = group(mean(text),mean(image))
            area = normalize([a+b for a,b in zip(text,image)])
            predictors = dict(mapping=model, uniform=baseline_grid(4), center=center, area=area)
            rows.append(dict(id=key, group=category, text_fraction=mean(text), image_fraction=mean(image),
                             scores={k:compare(obs,v) for k,v in predictors.items()}))
            if category in ('text','pictorial','mixed') and category not in examples:
                i = ('text','pictorial','mixed').index(category)
                examples[category] = key
                y = i*140
                draw.text((5,y),f'{category}: {key}   |   published pureheat   |   frozen 4x4 prediction',fill='black')
                grid = Image.new('L',(4,4))
                grid.putdata([round(255*v/max(model)) for v in model])
                for col, panel in enumerate((screen,heat,grid.resize(screen.size,Image.Resampling.NEAREST))):
                    panel.thumbnail((210,118))
                    canvas.paste(panel,(5+col*218,y+17))
    report = dict(dataset_doi='10.18419/DARUS-3251', md5=MD5, sha256=digest, model_sha256=MODEL,
                  screenshot_sizes=sizes, file_count=len(names), examples=examples, excluded=exclusions,
                  overall=aggregate(rows), mask_groups={g:aggregate([r for r in rows if r['group']==g])
                  for g in ('text','pictorial','mixed','unknown')}, pages=rows)
    out.mkdir(parents=True, exist_ok=True)
    canvas.save(out/'examples.png')
    (out/'evaluation.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.archive,args.output)['overall'],indent=2))
