"""Explicit opt-in research adapters. No credentials or external calls by default.

CLI: python -m server.advanced index /path/command.sqlite
     python -m server.advanced ask "what smoke was seen?"
     python -m server.advanced caption path/to/authorized.jpg
Requires requirements-advanced.txt. Optional components are unverified here.
"""
import argparse, base64, json, os, sqlite3
from pathlib import Path

def collection():
    import chromadb
    path=os.environ.get('BT_CHROMA_PATH','data/chroma')
    return chromadb.PersistentClient(path=path).get_or_create_collection('patrol_evidence_v1')

def import_index(dbfile):
    with sqlite3.connect(dbfile) as c:
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute('SELECT * FROM frames ORDER BY rowid')]
        alerts=[dict(r) for r in c.execute('SELECT * FROM alerts ORDER BY rowid')]
    eventmap={}
    for a in alerts:eventmap.setdefault(a['frame'],[]).append(a['message'])
    if rows:
        coll=collection()
        for i in range(0,len(rows),100):
            batch=rows[i:i+100]
            coll.upsert(ids=[r['id'] for r in batch],documents=[r['caption']+' '+r['zone']+' '+' '.join(eventmap.get(r['id'],[])) for r in batch],
                metadatas=[{'timestamp':r['t'],'zone':r['zone'],'patrol':r['patrol']} for r in batch])
    if os.environ.get('BT_TIMESCALE_DSN'):
        import psycopg
        with psycopg.connect(os.environ['BT_TIMESCALE_DSN']) as c:
            c.execute('CREATE EXTENSION IF NOT EXISTS timescaledb')
            c.execute('CREATE TABLE IF NOT EXISTS patrol_evidence (observed_at TIMESTAMPTZ NOT NULL, frame_id TEXT NOT NULL, patrol TEXT, zone TEXT, payload JSONB, PRIMARY KEY(observed_at, frame_id))')
            c.execute("SELECT create_hypertable('patrol_evidence','observed_at',if_not_exists=>TRUE)")
            for r in rows:c.execute('INSERT INTO patrol_evidence VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT DO NOTHING',(r['t'],r['id'],r['patrol'],r['zone'],r['payload']))
            c.execute('CREATE TABLE IF NOT EXISTS patrol_incidents (id TEXT PRIMARY KEY, frame_id TEXT, payload JSONB)')
            for a in alerts:c.execute('INSERT INTO patrol_incidents VALUES(%s,%s,%s::jsonb) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(a['id'],a['frame'],json.dumps(a)))
    return {'frames_indexed':len(rows),'timescale_enabled':bool(os.environ.get('BT_TIMESCALE_DSN'))}

def ask(question):
    from langchain_core.runnables import RunnableLambda
    def retrieve(q):
        coll=collection()
        if not coll.count():return []
        result=coll.query(query_texts=[q],n_results=min(5,coll.count()))
        return [{'frame':i,'description':d,'metadata':m,'distance':dist} for i,d,m,dist in zip(result['ids'][0],result['documents'][0],result['metadatas'][0],result['distances'][0])]
    def format_evidence(rows):
        # Retrieval candidates are explicitly not asserted to answer the question.
        return {'answer':'Retrieved candidate evidence for operator review; similarity is not proof of relevance.','citations':rows}
    return (RunnableLambda(retrieve)|RunnableLambda(format_evidence)).invoke(question)

def caption(path):
    """Explicit opt-in transfer of one authorized image, not a full video."""
    from openai import OpenAI
    from PIL import Image
    import io
    with Image.open(path) as im:
        im.thumbnail((1024,1024));buf=io.BytesIO();im.convert('RGB').save(buf,format='JPEG',quality=85)
    data=base64.b64encode(buf.getvalue()).decode()
    client=OpenAI(base_url=os.environ.get('BT_VLM_BASE_URL') or None)
    result=client.chat.completions.create(model=os.environ.get('BT_VLM_MODEL','gpt-4o-mini'),messages=[{'role':'user','content':[
        {'type':'text','text':'Describe only visibly observable objects and activity in one short sentence. Do not infer identity, authorization or intent. State uncertainty.'},
        {'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+data}}]}],max_tokens=120)
    return {'caption':result.choices[0].message.content,'warning':'Unverified model description; human review required'}
def main():
    p=argparse.ArgumentParser();p.add_argument('task',choices=['index','ask','caption']);p.add_argument('value');a=p.parse_args()
    print(json.dumps({'index':import_index,'ask':ask,'caption':caption}[a.task](a.value),indent=2))
if __name__=='__main__':main()
