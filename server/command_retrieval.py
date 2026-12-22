"""Deterministic, scoped evidence retrieval with exact event and frame references."""
from __future__ import annotations
import json,re
from .command import TOPICS,normalize,vectorizer,cosine_similarity
KINDS={'person':'person','people':'person','pedestrian':'person','vehicle':'vehicle','vehicles':'vehicle','truck':'vehicle','car':'vehicle','gate':'gate'}
def matches(text,phrase):return re.search(r'(?<!\w)'+re.escape(phrase)+r'(?!\w)',text) is not None
def investigate(engine,q,patrol=None,zone=None,topic=None,start=None,end=None):
    question=q.lower().strip();terms=set(re.findall(r'[a-z]+',question))
    follow=bool(topic and topic in TOPICS and terms & {'when','where','how','which','what','again','details'} and not any(matches(question,p) for ps in TOPICS.values() for p in ps))
    kinds=[k for k,ps in TOPICS.items() if any(matches(question,p) for p in ps)]
    selected_topic=topic if follow else (kinds[0] if len(kinds)==1 else None)
    scope={'patrol':patrol,'zone':zone,'topic':selected_topic,'start':start.isoformat() if start else None,'end':end.isoformat() if end else None}
    def output(answer,refs,mode,count=None):
        return {'answer':answer,'citations':refs,'mode':mode,'scope':scope,'match_count':len(refs) if count is None else count}
    if len(kinds)>1:return output('Ask about one incident type at a time.',[],'abstain')
    # Do not interpret negated, predictive, why- or identity questions as affirmative sightings.
    if terms & {'no','not','never','without','none','why','will','safe','who','identity','identify'}:
        return output('This question requires an inference not established by the indexed observations. No supported conclusion.',[],'abstain')
    where=[];args=[]
    for col,val in [('patrol',patrol),('zone',zone)]:
        if val:where.append(col+'=?');args.append(val)
    if start:where.append('t>=?');args.append(start.isoformat())
    if end:where.append('t<=?');args.append(end.isoformat())
    condition=(' WHERE '+' AND '.join(where)) if where else ''
    with engine.db() as c:
        rows=[dict(r) for r in c.execute('SELECT * FROM frames'+condition+' ORDER BY t,patrol,idx',args)]
        alerts=[dict(r) for r in c.execute('SELECT * FROM alerts')]
        transitions=[dict(r) for r in c.execute("SELECT * FROM incident_history WHERE event IN ('opened','escalated') ORDER BY id")]
    if not rows:return output('No indexed observations in this scope.',[],'abstain')
    byframe={r['id']:r for r in rows};incidents={a['id']:a for a in alerts};events={}
    for h in transitions:
        if h['frame'] in byframe and h['incident'] in incidents:
            a=incidents[h['incident']]
            events.setdefault(h['frame'],[]).append({'kind':a['kind'],'severity':h['severity'],'event':h['event'],'message':h['detail'],'incident_id':h['incident']})
    # Legacy data before lifecycle migration: ground original open record.
    for a in alerts:
        if a['lifecycle']=='legacy' and a['frame'] in byframe:
            events.setdefault(a['frame'],[]).append({'kind':a['kind'],'severity':a['severity'],'event':'legacy','message':a['message'],'incident_id':a['id']})
    def cite(r):
        p=json.loads(r['payload']);return {'frame':r['id'],'timestamp':r['t'],'patrol':r['patrol'],'caption':r['caption'],'zone':r['zone'],
            'entities':p.get('frame',{}).get('entities',[]),'sync':p.get('sync',{'status':'legacy'}),'events':events.get(r['id'],[])}
    if 'summary' in terms or 'summarize' in terms:
        matched=[r for r in rows if any(e['event'] in ('opened','legacy') for e in events.get(r['id'],[]))]
        count=sum(sum(e['event'] in ('opened','legacy') for e in es) for es in events.values())
        return output(f'Scoped simulated history: {len(rows)} indexed frames and {count} opened incident episodes. Citations are examples, not an exhaustive count proof.',[cite(r) for r in (matched or rows)[:8]],'summary',count)
    if selected_topic:
        candidates=[r for r in rows if any(e['kind']==selected_topic for e in events.get(r['id'],[]))]
        if not candidates:return output('No matching recorded incident in this scope. This does not establish that the event never occurred.',[],'abstain')
        eps={e['incident_id'] for r in candidates for e in events[r['id']] if e['kind']==selected_topic}
        refs=[cite(r) for r in candidates[:12]]
        details=[]
        for r in candidates[:12]:
            for e in events[r['id']]:
                if e['kind']==selected_topic:details.append(f"{r['t']} / {r['zone']}: {e['severity']} {e['event']} — {e['message']}")
        return output(f'{len(eps)} recorded {selected_topic.replace("_"," ")} incident episode(s). '+ ' | '.join(details),refs,'incident',len(eps))
    object_kinds={v for k,v in KINDS.items() if matches(question,k)}
    if len(object_kinds)==1:
        k=next(iter(object_kinds)); candidates=[r for r in rows if any(e['kind']==k for e in json.loads(r['payload']).get('frame',{}).get('entities',[]))]
        if not candidates:return output('No matching encoded entity observations in this scope; absence is not established.',[],'abstain')
        return output(f'{len(candidates)} frames contain encoded {k} observations, not necessarily distinct physical objects. Showing up to 12.',[cite(r) for r in candidates[:12]],'entity',len(candidates))
    # Generic lexical search fallback: only rank if an actual non-stopword term overlaps.
    ignore={'what','where','when','was','were','is','the','a','an','at','of','in','on','and','show','me','find','please','did','any','there','observed','see','seen'}
    words=set(normalize(q).split())-ignore
    if not words:return output('Please specify an object, incident type, or observation keyword.',[],'abstain')
    docs=[normalize(r['caption']) for r in rows]
    scores=cosine_similarity(vectorizer.transform([normalize(q)]),vectorizer.transform(docs))[0]
    ranked=[i for i in sorted(range(len(rows)),key=lambda i:(-scores[i],rows[i]['t'])) if scores[i]>.15 and words.intersection(docs[i].split())][:6]
    if not ranked:return output('Insufficient matching indexed evidence.',[],'abstain')
    return output('Keyword-matched observations for review; similarity does not establish the requested claim.',[cite(rows[i]) for i in ranked],'keyword')
