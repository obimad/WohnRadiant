"""Build a static-only FTP package from active manifests, never raw project data."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];WEB=ROOT/'web';OUT=ROOT/'exports'


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')


def restrict_to_brandenburg(out):
    index = out/'index.html'
    homepage = index.read_text(encoding='utf-8')
    homepage = re.sub(r'<option value="DE-(?!BB")[A-Z]{2}">[^<]*</option>', '', homepage)
    for old, new in (
        ('auf einer gemeinsamen Karte für alle 16 Bundesländer.', 'für Brandenburg.'),
        ('Deutschland im Überblick. Dein Bundesland im Detail.', 'Deutschland im Überblick. Brandenburg und seine Kreise im Detail.'),
        ('<strong>16</strong><span>Bundesländer</span>', '<strong>18</strong><span>Landkreise und kreisfreie Städte</span>'),
        ('Wähle dein Bundesland und suche anschließend deinen Ort.', 'Wähle Brandenburg und bei Bedarf einen Kreis. Suche anschließend deinen Ort.'),
    ):
        homepage = homepage.replace(old, new)
    index.write_text(homepage, encoding='utf-8')

    path = out/'data/hospital-register-audit.json'
    audit = json.loads(path.read_bytes())
    audit['rows'] = [row for row in audit['rows'] if row['state_code'] == '12']
    audit['official_sites'] = len(audit['rows'])
    audit['name_address_matches'] = sum(row['status'] == 'name_address_match' for row in audit['rows'])
    audit['review_needed'] = audit['official_sites'] - audit['name_address_matches']
    write_json(path, audit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--brandenburg-preview', action='store_true', help='Lokales Prüfpaket für Brandenburg erstellen')
    scope.add_argument('--local-preview', action='store_true', help='Lokales Prüfpaket für alle verfügbaren Länder erstellen')
    args = parser.parse_args()
    quality = json.loads((WEB/'data/release-quality.json').read_bytes())
    allowed = quality.get('status') == 'ready' and quality.get('upload_allowed') is True
    manifest = json.loads((WEB/'data/germany.json').read_bytes())
    preview = args.brandenburg_preview or args.local_preview
    if args.brandenburg_preview:
        manifest['regions'] = [row for row in manifest['regions'] if row['id'] == 'DE-BB' and row['ready']]
        manifest.pop('overview', None)
    if preview:
        version = quality.get('validated_local_version')
        regions = manifest['regions']
        if not regions or any(not row['ready'] or Path(row['root']).parent.name != version for row in regions):
            raise RuntimeError('Für das Prüfpaket fehlt ein lokal geprüfter Datenstand.')
        brandenburg = next((row for row in regions if row['id'] == 'DE-BB'), {})
        if not (brandenburg.get('districts') or brandenburg.get('districtIndex')):
            raise RuntimeError('Die Brandenburg-Kreise fehlen.')
        name = f'WohnRadiant-{"Brandenburg" if args.brandenburg_preview else "Deutschland"}-{version}'
    else:
        if not allowed:
            raise RuntimeError('Upload gesperrt. Siehe web/data/release-quality.json.')
        name = 'WohnRadiant-Upload'

    OUT.mkdir(exist_ok=True)
    archive = OUT/f'{name}.zip'
    with tempfile.TemporaryDirectory(prefix='.wohnradiant-', dir=OUT) as directory:
        staging = Path(directory)
        out = staging/'web'
        out.mkdir()
        assemble(out, manifest, args.brandenburg_preview)
        files = sorted(path for path in out.rglob('*') if path.is_file())
        archive_staging = staging/'package.zip'
        with zipfile.ZipFile(archive_staging, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as package:
            for file in files:
                package.write(file, file.relative_to(out))
        with archive_staging.open('rb') as stream:
            checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
        report = {
            'status': 'complete', 'mode': 'static', 'upload_allowed': allowed and not preview,
            'regions': [entry['id'] for entry in manifest['regions']], 'files': len(files),
            'uncompressed_bytes': sum(p.stat().st_size for p in files), 'archive_bytes': archive_staging.stat().st_size,
            'sha256': checksum,
            'category_count': len(json.loads((WEB/manifest['regions'][0]['root']/'report.json').read_bytes())['category_specs']),
        }
        archive_staging.replace(archive)
        if not preview:
            shutil.copytree(out, OUT/name, dirs_exist_ok=True)
        write_json(OUT/(f'{name}-manifest.json' if preview else 'upload-manifest.json'), report)
        print(json.dumps(report), flush=True)


def assemble(out, manifest, brandenburg_preview):
    # Copy only the allowlisted public application, active packages and licenses.
    for pattern in ['*.html','*.css','*.js']:
        for file in WEB.glob(pattern):
            if file.name=='app.js':continue
            shutil.copy2(file,out/file.name)
    for name in ['assets','vendor']:
        shutil.copytree(WEB/name,out/name,dirs_exist_ok=True)
    data=out/'data';data.mkdir(exist_ok=True)
    for name in ['germany.geojson','hospital-register-audit.json']:
        shutil.copy2(WEB/'data'/name,data/name)
    write_json(data/'germany.json', manifest)
    roots=[entry['root'] for entry in manifest['regions']]+[manifest['population']['root']]
    roots += [f'data/detail-100m/{entry["id"]}/' for entry in manifest['regions']]
    if manifest.get('overview',{}).get('ready'):roots.append(manifest['overview']['root'])
    for root in roots:
        source=(WEB/root).resolve()
        if not source.is_relative_to(WEB.resolve()):raise ValueError('Public data path outside web directory')
        shutil.copytree(source,out/root,dirs_exist_ok=True)
    for entry in manifest['regions']:
        if path := entry.get('districts'):
            source = (WEB/path).resolve()
            if not source.is_relative_to(WEB.resolve()):raise ValueError('Public data path outside web directory')
            (out/path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source,out/path)
        if index := entry.get('districtIndex'):
            folder=Path(index).parent
            source=(WEB/folder).resolve()
            if not source.is_relative_to(WEB.resolve()):raise ValueError('Public district path outside web directory')
            shutil.copytree(source,out/folder,dirs_exist_ok=True)
    if brandenburg_preview:
        restrict_to_brandenburg(out)
    (out/'runtime.json').write_text('{"mode":"static"}\n',encoding='utf-8')
    (out/'.htaccess').write_text('''DirectoryIndex index.html
<IfModule mod_mime.c>
AddType text/javascript .js .mjs
AddType application/json .json .geojson
AddType image/webp .webp
</IfModule>
<IfModule mod_headers.c>
Header set X-Content-Type-Options "nosniff"
Header set Referrer-Policy "no-referrer"
</IfModule>
''',encoding='utf-8')
if __name__=='__main__':main()
