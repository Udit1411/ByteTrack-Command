"""Reproducible episode-level evaluation and HTTP delivery timing."""
import json,tempfile,time,statistics,sys,platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.command import Engine,Frame,Pose,router
from fastapi import FastAPI
from fastapi.testclient import TestClient
import numpy as np
ROOT=Path(__file__).resolve().parent
def distribution(vals):
    return {'n':len(vals),'mean_ms':round(statistics.mean(vals),3),'p50_ms':round(float(np.percentile(vals,50)),3),'p95_ms':round(float(np.percentile(vals,95)),3),'max_ms':round(max(vals),3)} if vals else {}
def load_case(case):
    return [Frame.model_validate(x) for x in case['frames']],[Pose.model_validate(x) for x in case['telemetry']]
def evaluate():
    data=json.loads((ROOT/'fixtures.json').read_text());report={'seed':data['seed'],'cases':[],'query_results':[]}
    metrics={'expected':0,'true_positive':0,'false_positive':0,'false_negative':0,'critical_expected':0,'critical_detected':0,
             'negative_patrols':0,'negative_warning_false_alarms':0,'negative_night_patrols':0,'negative_night_false_alarms':0,'warning_false_alarms':0,'severity_correct':0,'citations_returned':0,
             'citations_resolvable':0,'citations_relevant':0,'expected_citations':0,'match_citations':0,'queries':0,'exact_query_pass':0,'negative_queries':0,'negative_query_pass':0}
    latencies=[];types={};sync={}
    with tempfile.TemporaryDirectory() as folder:
        for case in data['cases']:
            pid=case['id'];frames,poses=load_case(case);engine=Engine(Path(folder)/(pid+'.sqlite'))
            with engine.db() as c:c.execute('INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)',(pid,pid,'running',len(frames),frames[0].timestamp.isoformat()))
            engine.run(pid,frames,telemetry=poses);s=engine.overview(pid)
            actual=[{'kind':a['kind'],'entity':a['entity'],'opened_index':int(a['frame'].split(':')[1]),'severity':a['severity']} for a in s['alerts']]
            remaining=list(actual);tp=fp=fn=0
            for exp in case['expected']:
                metrics['expected']+=1
                critical=exp['kind'] in ('breach','hazard')
                metrics['critical_expected']+=critical
                kind=exp['kind'];types.setdefault(kind,{'expected':0,'detected':0,'false_positive':0})['expected']+=1
                match=next((x for x in remaining if all(x[k]==exp[k] for k in ('kind','entity','opened_index'))),None)
                if match:
                    remaining.remove(match);tp+=1;metrics['severity_correct']+=match['severity']==exp['severity'];types[kind]['detected']+=1
                    metrics['critical_detected']+=critical
                else:fn+=1
            fp=len(remaining);warning_fp=sum(x['severity'] in ('WARNING','CRITICAL','EMERGENCY') for x in remaining)
            metrics['warning_false_alarms']+=warning_fp
            for x in remaining:types.setdefault(x['kind'],{'expected':0,'detected':0,'false_positive':0})['false_positive']+=1
            metrics['true_positive']+=tp;metrics['false_positive']+=fp;metrics['false_negative']+=fn
            if case['negative_control']:metrics['negative_patrols']+=1;metrics['negative_warning_false_alarms']+=warning_fp
            if case['night_control']:metrics['negative_night_patrols']+=1;metrics['negative_night_false_alarms']+=warning_fp
            latencies.extend(f['latency'] for f in s['frames'])
            for f in s['frames']:
                k=f['payload']['sync']['status'];sync[k]=sync.get(k,0)+1
            byid={f['id']:f for f in s['frames']}
            for query in case['queries']:
                r=engine.ask(query['question'],patrol=pid);refs=r['citations'];expected=set(query['relevant_indices'])
                resolved=[x for x in refs if x['frame'] in byid and x['timestamp']==byid[x['frame']]['t'] and x['zone']==byid[x['frame']]['zone']]
                relevant={byid[x['frame']]['idx'] for x in resolved if byid[x['frame']]['idx'] in expected}
                metrics['citations_returned']+=len(refs);metrics['citations_resolvable']+=len(resolved);metrics['citations_relevant']+=sum(byid[x['frame']]['idx'] in expected for x in resolved)
                metrics['expected_citations']+=len(expected);metrics['match_citations']+=len(relevant);metrics['queries']+=1
                passed=len(refs)==len(resolved)==len(expected) and relevant==expected and (not query['abstain'] or r['mode']=='abstain')
                metrics['exact_query_pass']+=passed
                if query['abstain']:metrics['negative_queries']+=1;metrics['negative_query_pass']+=passed
                report['query_results'].append({'case':pid,'question':query['question'],'expected_indices':sorted(expected),'returned_indices':[byid[x['frame']]['idx'] for x in resolved],'mode':r['mode'],'pass':passed})
            report['cases'].append({'id':pid,'frames':len(frames),'expected':case['expected'],'actual':actual,'tp':tp,'fp':fp,'fn':fn,'warning_false_alarms':warning_fp})
        # HTTP polling timing on a separate short case, not a browser latency measurement.
        delivery=[]
        case=next(x for x in data['cases'] if x['id']=='breach-0')
        for i in range(5):
            app=FastAPI();app.include_router(router(Path(folder)/f'http{i}.sqlite'))
            with TestClient(app) as c:
                r=c.post('/api/command/stream',json={'frames':case['frames'],'telemetry':case['telemetry'],'rate':.1});r.raise_for_status();pid=r.json()['id']
                seen=False;deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    s=c.get('/api/command/state',params={'patrol':pid}).json()
                    if not seen and s['alerts']:
                        first=s['alerts'][0];f=next(x for x in s['frames'] if x['id']==first['frame'])
                        delivery.append((time.time()-f['ingested_at'])*1000);seen=True
                    if s['patrols'][0]['status']=='complete':break
                    time.sleep(.02)
                assert seen and s['patrols'][0]['status']=='complete'
    m=metrics;ratio=lambda a,b:round(a/b,6) if b else None
    report.update(metrics=m,by_type=types,frames=sum(x['frames'] for x in report['cases']),sync=sync,
     episode_recall=ratio(m['true_positive'],m['expected']),episode_precision=ratio(m['true_positive'],m['true_positive']+m['false_positive']),
     critical_recall=ratio(m['critical_detected'],m['critical_expected']),negative_control_false_alarms_per_patrol=ratio(m['negative_warning_false_alarms'],m['negative_patrols']),negative_night_false_alarms_per_patrol=ratio(m['negative_night_false_alarms'],m['negative_night_patrols']),
     citation_resolvability=ratio(m['citations_resolvable'],m['citations_returned']),citation_precision=ratio(m['citations_relevant'],m['citations_returned']),
     citation_recall=ratio(m['match_citations'],m['expected_citations']),latency=distribution(latencies),http_delivery=distribution(delivery),
     environment={'python':platform.python_version(),'platform':platform.platform()},limitations='Fixture episode evaluation, not real model accuracy. In-process SQLite ingest-to-commit with simulated join wait excluded; HTTP TestClient observation sampled every 20 ms; no cloud or browser timing.')
    (ROOT/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('cases','query_results')},indent=2))
    assert m['false_positive']==m['false_negative']==0 and m['severity_correct']==m['expected'] and m['exact_query_pass']==m['queries']
if __name__=='__main__':evaluate()
