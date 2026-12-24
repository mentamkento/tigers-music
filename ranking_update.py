"""Read Firestore votes, publish only ordered song IDs, never votes or user IDs."""
import argparse,json,datetime
from collections import defaultdict
from pathlib import Path

def rank(catalog, votes_by_song, minimum):
    years=defaultdict(list)
    for song in catalog['songs']: years[str(song['year'])].append(song)
    result={}
    for year,songs in years.items():
        ids=set()
        for s in songs:ids.update(votes_by_song.get(s['id'],set()))
        if len(ids)<minimum:
            result[year]={'published':False,'ranking':[]}
            continue
        def num(s):
            try:return int(s['number'].replace('#',''))
            except (ValueError,TypeError):return 9999
        ordered=sorted(songs,key=lambda s:(-len(votes_by_song.get(s['id'],set())),num(s),s['player'],s['song'],s['id']))
        result[year]={'published':True,'ranking':[s['id'] for s in ordered]}
    return {'years':result,'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}

def read_votes(catalog):
    from google.cloud import firestore
    db=firestore.Client(project='tigers-music')
    out={}
    # Query only known songs; parent vote documents need not exist.
    for song in catalog['songs']:
        refs=db.collection('votes').document(song['id']).collection('users').limit(10000).get(timeout=20)
        out[song['id']]={doc.id for doc in refs if doc.to_dict().get('voted') is True}
    return out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['preview','production'],required=True)
    parser.add_argument('--demo',action='store_true',help='Synthetic sample only; never actual votes')
    a=parser.parse_args()
    catalog=json.loads(Path('ranking_catalog.json').read_text(encoding='utf-8'))
    if a.demo:
        # Explicit synthetic votes for visual testing, no personal data.
        votes={s['id']:{'SYNTHETIC_TEST_USER'} for s in catalog['songs'][:2]}
    else:votes=read_votes(catalog)
    minimum=1 if a.mode=='preview' else 30
    result=rank(catalog,votes,minimum)
    target=Path('ranking_preview_counts.json' if a.mode=='preview' else 'ranking_counts.json')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Generated',target,'published years:',sum(v['published'] for v in result['years'].values()))
    if a.demo:print('SYNTHETIC DEMO DATA: do not publish as real ranking')
if __name__=='__main__':main()
