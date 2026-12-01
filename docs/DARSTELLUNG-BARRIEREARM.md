# Barriereärmere Kartendarstellung

Stand: 30. November 2026. Die bisherige Rot-Grün-Darstellung wurde für sämtliche 22 Ebenen ersetzt. Ziel sind besser unterscheidbare Werte für Menschen mit eingeschränktem Farbsehen und ergänzende Zahlen- und Forminformationen.

## Änderungen

- Sieben diskrete Klassen aus der **Cividis**-Skala, von dunkelblau nach hellgelb. Die relative Helligkeit nimmt von Klasse zu Klasse zu. Verwendet werden sieben feste, aus der lokal vorhandenen Matplotlib-Farbskala entnommene Farben; es entsteht keine neue Laufzeitabhängigkeit von Matplotlib. Hintergrund: [Matplotlib zur Wahl von Farbskalen](https://matplotlib.org/stable/users/explain/colors/colormaps.html).
- Die Legende enthält pro Klasse eine Nummer und einen expliziten Wertebereich. Die schwarzen oder weißen Klassenzahlen werden anhand des jeweiligen Hintergrunds ausgewählt. Die gemessenen Kontrastverhältnisse der sieben Zahlen liegen zwischen **5,03:1 und 16,81:1**.
- Fehlende Berechnungen werden grau-weiß diagonal schraffiert. Außenbereiche bleiben transparent. Datenlücken sind damit zusätzlich durch ein Muster gekennzeichnet.
- Beschriftungen, Bedienelemente und Fokusmarkierungen haben stärkere Kontraste. Die Auswahl wird zusätzlich durch Häkchen und Rahmen sichtbar. Die Zustände bleiben über `aria-pressed` beziehungsweise native Formularelemente erkennbar; dekorative Häkchen verändern die zugänglichen Beschriftungen nicht.
- Die neue Schaltfläche **Kartenmitte prüfen** ist per Tastatur erreichbar und auslösbar. Nach einer Suche oder dem Verschieben der Karte lässt sich so der Punktwert numerisch abfragen. Die Karte zeigt den konkreten Punktwert bereits als Meter/Kilometer oder Minuten an; Raster- und Punktwert können wegen der räumlichen Auflösung voneinander abweichen.
- Auf kleinen Bildschirmen steht die größere Legende unterhalb der Karte. Eine reduzierte Auswahl wichtiger Ortsbeschriftungen vermeidet übermäßige Überlagerungen.
- Standarddeckkraft ist 100 Prozent, sodass Karten- und Legendenfarben übereinstimmen. Die Deckkraft bleibt einstellbar.

Die Orientierung an Zahlen, Formen und Mustern folgt dem Grundsatz, Information nicht ausschließlich über Farbe zu vermitteln. Siehe [W3C: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html). Für die Klassenzahlen wird der in [W3C: Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) beschriebene Wert von 4,5:1 für normalen Text überschritten. Diese Einzelprüfungen sind kein Nachweis vollständiger WCAG-Konformität.

## Technische und visuelle Prüfung

- Alle 22 Rasterbilder ausschließlich aus den gespeicherten numerischen Feldern neu erzeugt. Ein SHA-256-Vergleich bestätigt, dass `data/processed/route_fields.npz` dabei unverändert blieb.
- **31 Python-Testfälle und drei JavaScript-Tests bestanden.** Geprüft werden unter anderem zunehmende Helligkeit, sieben Klassen, vollständig deckende Klassenfarben, transparente Außenbereiche, Muster statt einer normalen Datenklasse bei fehlenden Werten sowie numerische Legendenbereiche und Textkontrast.
- Erfolgreicher Browsertest aller 22 Ebenen mit Punktabfragen, Suche, Menüs, Einheiten und Datenhinweisen. Die neue Kartenmittenabfrage wurde durch Fokus und Enter ausgelöst. Keine Browserfehler oder externen Laufzeitanfragen im erfolgreichen Durchlauf.
- Desktop- und Handyansichten kontrolliert. Ein während der Größenänderung gefundenes Darstellungsproblem wurde durch explizite Größenanpassung und Prüfung des Renderabschlusses behoben. Die normalen Desktop- und mobilen Screenshots wurden zusätzlich auf tatsächlich vorhandene Kartenflächen geprüft.
- Zusätzliche Screenshots mit Chromiums Simulation von **Deuteranopie**, **Protanopie** und **Achromatopsie/Graustufen** erstellt und betrachtet. Die Simulation unterstützt die Kontrolle; individuelle Wahrnehmung und Lesbarkeit müssen sich weiterhin in der Nutzung bestätigen.

Aktuelle Nachweise: `docs/browser-check.json` und die Screenshots `desktop-rail_station.png`, `farbsehen-deuteranopia.png`, `farbsehen-protanopia.png`, `farbsehen-achromatopsia.png`, `mobil-medical.png`, `mobil-everyday.png`, `mobil-mobility.png`.

Die Anpassung betrifft die Darstellung und Bedienung. Datenbestand, Zielzuordnung, Rasterauflösung und Modellgrenzen bleiben bestehen.
