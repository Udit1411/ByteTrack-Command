"""Build a labelled synthetic test set. Expected episodes are written explicitly,
not derived by running the engine or its rules. Input poses are separate streams.
"""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,random
SEED=4126
rng=random.Random(SEED)
T=datetime(2026,1,2,tzinfo=timezone.utc)
cases=[]
def entity(kind,key,state='present',**attrs):return dict(kind=kind,key=key,state=state,**attrs)
def case(name,observations,expected,*,battery=None,wind=None,delay=None,hour=0,zone='gate',queries=(),negative=False):
    frames=[];telemetry=[]
    for i,es in enumerate(observations):
        t=T+timedelta(hours=hour,minutes=i)
        # Jitter network delay independently of the expected policy outcomes.
        lag=(delay or {}).get(i,round(rng.uniform(.05,.65),3))
        caption='; '.join(f"{e['kind']} {e['key']} {e['state']}" for e in es) or 'No encoded entity observation'
        frames.append({'timestamp':t.isoformat(),'arrival':(t+timedelta(seconds=.03)).isoformat(),'caption':caption,'entities':es})
        if lag is not None:
            telemetry.append({'timestamp':t.isoformat(),'arrival':(t+timedelta(seconds=lag)).isoformat(),
             'latitude':20.0005,'longitude':85.0005 if zone=='gate' else 85.0015,'altitude':35,'battery':(battery or {}).get(i,80),'wind':(wind or {}).get(i,4),'iso':400})
    rng.shuffle(telemetry) # independent input order; arrival timestamps control matching.
    cases.append({'id':name,'negative_control':negative,'night_control':negative and (hour<6 or hour>=22),'frames':frames,'telemetry':telemetry,'expected':[{'kind':k,'entity':e,'opened_index':i,'severity':s} for k,e,i,s in expected],
                  'queries':[{'question':q,'relevant_indices':inds,'abstain':abstain} for q,inds,abstain in queries]})
def seq(es,n=6,indices=(2,3)):
    return [es if i in indices else [] for i in range(n)]
# Twelve high-severity episodes, deliberately varied event position/type/site.
for i in range(6):
    at=1+i%3;key='intruder-'+str(i)
    case('breach-'+str(i),seq([entity('person',key,'breach')],indices=(at,at+1)),[('breach',key,at,'CRITICAL')],
         zone='yard' if i%2 else 'gate',queries=[('perimeter breach',[at],False)])
for i in range(6):
    at=1+i%3;key='hazard-'+str(i);state=['smoke','fire','spill'][i%3]
    # One hazard has no usable location at onset, but visual event should still be recorded.
    expected=[('hazard',key,at,'EMERGENCY')]
    delay={at:5} if i==5 else None
    if delay:expected.append(('telemetry','drone',at,'WARNING'))
    case('hazard-'+str(i),seq([entity('hazard',key,state)],indices=(at,at+1)),expected,delay=delay,
         queries=[('hazard',[at],False)])
# Eight negative controls with no warning or higher episodes.
case('negative-empty',[[]]*8,[],negative=True,queries=[('smoke',[],True)])
case('negative-authorized',seq([entity('vehicle','delivery','entry',authorized=True)],indices=(1,2,3)),[],negative=True,queries=[('unauthorized vehicle',[],True)])
case('negative-daytime-person',[[entity('person','worker')]]*8,[],hour=12,negative=True)
case('negative-short-dwell',seq([entity('person','visitor')],n=8,indices=(1,2,3)),[],negative=True)
case('negative-gate-closed',[[entity('gate','main','closed')]]*8,[],negative=True)
case('negative-single-gust',[[]]*8,[],wind={3:14},negative=True)
case('negative-threshold',[[]]*8,[],wind={i:12 for i in range(8)},battery={i:25 for i in range(8)},negative=True)
case('negative-yard-dwell',[[entity('person','worker')]]*8,[],zone='yard',negative=True)
# Independent boundary and policy scenarios.
case('loiter',[[entity('person','visitor')]]*7,[('loiter','visitor',6,'WARNING')],queries=[('when was loitering',[6],False)])
case('loiter-escalation',[[entity('person','visitor')]]*12,[('loiter','visitor',6,'CRITICAL')],queries=[('after hours dwell',[6,10],False)])
case('unscheduled-entry',seq([entity('vehicle','van','entry',authorized=False)]),[('unauthorized','van',2,'WARNING')],queries=[('unscheduled vehicle',[2],False)])
case('gate-open',seq([entity('gate','main','open')]),[('open_gate','main',2,'WARNING')],queries=[('open gate',[2],False)])
case('battery-low',[[]]*6,[('safety_fault','drone',2,'WARNING')],battery={2:23,3:22},queries=[('battery fault',[2],False)])
case('wind-sustained',[[]]*6,[('safety_fault','drone',3,'WARNING')],wind={2:13,3:13,4:13},queries=[('high wind',[3],False)])
case('repeat-entries',[[entity('vehicle','v','entry',authorized=True)],[entity('vehicle','v','entry',authorized=True)],[entity('vehicle','v','exit')],[],[entity('vehicle','v','entry',authorized=True)],[]],
 [('repeat_visit','v',4,'INFO')],queries=[('repeat vehicle visit',[4],False)])
case('late-pose',[[]]*6,[('telemetry','drone',2,'WARNING')],delay={2:6,3:6},queries=[('telemetry outage',[2],False)])
case('dwell-interruption',[[entity('person','visitor')]]*8,[('telemetry','drone',3,'WARNING')],delay={3:6},queries=[('loitering',[],True)])
case('caption-tag',[[],[],[],[],[],[]],[('hazard','tag-smoke',2,'EMERGENCY')],queries=[('smoke',[2],False)])
cases[-1]['frames'][2]['caption']='[entity kind=hazard key=tag-smoke state=smoke] visible synthetic smoke'
path=Path(__file__).with_name('fixtures.json')
path.write_text(json.dumps({'seed':SEED,'description':'Independent labelled synthetic event-episode cases; no real footage, identity or VLM outputs.','cases':cases},indent=2)+'\n')
print(f'{len(cases)} cases, {sum(len(c["frames"]) for c in cases)} frames -> {path.name}')
