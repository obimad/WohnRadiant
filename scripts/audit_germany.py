"""Read-only consistency checks for the delivered 16-state data packages."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import argparse
import json
import numpy as np
from PIL import Image
from scripts.catalog import CATALOG
from scripts.heatmap import COLORS
from scripts.regions import STATES

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', choices=['germany.json', 'germany.pending.json'], default='germany.json')
    args = parser.parse_args()
    manifest=json.loads((ROOT/'web/data'/args.manifest).read_text(encoding='utf-8'))
    assert {row['id'] for row in manifest['regions']}==set(STATES)
    assert all(row['ready'] for row in manifest['regions'])
    counts={};checked=0;known=0;unknown=0
    for region in manifest['regions']:
        directory=ROOT/'web'/region['root']
        report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
        assert report['region_id']==region['id']
        assert report['grid']['step_m']==1000
        assert all(spec['measure']=='distance' for spec in report['category_specs'].values())
        assert set(report['category_specs'])==set(report['categories'])==set(CATALOG)
        assert report['colors']==list(COLORS)
        counts[region['id']]={key:value['in_region'] for key,value in report['categories'].items()}
        for category in CATALOG:
            numeric=np.asarray(Image.open(directory/f'values-{category}.png'))
            heat=np.asarray(Image.open(directory/f'heat-{category}.png'))
            assert numeric.shape==heat.shape and numeric.shape[2]==4
            assert set(np.unique(numeric[...,3]))<={0,128,255}
            assert np.array_equal(numeric[...,3]>0,heat[...,3]>0)
            assert np.all(heat[numeric[...,3]>0,3]==255)
            stats=report['categories'][category]
            assert stats['computed_cells']+stats['missing_cells']==report['grid']['valid_cells']
            assert stats['in_region']<=stats['total'] and stats['routable']<=stats['total']
            known+=int((numeric[...,3]==255).sum());unknown+=int((numeric[...,3]==128).sum());checked+=1
        for file in ['facilities.json','places.json','boundaries.geojson','water.geojson','roads.geojson']:
            assert (directory/file).stat().st_size>1
        energy=json.loads((directory/'energy.geojson').read_text(encoding='utf-8'))
        assert all(row['properties']['kind'] in {'wind','solar'} and row['properties']['source_type'] in {'plant','generator'} for row in energy['features'])
    check=json.loads((ROOT/'data/processed/germany/input_check.json').read_text(encoding='utf-8'))
    assert not check['findings']
    for source in ['extra-input-check.json','energy-input-check.json']:
        assert not json.loads((ROOT/'data/processed/germany'/source).read_text(encoding='utf-8'))['findings']
    population = manifest['population']
    population_dir = ROOT/'web'/population['root']
    assert population['ready'] and population['step_m'] == 4000
    with Image.open(population_dir/'heat-population.png') as population_image:
        assert population_image.mode == 'RGBA'
        population_image.verify()
    result={'status':'passed','states':16,'categories':len(CATALOG),'population_step_m':4000,'state_step_m':1000,'checked_layer_pairs':checked,'known_rendered_samples':known,'unknown_rendered_samples':unknown,'source_findings':0,'counts':counts}
    (ROOT/'docs/germany-data-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    header='| Bundesland | Krankenhäuser | Hausärzte | Kinderärzte | Supermärkte | Kitas | Schulen | Bahnhöfe |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
    table=''.join('| '+STATES[code]+' | '+' | '.join(f'{counts[code][key]:,}'.replace(',','.') for key in ['hospital','gp','pediatric','supermarket','daycare','school','rail_station'])+' |\n' for code in sorted(STATES,key=STATES.get))
    (ROOT/'docs/DEUTSCHLAND-DATENBESTAND.md').write_text('# Erfasste Standorte je Bundesland\n\nGrundlage ist OpenStreetMap. Einzeln geprüfte Betreiberangaben ergänzen ausgewählte Standorte und Fachrichtungen. Fehlende Fachrichtungen bleiben unklassifiziert.\n\n'+header+table+'\nMehrere Kategorien können denselben Standort enthalten. Randgebiete und bundesweite Zielmengen stehen separat in den Landesberichten.\n',encoding='utf-8')
    print(json.dumps({key:value for key,value in result.items() if key!='counts'},ensure_ascii=False))

if __name__=='__main__':main()
