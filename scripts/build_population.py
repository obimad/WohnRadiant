"""Official 2022 census counts aggregated to equal-area 4-km density cells."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import csv,json,re,hashlib,zipfile
from datetime import datetime,timezone
import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import contains_xy,transform
from scripts.heatmap import DENSITY_COLORS,colorize
from scripts.import_osm import save_json

BREAKS=[1,50,200,500,1000,3000]
SOURCE='https://www.destatis.de/static/DE/zensus/gitterdaten/Zensus2022_Bevoelkerungszahl.zip'
LICENSE='https://www.govdata.de/dl-de/by-2-0'


def colorize_population(values,inside):
    return colorize(values,inside,colors=DENSITY_COLORS,breaks=BREAKS)

def population_count(value):
    if value in {'–','-'}:return 0
    if value.isdigit():return int(value)
    raise ValueError(f'Nicht unterstütztes Einwohnerformat: {value!r}')

def aggregate_counts(x,y,counts,step=4000):
    """Keep the published totals; the resulting density is people per km²."""
    if step%1000:raise ValueError('Zielraster muss ein Vielfaches von 1 km sein.')
    result={}
    for px,py,count in zip(x,y,counts):
        key=(int(px)//step,int(py)//step);result[key]=result.get(key,0)+int(count)
    return result

def main():
    raw=ROOT/'data/raw/population';path=raw/'population-1km.csv'
    if not path.exists():
        with zipfile.ZipFile(raw/'Zensus2022_Bevoelkerungszahl.zip') as archive:
            member=archive.getinfo('Zensus2022_Bevoelkerungszahl_1km-Gitter.csv')
            if member.file_size>20_000_000:raise ValueError('Unerwartet große 1-km-CSV.')
            path.write_bytes(archive.read(member))
    x=[];y=[];counts=[];ids=set()
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows=csv.DictReader(stream,delimiter=';')
        if rows.fieldnames!=['GITTER_ID_1km','x_mp_1km','y_mp_1km','Einwohner']:raise ValueError('Unerwartete CSV-Spalten.')
        for row in rows:
            key=row['GITTER_ID_1km'];match=re.fullmatch(r'CRS3035RES1000mN(\d+)E(\d+)',key)
            if not match or key in ids:raise ValueError('Ungültige oder doppelte Gitterkennung.')
            px,py=int(row['x_mp_1km']),int(row['y_mp_1km'])
            if px!=int(match[2])+500 or py!=int(match[1])+500:raise ValueError('Zellkoordinaten passen nicht zur Kennung.')
            ids.add(key);x.append(px);y.append(py);counts.append(population_count(row['Einwohner']))
    total=sum(counts)
    if not 80_000_000<total<86_000_000:raise ValueError('Unerwartete Gesamtbevölkerung im Gitterbestand.')
    grouped=aggregate_counts(x,y,counts)
    if sum(grouped.values())!=total:raise ValueError('Bevölkerungsverlust bei Aggregation.')
    web=ROOT/'web';manifest=json.loads((web/'data/germany.json').read_text(encoding='utf-8'))
    boundary=json.loads((web/'data/germany.geojson').read_text(encoding='utf-8'))
    geometry=unary_union([shape(f['geometry']) for f in boundary['features']])
    project=Transformer.from_crs(4326,3035,always_xy=True);area=transform(geometry,project.transform,interleaved=False)
    step=4000;minx,miny,maxx,maxy=area.bounds
    minx,miny=np.floor(np.array([minx,miny])/step)*step;maxx,maxy=np.ceil(np.array([maxx,maxy])/step)*step
    width=int((maxx-minx)/step);height=int((maxy-miny)/step)
    density=np.zeros((height,width),dtype=np.float64)
    for (col,row),count in grouped.items():
        ix=int((col*step-minx)/step);iy=int((maxy-(row+1)*step)/step)
        if 0<=ix<width and 0<=iy<height:density[iy,ix]=count/16
        else:raise ValueError('Eine Bevölkerungszelle liegt außerhalb des Kartenrasters.')
    west,south,east,north=geometry.bounds
    merc=Transformer.from_crs(4326,3857,always_xy=True);to_grid=Transformer.from_crs(3857,3035,always_xy=True)
    mw,ms=merc.transform(west,south);me,mn=merc.transform(east,north)
    image_width=800;image_height=int(image_width*(mn-ms)/(me-mw))
    mx,my=np.meshgrid(np.linspace(mw,me,image_width),np.linspace(mn,ms,image_height));px,py=to_grid.transform(mx,my)
    ix=np.floor((px-minx)/step).astype(int);iy=np.floor((maxy-py)/step).astype(int)
    inside=contains_xy(area,px,py)&(ix>=0)&(ix<width)&(iy>=0)&(iy<height)
    ix,iy=np.clip(ix,0,width-1),np.clip(iy,0,height-1)
    sampled=density[iy,ix]
    rgba=colorize_population(sampled,inside)
    root='data/population/zensus2022-4km/';out=web/root;out.mkdir(parents=True,exist_ok=True)
    Image.fromarray(rgba).save(out/'heat-population.png')
    save_json(out/'boundaries.geojson',boundary)
    for name in ['roads','water']:save_json(out/f'{name}.geojson',{'type':'FeatureCollection','features':[]})
    report={'region_id':'DE','region_name':'Deutschland','topic':'population_density','reference_date':'2022-05-15','built_at':datetime.now(timezone.utc).isoformat(),
        'source_url':SOURCE,'source_page':'https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Bevoelkerung/Zensus2022/_inhalt.html',
        'attribution':'© Statistische Ämter des Bundes und der Länder, 2024','license':'dl-de/by-2-0','license_url':LICENSE,
        'archive_sha256':hashlib.sha256((raw/'Zensus2022_Bevoelkerungszahl.zip').read_bytes()).hexdigest(),
        'source_grid_m':1000,'grid':{'crs':'EPSG:3035','step_m':step,'width':width,'height':height,'minx':minx,'maxy':maxy},
        'unit':'Einwohner je km²','breaks_density':BREAKS,'colors':DENSITY_COLORS,'color_direction':'high_is_dark','source_cells':len(counts),'published_count_sum':total,'aggregated_count_sum':sum(grouped.values()),
        'category_specs':{'population':{'label':'Bevölkerungsdichte'}},'image_coordinates':[[west,north],[east,north],[east,south],[west,south]],'regions':manifest['regions'],
        'limitations':['Stichtag 15. Mai 2022, keine aktuelle Einwohnerzählung.','Veröffentlichte Zensuswerte sind durch statistische Geheimhaltung teilweise geringfügig verändert.','Nicht aufgeführte 1-km-Zellen werden gemäß Datensatzbeschreibung als leer oder auf null geändert behandelt.','8.766 Personen an nicht vollständig verarbeiteten Anschriften sowie im Ausland tätige deutsche Dienstangehörige und Familien sind nicht auf Gitterzellen zugeordnet.','Dichte: Summe der veröffentlichten 1-km-Werte je 4-km-Zelle geteilt durch 16 km². Grenzzellen verwenden ebenfalls die volle Rasterfläche.','Landesumrisse stammen aus dem OSM-Bestand 2026; die Einwohnerzahlen haben den Zensusstand 2022.']}
    save_json(out/'report.json',report)
    manifest['population']={'ready':True,'root':root,'step_m':step,'reference_date':report['reference_date']}
    save_json(web/'data/germany.json',manifest)
    check={'status':'passed','source_cells':len(counts),'source_sum':total,'aggregated_sum':sum(grouped.values()),'negative_values':0,'duplicate_cells':0,'step_m':step,'source_grid_m':1000}
    save_json(ROOT/'docs/population-data-check.json',check)
    print(json.dumps(check),flush=True)

if __name__=='__main__':main()
