"""Produce the local viewer from authentic, isolated simulation replays."""
import json, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server.command import Engine, fixture
from server.command_map import catalog

def records():
    data={'catalog':catalog(),'runs':{}}
    t=datetime(2026,12,22,tzinfo=timezone.utc)
    with tempfile.TemporaryDirectory() as tmp:
        for name,route in data['catalog']['scenarios'].items():
            engine=Engine(Path(tmp)/(name+'.sqlite'))
            frames=list(fixture(name,t))
            with engine.db() as db:
                db.execute('INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)',
                           (name,name,'running',len(frames),frames[0].timestamp.isoformat()))
            engine.run(name,frames,segments=[p['segment'] for p in route['points']])
            s=engine.overview(name)
            assert s['patrols'][0]['status']=='complete'
            assert len(s['frames'])==len(frames)
            # Exclude even simulated approval handles. Timing reflects this local recording.
            for a in s['alerts']:
                a['request']=None
                if a['status']=='pending':a['status']='review_requested'
            for d in s['dispatch']:
                d.pop('id',None)
            data['runs'][name]=s
    return data

def build():
    src=ROOT/'command'
    page=(src/'index.html').read_text()
    page=page.replace('<link rel="stylesheet" href="style.css?v=4">',
                      '<style>'+(src/'style.css').read_text()+'</style>')
    data=json.dumps(records(),separators=(',',':'),ensure_ascii=False).replace('<',r'\u003c')
    page=page.replace('<body>','<body class="offline">\n<script>const RECORDINGS='+data+';</script>')
    for js in ['map','atlas','app']:
        page=page.replace(f'<script src="{js}.js?v=4"></script>','<script>\n'+(src/(js+'.js')).read_text()+'\n</script>')
    page=page.replace('<meta charset="utf-8">','''<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'">''')
    target=ROOT/'ByteTrack-Replay.html'
    target.write_text(page)
    print('Generated',target.name,'from 12 isolated recorded simulations.')
if __name__=='__main__':build()
