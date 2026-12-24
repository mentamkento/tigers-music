"""Generate catalog using exactly the favoriteKey serialization used by index.html."""
import csv,hashlib,json
from pathlib import Path
src=Path('archive_20261208.csv')
if not src.exists():raise SystemExit('archive_20261208.csv が必要です')
with src.open(encoding='utf-8-sig',newline='') as f:
 rows=list(csv.reader(f))
items={}
for row in rows[1:]:
 if len(row)<11:continue
 year,player,artist,song=[x.strip() for x in row[:4]]
 if not year or not player or not song:continue
 key=json.dumps([year,player,artist,song],ensure_ascii=False,separators=(',',':'))
 song_id=hashlib.sha256(key.encode('utf-8')).hexdigest()
 number=row[7].strip()
 items.setdefault(song_id,{'id':song_id,'year':year,'player':player,'artist':artist,'song':song,'number':number})
Path('ranking_catalog.json').write_text(json.dumps({'songs':list(items.values())},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Catalog entries:',len(items))
