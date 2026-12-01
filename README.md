# WohnRadiant

WohnRadiant ist ein Atlas zur Erreichbarkeit von Angeboten im Wohnumfeld. Die Deutschlandübersicht zeigt die Bevölkerungsdichte. Landesansichten kombinieren Entfernungen etwa zu Arztpraxen, Schulen, Bahnhöfen und Badestellen. In allen Ländern lässt sich die Darstellung auf einen Landkreis, eine kreisfreie Stadt oder einen Stadtbezirk eingrenzen.

Die Landesansicht verwendet ein 1-km-Raster. Beim Hineinzoomen lädt der Browser einen Ausschnitt im 100-m-Raster. Berechnungen verwenden den erfassten Wegenetz- und Standortbestand. Land- und Kreisgrenzen sperren den Weg zum nächsten Angebot nicht ab.

## Lokal starten

Python 3.13 und die Abhängigkeiten aus `requirements.txt` installieren. Die Rohquellen und erzeugten Kartenpakete sind separat zu beziehen beziehungsweise lokal aufzubereiten.

| Quelle | Erwarteter Pfad |
|---|---|
| [Geofabrik Deutschland](https://download.geofabrik.de/europe/germany.html) | `data/raw/germany/germany.osm.pbf` |
| [Geofabrik Brandenburg](https://download.geofabrik.de/europe/germany/brandenburg.html) | `data/raw/brandenburg.osm.pbf` |
| [Zensus 2022, Bevölkerungszahl im 1-km-Raster](https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Bevoelkerung/Zensus2022/_inhalt.html) | `data/raw/population/Zensus2022_Bevoelkerungszahl.zip` |
| [Amtliches Krankenhausverzeichnis 2024](https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Gesundheit/Krankenhaeuser/Publikationen/Downloads-Krankenhaeuser/krankenhausverzeichnis-3500100247005.html) | `data/raw/hospitals/destatis-2024.xlsx` |

Für die Prüfung von Fremdfeldern `WOHNRADIANT_INPUT_SANITIZER` auf den absoluten Pfad zu einem lokal vertrauenswürdigen Python-Skript setzen. Die Schnittstelle umfasst `bereinigen(text)` und `trigger_markieren(text)`. `scripts/check_inputs.py` verwendet zusätzlich `rahmen(felder, session_id)`. Diese externe Komponente ist getrennt vom Projekt zu installieren.

```text
python -m pip install -r requirements.txt openpyxl
python scripts/import_germany.py
python scripts/import_energy.py
python scripts/build_germany.py
python scripts/build_population.py
python scripts/build_districts.py --nationwide
python scripts/build_atlas_display.py
python scripts/export_energy.py
python scripts/audit_hospitals.py
python scripts/serve.py --port 8765
```

Die Aufbereitung benötigt mehrere Gigabyte Speicherplatz. Die Startseite ist danach unter `http://127.0.0.1:8765/` erreichbar. Der optionale statische Export verwendet die vorberechneten Details von `python scripts/build_static_detail.py`. Der Export liest die lokale Datenfreigabe aus `web/data/release-quality.json`. Vor einer eigenen Veröffentlichung die Vorlagen für Impressum und Datenschutz ausfüllen.

## Prüfen

`python -m pytest tests -q` prüft die Datenlogik. `node --test tests/*.test.mjs` prüft die Browserlogik ohne Kartendownload. [Themenkatalog](docs/THEMENKATALOG.md) · [Barrierearme Darstellung](docs/DARSTELLUNG-BARRIEREARM.md).

## Lizenzen

- Eigener Quellcode und eigene Oberflächengestaltung stehen unter der [MIT-Lizenz](LICENSE).
- OpenStreetMap-Daten und daraus abgeleitete Datenbestände unterliegen den [OSM-Lizenzbedingungen](https://www.openstreetmap.org/copyright). Die dazugehörigen Kartenhinweise bleiben sichtbar.
- Die Bevölkerungsdaten behalten die Quellenangabe und Lizenz des Zensus. Das Krankenhausverzeichnis wird unter den Bedingungen des amtlichen Verzeichnisses verwendet.
- Die mitgelieferte MapLibre-Version hat eine [eigene Lizenz](web/vendor/maplibre-LICENSE.txt).
