"""Offline WorkElate hackathon output checker. No packages or network required."""
import argparse, hashlib, json, math, sys
from collections import defaultdict
from pathlib import Path

def load(path):
    with path.open(encoding='utf-8') as f:
        for n,line in enumerate(f,1):
            if not line.strip(): continue
            try:
                row=json.loads(line)
            except ValueError as e:
                raise ValueError(f'{path}:{n} invalid JSON ({e})') from e
            require(isinstance(row,dict),f'{path}:{n} must be an object')
            yield row

def require(test, message):
    if not test: raise ValueError(message)

def digest(row):
    s=json.dumps(row, sort_keys=True, ensure_ascii=True,separators=(',',':'))
    return hashlib.sha256(s.encode()).hexdigest()

def metrics_cases(path,track,file):
    targets={x['q']:x['sha256'] for x in load(path/(track+'_checks.jsonl'))}
    fields={'people':{'q','action','user'},'memory':{'q','gate','note','sources'},
            'context':{'q','action','gate','citations','packed'}}[track]
    if track=='context':
        blocks={x['id']:x for x in load(path/'blocks.jsonl')}
        queries={x['q']:x for x in load(path/'context_queries.jsonl')}
    seen=set()
    missed=[]
    topics=used=0
    for r in load(file):
        key=r['q']
        require(key in targets and key not in seen,f'{key} is unknown or repeated')
        seen.add(key)
        require(set(r)==fields, f'{key} expects exactly {sorted(fields)}')
        if track=='memory':
            require(isinstance(r['sources'],list),f'{key} needs a sources list')
            r['sources'].sort()
        if track=='context':
            q=queries[key]
            packed=r.pop('packed')
            require(isinstance(r['citations'],list) and isinstance(packed,list), f'{key} needs lists')
            r['citations'].sort()
            require(len(set(packed))==len(packed) and set(r['citations'])<=set(packed), f'{key} repeat or missing citation in packed')
            require(all(i in blocks for i in packed), f'{key} unknown source ID')
            cost=sum(blocks[i]['cost'] for i in packed)
            require(cost<=q['budget'], f'{key} over budget ({cost})')
            extras=set()
            for i in packed:
                b=blocks[i]
                require(b['readable'] and all(b[k]==q[k] for k in ('org','route','day')), f'{key} ineligible source')
                if i not in r['citations']:
                    require(r['action']=='print' and b['kind']=='guide' and b['state']=='approved' and b['gate']==r['gate'],
                            f'{key} invalid extra')
                    require(b['topic'] not in extras,f'{key} duplicate topic')
                    extras.add(b['topic'])
            topics+=len(extras)
            used+=cost
        if digest(r)!=targets[key]: missed.append(key)
    missing=sorted(set(targets)-seen)
    print(f'{len(seen)-len(missed)} of {len(targets)} correct | {len(missed)} mismatched | {len(missing)} missing')
    if missed or missing:
        print('First IDs to inspect:',', '.join((missed+missing)[:8]))
        return False
    if track=='context': print(f'{topics} guide topics added | {used/len(seen):.1f} mean units per query')
    return True

def schedule(path,file,workers):
    jobs={r['user']:r for r in load(path/'jobs.jsonl')}
    opens={r['user'] for r in load(path/'events.jsonl') if r['trigger']=='open'}
    lanes=defaultdict(list)
    by_user=defaultdict(list)
    for a in load(file):
        uid=a['user']
        require(set(a)=={'user','worker','start_ms','mode','gate'},f'{uid} unexpected fields')
        require(uid in jobs,f'{uid} unknown user')
        s=a['start_ms']
        require(type(s)==int and s>=0,f'{uid} use a nonnegative integer start_ms')
        require(type(a['worker'])==int and 0<=a['worker']<workers,f'{uid} worker outside 0..{workers-1}')
        require(a['mode'] in ('full','basic'),f'{uid} invalid mode')
        by_user[uid].append(a)
    require(set(jobs)==set(by_user),f'{len(set(jobs)-set(by_user))} people missing')
    finish=[]
    full=late=0
    for uid,job in jobs.items():
        rows=sorted(by_user[uid],key=lambda a:a['start_ms'])
        require(len(rows)==1+int(job['fail_first']),f'{uid} wrong number of attempts')
        retry_at=0
        for i,a in enumerate(rows):
            s=a['start_ms']
            require(s>=retry_at, f'{uid} retried before backoff ended')
            failed=i==0 and job['fail_first']
            duration=400 if failed else (1200 if a['mode']=='full' else 250)
            end=s+duration
            lanes[a['worker']].append((s,end,uid))
            expected=None if failed else job['gate']
            require(digest(a['gate'])==digest(expected), f'{uid} incorrect gate or sent during a failure')
            if failed:
                retry_at=end+2000
            else:
                finish.append(end)
                full+=int(a['mode']=='full')
                if uid in opens and (a['mode']!='full' or end>120000): late+=1
    for worker,items in lanes.items():
        tail=0
        for start,end,uid in sorted(items):
            require(tail<=start, f'{uid} overlaps another attempt on worker {worker}')
            tail=end
    finish.sort()
    over=sum(t>300000 for t in finish)
    print(f'{len(finish)} unique deliveries | {full} full ({100*full/len(jobs):.1f}%) | {len(lanes)} workers')
    print(f'p95 {finish[math.ceil(.95*len(finish))-1]} ms | last {finish[-1]} ms | {over} late | {late} open requests missed target')
    return over==late==0

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('track',choices=['people','memory','context','rush'])
    p.add_argument('size',choices=['1000','10000'])
    p.add_argument('file',type=Path)
    p.add_argument('--data',type=Path,default=Path(__file__).resolve().parent/'data')
    p.add_argument('--workers',type=int,choices=(24,20),default=24,help='rush only, 20 for the live change')
    args=p.parse_args()
    path=args.data/args.size
    try:
        ok=schedule(path,args.file,args.workers) if args.track=='rush' else metrics_cases(path,args.track,args.file)
    except (ValueError,KeyError,TypeError,OSError) as e:
        print('Check failed:',str(e))
        return 1
    print('PASS' if ok else 'KEEP GOING')
    return 0 if ok else 1

if __name__=='__main__': sys.exit(main())
