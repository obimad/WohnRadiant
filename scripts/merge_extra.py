"""Merge new categories by original OSM ID without replacing existing targets."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import json
from collections import Counter
from scripts.import_osm import save_json

def main():
    data=ROOT/'data/processed/germany'
    existing=json.loads((data/'facilities.json').read_text(encoding='utf-8'))
    additions=json.loads((data/'extra-facilities.json').read_text(encoding='utf-8'))
    rows={row['id']:row for row in existing}
    for row in additions:
        if row['id'] in rows:
            previous=rows[row['id']];previous['categories']=list(dict.fromkeys([*previous['categories'],*row['categories']]))
            previous['source_ids']=list(dict.fromkeys([*previous.get('source_ids',[row['id']]),*row.get('source_ids',[row['id']])]))
        else:rows[row['id']]=row
    sites=list(rows.values());save_json(data/'facilities.json',sites)
    report=json.loads((data/'import_report.json').read_text(encoding='utf-8'))
    source_ids={key for row in sites for key in row.get('source_ids',[row['id']])}
    report.update(deduplicated_sites=len(sites),raw_site_objects=len(source_ids),merged_duplicates=len(source_ids)-len(sites),categories=dict(Counter(key for row in sites for key in row['categories'])))
    save_json(data/'import_report.json',report)
    print(json.dumps({'sites':len(sites),'new_sites':len(sites)-len(existing),'categories':report['categories']}),flush=True)

if __name__=='__main__':main()
