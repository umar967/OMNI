"""Offline operation-conditioned ranking of supplied candidates on human demonstrations."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from Backend.persona_engine.registry import CalibrationRegistry
from .mind2web_stream import events
from .preparation import grounding_context

TRAIN = '3e8a77b835517a3b88d59d0afb3412448b3bbf7f6791db796459268f73106bdf'
TEST = '8f5fbe72afab942fe97cdf7fb397e179885d89b5c16862288e9a14bc6d41ca89'
METHODS = ('uniform','role','text','dom','fitted')
SLOTS = ('op_tag','op_role','op_type','name_overlap','dom_overlap','context_overlap',
         'parent','previous_op_tag','has_label','in_dom')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def save(path, value):
    path.write_bytes((json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


@lru_cache(maxsize=16384)
def words(text):
    return frozenset(re.findall(r'\w+',text.lower())) - {'a','the','to','and','in','of','on','for','is'}


def overlap(task, text):
    return min(3,len(task & words(text[:512])))


def dom_context(html):
    """Index bounded descendant text and immediate parent by snapshot-local ID."""
    try:
        root = ET.fromstring(html or '')
    except ET.ParseError:
        return {}
    index = {}
    stack = [(root,'?', '')]
    while stack:
        node,parent,label = stack.pop()
        children = list(node)
        direct = ' '.join([node.text or '']+[c.text or '' for c in children if c.tag=='text']).strip()[:256]
        text = direct or ' '.join(t.strip() for t in list_text(node,6))[:256]
        key = node.get('backend_node_id')
        if key:
            index[key]=(text,parent,label)
        stack.extend((c,node.tag,direct) for c in children)
    return index


def list_text(node, n):
    from itertools import islice
    return islice((s for s in node.itertext() if s.strip()),n)


def project(context):
    index = dom_context(context['cleaned_html'])
    task = words(context['description'])
    op = context['operation']
    positives = {str(p['backend_node_id']) for p in context['positives']}
    features = {}
    for entry in context['positives'] + context['negatives']:
        key = str(entry['backend_node_id'])
        if key in features:
            continue
        attrs = entry.get('attributes') or {}
        if isinstance(attrs,str):
            attrs = json.loads(attrs)
        tag = entry.get('tag') or '?'
        role = attrs.get('role') or '?'
        kind = attrs.get('type') or '?'
        label = ' '.join(str(attrs.get(k) or '') for k in
                         ('aria_label','aria-label','alt','title','placeholder')).strip()
        text,parent,context_text = index.get(key,('','?',''))
        features[key] = (op+'/'+tag,op+'/'+role,op+'/'+kind,overlap(task,label),
                         overlap(task,text),overlap(task,context_text),parent,
                         (context['previous_operation'] or 'START')+'/'+tag,bool(label),key in index)
    return features, positives


class Ranker:
    """Categorical naive Bayes log likelihood ratios with unit mass per action/class."""
    def __init__(self):
        self.counts = [[Counter(),Counter()] for _ in SLOTS]
        self.weights = None

    def update(self, candidates, positives):
        if self.weights is not None:
            raise ValueError('Model is frozen')
        negatives = len(candidates)-len(positives)
        if not negatives or not positives:
            return
        for key, row in candidates.items():
            hit = key in positives
            weight = 1/(len(positives) if hit else negatives)
            for pair,value in zip(self.counts,row):
                pair[hit][value] += weight

    def freeze(self):
        self.weights = []
        for neg,pos in self.counts:
            keys = neg.keys() | pos.keys()
            n,p = sum(neg.values())+len(keys)+1,sum(pos.values())+len(keys)+1
            self.weights.append({key:math.log((pos[key]+1)*n/((neg[key]+1)*p)) for key in keys})

    @classmethod
    def load(cls, path, expected_sha256):
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != expected_sha256:
            raise ValueError('Grounding model checksum mismatch')
        model = json.loads(payload)
        if (model['version'] != 'grounding-1' or tuple(model['features']) != SLOTS or
                len(model['weights']) != len(SLOTS)):
            raise ValueError('Incompatible feature schema')
        ranker = cls()
        ranker.weights = [dict(entries) for entries in model['weights']]
        return ranker

    def scores(self,row):
        tag,role = (v.split('/',1)[1] for v in row[:2])
        op = row[0].split('/',1)[0]
        eligible = {'TYPE':{'input','textarea','textbox','combobox'},'SELECT':{'select','combobox','option'},
                    'CLICK':{'button','a','link','input','checkbox','tab','option','menuitem'}}
        role_score = int(tag in eligible[op] or role in eligible[op])
        return (0,role_score,max(row[3:5]),(role_score,int(row[8]),int(row[9]),row[5]),
                sum(table.get(v,0.) for table,v in zip(self.weights,row)))


def hits(scores, positives, k):
    """Probability that a random ordering within the cutoff tie contains a positive."""
    if not positives:
        return 0.
    best = max(scores[i] for i in positives)
    ahead = sum(v>best for v in scores)
    slots = k-ahead
    if slots <= 0:
        return 0.
    tied = scores.count(best)
    good = sum(scores[i]==best for i in positives)
    miss = 1.
    for j in range(min(slots,tied)):
        miss *= max(0,tied-good-j)/(tied-j)
    return 1-miss


def new_stats():
    return dict(counts=Counter(),ops=Counter(),websites=set(),domains=set(),
                sums={m:Counter() for m in METHODS},by_domain={})


def finish(stats):
    c=stats['counts']
    metrics={}
    for name,sums in stats['sums'].items():
        metrics[name]={key:sums[key]/c[den] if c[den] else None for key,den in
                        [('top1','actions'),('top5','actions'),('sequence','tasks')]}
        metrics[name]['resolvable_top1']=sums['top1']/c['resolvable'] if c['resolvable'] else None
    return dict(counts=c,operations=stats['ops'],websites=sorted(stats['websites']),domains=sorted(stats['domains']),
                metrics=metrics,per_domain={d:finish(s) for d,s in stats['by_domain'].items()})


def process(stream, role, ranker, validation, stats, owners, operations):
    current = None
    for meta, action, previous in events(stream):
        website,domain,uid = (meta[k] for k in ('website','domain','annotation_id'))
        if role in ('fit','validation') and ((website in validation) != (role=='validation')):
            continue
        if current is None:
            if uid in owners:
                raise ValueError('Repeated task or split leakage')
            owners[uid]=role
            current=uid
            sequence=dict.fromkeys(METHODS,1.)
        if domain not in stats['by_domain']:
            stats['by_domain'][domain]=new_stats()
        buckets=[stats,stats['by_domain'][domain]]
        if action is None:
            for s in buckets:
                s['counts']['tasks']+=1
                s['websites'].add(website)
                s['domains'].add(domain)
                for m in METHODS:
                    s['sums'][m]['sequence']+=sequence[m]
            current=None
            continue
        ctx=grounding_context(action,meta['confirmed_task'],previous)
        features,pos=project(ctx)
        op=ctx['operation']
        op_context=previous or 'START'
        counts=dict(actions=1, resolvable=int(bool(pos)),missing_positive=int(not pos),
                    positive_entries=len(ctx['positives']),negative_entries=len(ctx['negatives']),
                    unique_candidates=len(features),candidates_missing_dom=sum(not f[-1] for f in features.values()),
                    actions_with_raw_html=int(bool(action.get('raw_html'))),
                    actions_with_cleaned_html=int(bool(ctx['cleaned_html'])),
                    positive_missing_dom=sum(not features[k][-1] for k in pos))
        for s in buckets:
            s['counts'].update(counts)
            s['ops'][op]+=1
        if role=='fit':
            ranker.update(features,pos)
            operations[op_context][op]+=1
            continue
        pred=max(('CLICK','SELECT','TYPE'),key=lambda k:operations.get(op_context,{}).get(k,0))
        for s in buckets:
            s['counts']['correct_operation']+=int(pred==op)
        keys=list(features)
        indexes=[i for i,key in enumerate(keys) if key in pos]
        ranks=list(zip(*(ranker.scores(features[k]) for k in keys))) if keys else [()]*len(METHODS)
        for method,scores in zip(METHODS,ranks):
            one,five=hits(scores,indexes,1),hits(scores,indexes,5)
            sequence[method]*=one
            for s in buckets:
                s['sums'][method].update(top1=one,top5=five)


@contextmanager
def member_stream(archive,name):
    # bsdtar validates the ZIP CRC and decrypts without writing the plaintext split.
    with subprocess.Popen(['tar','--passphrase','mind2web','-xOf',str(archive),name],
                          stdout=subprocess.PIPE) as proc:
        try:
            yield proc.stdout
        finally:
            proc.stdout.close()
        if proc.wait():
            raise ValueError(f'Archive reader failed for {name}')


def run(train, archive, output):
    hashes = {p.name:digest(p) for p in (train,archive)}
    if hashes[train.name]!=TRAIN or hashes[archive.name]!=TEST:
        raise ValueError('Input checksum mismatch')
    with train.open('rb') as f:
        sites={meta['website'] for meta,act,_ in events(f) if act is None}
    validation=set(sorted(sites,key=lambda s:hashlib.sha256(s.encode()).digest())[::5])
    ranker=Ranker()
    owners={}
    operations=defaultdict(Counter)
    results={}
    for role in ('fit','validation'):
        stats=new_stats()
        with train.open('rb') as f:
            process(f,role,ranker,validation,stats,owners,operations)
        if role=='fit':
            ranker.freeze()
        results[role]=finish(stats)
        print(role,stats['counts'],flush=True)
    with ZipFile(archive) as z:
        members=z.infolist()
    inventory=[]
    for split in ('test_task','test_website','test_domain'):
        stats=new_stats()
        for m in members:
            if not re.fullmatch(fr'{split}/{split}_\d+\.json',m.filename):
                continue
            print(m.filename,flush=True)
            with member_stream(archive,m.filename) as f:
                process(f,split,ranker,validation,stats,owners,operations)
            inventory.append(dict(name=m.filename,crc32=f'{m.CRC:08x}',bytes=m.file_size))
        results[split]=finish(stats)
    if len(inventory)!=len(members):
        raise ValueError('Unrecognized test member')
    output.mkdir(parents=True,exist_ok=True)
    model=dict(version='grounding-1',features=SLOTS,weights=[
        [[key,value] for key,value in sorted(table.items())] for table in ranker.weights],
        operation_transitions=operations)
    save(output/'model.json',model)
    # Training metrics were never evaluated; retain only training inventory.
    for s in [results['fit'],*results['fit']['per_domain'].values()]:
        s.pop('metrics')
    save(output/'evaluation.json',dict(splits=results,input_sha256=hashes,members=inventory,
                                       dataset_doi=None,paper_doi='10.48550/arXiv.2306.06070'))
    metrics={k:v['metrics']['fitted']['top1'] for k,v in results.items() if k!='fit'}
    decl=dict(artifact_id='mind2web-grounding-pilot',dataset='Mind2Web',dataset_version='original / SHA-256 pinned',
              source='https://huggingface.co/datasets/osunlp/Mind2Web',license='CC BY 4.0',data_kind='human',
              status='provisional',parameter_paths=['profile.navigation.preferred_actions'],
              fitting_method='Operation-conditioned categorical naive Bayes, add-one smoothing',
              artifact_sha256=digest(output/'model.json'),fit_split='train_2 / fit websites',
              evaluation=dict(split='validation and official test_task/test_website/test_domain',
                              metrics=metrics,report_source='evaluation.json',
                              leakage_controls='Website-grouped validation; all weights frozen before validation and test.'),
              preprocessing=['grounding-1',*hashes.values()],sample_counts={k:s['counts']['actions'] for k,s in results.items()},
              limitations=['Offline candidate relevance given the demonstrated operation; no persona inference.'])
    path=output/'declaration.json'
    save(path,decl)
    CalibrationRegistry().load(path,digest(path))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('train','archive','output'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    run(args.train,args.archive,args.output)
