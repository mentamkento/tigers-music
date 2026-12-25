"""Generate yearly rankings from Firestore votes without publishing votes or user IDs.
The publication threshold is the number of distinct anonymous users across ALL
songs in each year, not the number of voters for an individual song.
"""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def rank(catalog, votes_by_song, minimum):
    years = defaultdict(list)
    for song in catalog['songs']:
        years[str(song['year'])].append(song)
    result = {}
    for year, songs in years.items():
        # A person who voted for several songs in the same year counts ONCE.
        distinct_users = set()
        for song in songs:
            distinct_users.update(votes_by_song.get(song['id'], set()))
        if len(distinct_users) < minimum:
            result[year] = {'published': False, 'ranking': []}
            continue

        def jersey_number(song):
            try:
                return int(str(song.get('number', '')).replace('＃', '').replace('#', '').strip())
            except (TypeError, ValueError):
                return 9999

        ordered = sorted(
            songs,
            key=lambda song: (
                -len(votes_by_song.get(song['id'], set())),
                jersey_number(song),
                str(song.get('player', '')),
                str(song.get('song', '')),
                str(song['id']),
            ),
        )
        # Public output contains only top 10 ranked song IDs, no counts or user IDs.
        result[year] = {'published': True, 'ranking': [song['id'] for song in ordered[:10]]}
    return {
        'years': result,
        'generated_at': datetime.now(timezone.utc).isoformat(),
    }


def read_votes(catalog):
    from google.cloud import firestore
    db = firestore.Client(project='tigers-music')
    votes = {}
    for song in catalog['songs']:
        song_id = song['id']
        # Keep reads limited to known songs. 10000 is a safety limit, not a
        # guarantee of completeness for unusually popular songs.
        docs = (db.collection('votes').document(song_id)
                .collection('users').limit(10000).get(timeout=20))
        votes[song_id] = {doc.id for doc in docs if doc.to_dict().get('voted') is True}
    return votes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['preview', 'production'], required=True)
    parser.add_argument('--demo', action='store_true',
                        help='Synthetic sample only; never actual votes')
    args = parser.parse_args()
    catalog = json.loads(Path('ranking_catalog.json').read_text(encoding='utf-8'))
    if args.demo:
        votes = {song['id']: {'SYNTHETIC_TEST_USER'} for song in catalog['songs'][:2]}
    else:
        votes = read_votes(catalog)
    minimum = 1 if args.mode == 'preview' else 5
    result = rank(catalog, votes, minimum)
    target = Path('ranking_preview_counts.json' if args.mode == 'preview'
                  else 'ranking_counts.json')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                      encoding='utf-8')
    print('Generated', target, 'published years:',
          sum(v['published'] for v in result['years'].values()))
    if args.demo:
        print('SYNTHETIC DEMO DATA: do not publish as real ranking')


if __name__ == '__main__':
    main()
