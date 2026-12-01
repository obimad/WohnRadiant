"""Conservative official-register comparison; unmatched does not mean absent."""
import sys,json,re,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import openpyxl
from difflib import SequenceMatcher
from scripts.import_osm import save_json

def norm(value):
    value=unicodedata.normalize('NFKD',str(value or '').replace('ß','ss')).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]','',value.replace('strasse','str').replace('straße','str'))

def main():
    workbook=openpyxl.load_workbook(ROOT/'data/raw/hospitals/destatis-2024.xlsx',read_only=True,data_only=True)
    sheet=next(s for s in workbook if s.title.strip()=='KHV_2024')
    sites=json.loads((ROOT/'data/processed/germany/facilities.json').read_text(encoding='utf-8'))
    hospitals=[row for row in sites if any(c=='hospital' or c.startswith('hospital_') or c=='specialized' for c in row['categories'])]
    postal={}
    for row in hospitals:postal.setdefault(str(row.get('postcode','')),[]).append(row)
    results=[]
    for cells in list(sheet.values)[3:]:
        if not cells[4] or not str(cells[1] or '').isdigit() or not str(cells[8] or '').isdigit():continue
        name=str(cells[4]);standort=str(cells[5] or '');postcode=str(cells[8] or '').zfill(5);street=' '.join(str(v) for v in cells[6:8] if v is not None)
        ranked=[]
        for site in postal.get(postcode,[]):
            name_score=max(SequenceMatcher(None,norm(site['name']),norm(name)).ratio(),SequenceMatcher(None,norm(site['name']),norm(standort)).ratio())
            address=bool(norm(site.get('street'))==norm(street) and norm(street))
            strong=(address and name_score>=.58) or name_score>=.92
            ranked.append((int(strong),name_score+(.2 if address else 0),site,address))
        ranked.sort(key=lambda row:(row[0],row[1]),reverse=True);best=ranked[0] if ranked else None
        certain=bool(best and best[0] and (len(ranked)==1 or best[1]-ranked[1][1]>.08))
        record={'name':name,'site_name':standort,'state_code':str(cells[1]),'city':str(cells[9]),'postcode':postcode,'street':street,'beds':cells[22],'status':'name_address_match' if certain else 'review_needed','osm_id':best[2]['id'] if certain else None,'osm_name':best[2]['name'] if certain else None}
        if best and not certain:record['candidate']={'id':best[2]['id'],'name':best[2]['name'],'street':best[2].get('street','')}
        results.append(record)
    source={'url':'https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Gesundheit/Krankenhauser/Publikationen/Downloads-Krankenhaeuser/krankenhausverzeichnis-3500100247005.html','reference_date':'2024-12-31','published':'2026-06-09','attribution':'Statistische Ämter des Bundes und der Länder / Statistisches Bundesamt (Destatis), 2026','license_note':'Vervielfältigung und Verbreitung mit Quellenangabe gestattet (Impressum des Verzeichnisses).'}
    report={'source':source,'official_sites':len(results),'name_address_matches':sum(row['status']=='name_address_match' for row in results),'review_needed':sum(row['status']=='review_needed' for row in results),'method':'Konservativer automatischer Namens-/Adressabgleich innerhalb gleicher PLZ. Keine manuelle Bestätigung sämtlicher Vorschläge. Abweichungen können durch Tageskliniken, Mehrfachstandorte, Umbenennungen oder die unterschiedlichen Bezugsjahre entstehen. Fehlende Zuordnung ist kein Nachweis eines fehlenden Krankenhauses. Das amtliche Verzeichnis enthält keine Koordinaten; ungeklärte Adressen werden nicht geraten.','rows':results}
    save_json(ROOT/'docs/hospital-register-audit.json',report);save_json(ROOT/'web/data/hospital-register-audit.json',report)
    print(json.dumps({key:value for key,value in report.items() if key not in {'rows','source'}}),flush=True)
    print(json.dumps([row for row in results if 'luckenwalde' in row['city'].lower()],ensure_ascii=False),flush=True)

if __name__=='__main__':main()
