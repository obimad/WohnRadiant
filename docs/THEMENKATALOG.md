# Themen und mögliche Untergliederungen für den Deutschland Atlas

Stand: 30. November 2026. Open Data hat kein einheitliches, quellenübergreifendes Schlagwortverzeichnis. Die folgende Auswahl verwendet typische OpenStreetMap-Schlüssel und zeigt ergänzende Fachquellen. Ein vorhandenes Tag beschreibt zunächst einen Eintrag; es garantiert keine Vollständigkeit, Aktualität, freie Kapazität oder Qualität.

Die bereits verfügbaren Erreichbarkeitsebenen stehen im Datenbericht der jeweils geladenen Region. Die übrigen Punkte sind mögliche Erweiterungen, keine Behauptung, dass ihre Daten schon vollständig importiert und geprüft wären. Nicht jede denkbare OSM-Unterkategorie ist sinnvoll als eigene Wohnort-Kennzahl.

## Im Atlas auswählbar

Aktuell sind 34 Ebenen angelegt: Krankenhäuser mit fünf Fachgebiets-Unterpunkten; Haus-, Kinder- und Zahnärzte sowie sieben weitere Arztfachrichtungen; Supermärkte; Kitas; alle Schulen, Grundschulen, Hauptschulen und Gymnasien; Restaurants/Gaststätten; Kinos; Bahnhöfe einschließlich S-Bahn; Badestellen, Schwimmbäder, Theater, Bowling-/Kegelbahnen, Baumärkte, Autohäuser, Kfz-Werkstätten, Tankstellen und E-Ladestandorte. Die Menüstruktur und die tatsächlichen regionalen Treffer stehen im jeweiligen Datenbericht. Fachgebiets-Tags werden nur bei ausdrücklicher Erfassung ausgewertet.

Zusätzlich lassen sich Windparks, einzelne Windräder und Solarparks als Umfeldinformation über die Karte legen. Sie verändern den kombinierten Erreichbarkeitswert nicht. Windpark-Relationen werden soweit möglich aus ihren Mitgliedsanlagen aufgelöst; Einzelanlagen bleiben ausdrücklich Einzelanlagen. Dach-PV wird nicht systematisch dargestellt.

Für die aktuelle Badestellenebene zählen `leisure=bathing_place`, `leisure=beach_resort` und ausdrücklich zum Schwimmen erfasste Strände. Ein bloßes `natural=beach` reicht nicht. Reine Wasserflächen mit `leisure=swimming_area` werden nicht als eigenständiger Landzugang geraten. Schwimmbäder beruhen auf `leisure=sports_centre` mit `sport=swimming`, Wasserparks sowie ausdrücklich zugänglichen Becken. Erkennbar private und Hotelpools werden ausgeschlossen. Badequalität und aktuelle Zugänglichkeit sind damit nicht amtlich bestätigt.

Die neuen Alltags-/Autoebenen verwenden `shop=doityourself`, `shop=car`, `shop=car_repair`, `amenity=fuel` und `amenity=charging_station`. Ausdrücklich private beziehungsweise gesperrte Angebote werden ausgeschlossen; eindeutig reine Fahrradladestellen mit `motorcar=no` zählen nicht als Auto-Ladeangebot. Die Karte liefert keine Live-Belegung oder garantierte Steckereignung.

### Medizinische Tags im derzeitigen Import

Die folgende Tabelle beschreibt die im Projekt verwendete Zuordnung von `healthcare:speciality` beziehungsweise ersatzweise `speciality`. Ein ausdrücklich als Krankenhaus erfasster Standort erhält den passenden Klinik-Unterpunkt; eine ausdrücklich als Arzt-/Klinikstandort erfasste Einrichtung wird der passenden Praxiskategorie zugeordnet. Fachgebiet und Behandlungsmöglichkeit sind unterschiedliche Angaben.

| Unterpunkt | Ausgewertete Werte / zusätzliche Erkennung |
|---|---|
| Hausärzte | `general`, `general_practice`, `general_medicine`, `family_medicine`; auch `doctor=general` bei einem Arztstandort |
| Kinderärzte | `paediatrics`, `pediatrics`, `paediatric`, `pediatric` |
| Zahnärzte | `dentistry`; auch `amenity=dentist` oder `healthcare=dentist` |
| Kardiologie / Herz | `cardiology`, `cardiac_surgery`, `cardiovascular_surgery` |
| Orthopädie / Unfallchirurgie | `orthopaedics`, `orthopedics`, `orthopaedic_surgery`, `trauma`, `traumatology` |
| Chirurgie in Kliniken | `surgery`, `general_surgery` |
| Neurologie / Neurochirurgie | `neurology`, `neurosurgery` |
| Kinder-/Jugendmedizin in Kliniken | pädiatrische Werte, außerdem `paediatric_surgery` |
| Augenheilkunde | `ophthalmology` |
| HNO | `otolaryngology`, `otorhinolaryngology`, `ent` |
| Frauenheilkunde | `gynaecology`, `gynecology`, `obstetrics`, `gynaecology_and_obstetrics` |
| Hautheilkunde | `dermatology` |

Das ist der gegenwärtige Projektkatalog, kein vollständiges Verzeichnis aller in OSM denkbaren Fachrichtungen. Neue Unterpunkte brauchen eine ausdrücklich definierte Zuordnung und eine Prüfung ihrer Datenabdeckung.

## Gesundheit und Versorgung

| Untergliederung | Typische OSM-Grundlage | Einordnung |
|---|---|---|
| Krankenhäuser | `amenity=hospital`, `healthcare=hospital` | Akutversorgung und konkrete Leistungen zusätzlich belegen. |
| Krankenhaus-Fachgebiete | `healthcare:speciality` | Kardiologie, Herzchirurgie, Orthopädie, Chirurgie, Neurologie, Kinderheilkunde; Angaben sehr lückenhaft. |
| Haus-, Kinder- und Fachärzte | `healthcare=doctor`, `amenity=doctors`, `healthcare:speciality` | Fachrichtung ausdrücklich zuordnen; fehlende Fachrichtung nicht raten. |
| Zahnärzte | `amenity=dentist`, `healthcare=dentist` | Kieferorthopädie bei expliziter Spezialisierung. |
| Apotheken | `amenity=pharmacy` | Öffnungszeiten und Notdienst brauchen zusätzliche, aktuelle Angaben. |
| Gesundheitszentren, Ambulanzen | `healthcare=centre`, `healthcare=clinic`, `amenity=clinic` | Leistungsumfang nicht aus dem Gebäudenamen ableiten. |
| Physiotherapie | `healthcare=physiotherapist` | Erfasste Standorte, keine Terminverfügbarkeit. |
| Psychotherapie | `healthcare=psychotherapist`, passende Fachrichtung | Beruf und Leistungsangebot prüfen. |
| Pflege und betreutes Wohnen | `amenity=social_facility`, `social_facility=*`, `social_facility:for=*` | Pflegeart und Kapazitäten brauchen Fachregister. |
| Tierärzte | `amenity=veterinary` | Von humanmedizinischen Angeboten getrennt. |

Für belastbare Klinikleistungen kommen die [G-BA-Qualitätsberichte](https://www.g-ba.de/themen/qualitaetssicherung/datenerhebung-zur-qualitaetssicherung/datenerhebung-qualitaetsbericht/) und zulässig nutzbare Fachregister infrage. Eine Entfernung zu einer Orthopädie belegt keine angebotene Schulteroperation.

## Bildung und Betreuung

| Untergliederung | Typische OSM-Grundlage | Einordnung |
|---|---|---|
| Kitas, Kindergärten | `amenity=kindergarten` | Altersgruppen, Betreuungskonzept und freie Plätze ergänzen. |
| Weitere Kinderbetreuung | `amenity=childcare` | Betreuungsart unterscheiden. |
| Alle Schulen | `amenity=school` | Institutionen können mehrere Standorte und Stufen haben. |
| Grundschule / Primarstufe | `isced:level=1`, explizite Schulform | Kombinierte Schulen können mehrere Stufen anbieten. |
| Haupt-, Real-, Gesamt-, Ober-, Förder- und Gemeinschaftsschulen | `school=*`, `school:de=*`, explizite Bezeichnung | Bundeslandspezifische Schulformen beachten. |
| Gymnasien | explizite Schulform oder eindeutige Bezeichnung | Oberstufe allein belegt kein Gymnasium. |
| Berufsschulen | Schulart, teilweise `amenity=college` | Klassifikation mit Schulverzeichnissen abgleichen. |
| Hochschulen | `amenity=university`, `amenity=college` | Campus und Fachstandorte unterscheiden. |
| Bibliotheken | `amenity=library` | Öffentlich zugängliche und interne Bibliotheken trennen. |
| Musik- und Sprachschulen | `amenity=music_school`, `amenity=language_school` | Angebotsart, Zugänglichkeit und tatsächliche Tätigkeit prüfen. |

Schulnähe misst Erreichbarkeit, keine Unterrichtsqualität oder Aufnahmeberechtigung. Amtliche Schulverzeichnisse und Kita-Daten der Länder sind zusätzliche Quellen, jeweils mit eigenem Datenmodell und eigener Lizenz. Zur OSM-Einordnung siehe [Schulen](https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dschool) und [ISCED-Stufen](https://wiki.openstreetmap.org/wiki/Key:isced:level).

## Einkauf und täglicher Bedarf

| Untergliederung | Typische OSM-Grundlage |
|---|---|
| Supermärkte und Discounter | `shop=supermarket` |
| Kleine Lebensmittelgeschäfte | `shop=convenience`, `shop=general` |
| Bäcker, Metzger, Obst und Gemüse | `shop=bakery`, `shop=butcher`, `shop=greengrocer` |
| Hofläden | `shop=farm` |
| Wochenmärkte | `amenity=marketplace`; Markttage ergänzen |
| Drogerien | `shop=chemist` |
| Optiker, Hörgeräte | `shop=optician`, `shop=hearing_aids` |
| Bekleidung, Schuhe, Bücher | `shop=clothes`, `shop=shoes`, `shop=books` |
| Baumärkte, Gartencenter | `shop=doityourself`, `shop=garden_centre` |
| Fahrradläden und Reparatur | `shop=bicycle`, `service:bicycle:*` |
| Postfilialen, Briefkästen, Paketstationen | `amenity=post_office`, `amenity=post_box`, `amenity=parcel_locker` |
| Banken und Geldautomaten | `amenity=bank`, `amenity=atm` |
| Trinkwasser und öffentliche Toiletten | `amenity=drinking_water`, `amenity=toilets` |

Siehe [OSM Shop](https://wiki.openstreetmap.org/wiki/Key:shop). Öffnungszeiten, Wochenmarkttage und öffentlich zugängliche Angebote unterscheiden sich erheblich; ein Standort allein bedeutet nicht, dass er aktuell geöffnet ist.

## Mobilität

| Untergliederung | Typische OSM-Grundlage und Ergänzung |
|---|---|
| Eisenbahn und S-Bahn | `railway=station`, `railway=halt`; Modi und regelmäßige Bedienung prüfen |
| U-Bahn und Straßenbahn | Modus-Tags, `railway=tram_stop`, Haltestellenrelationen |
| Bushaltestellen | `highway=bus_stop`, `public_transport=platform` |
| Bus-/Bahntakt und Betriebszeiten | GTFS-Fahrplandaten, nicht bloß Haltestellenentfernung |
| Umsteigeverbindungen und Pendelzeit | Fahrplanrouting mit Datum, Uhrzeit und Fußwegen |
| Fähranleger und Fähren | `amenity=ferry_terminal`, `route=ferry` |
| Parkplätze und Parkhäuser | `amenity=parking`, `parking=*` |
| Park-and-Ride | `park_ride=*` in Verbindung mit Parkplatzdaten |
| Fahrradabstellplätze | `amenity=bicycle_parking` |
| Leihräder und Carsharing | `amenity=bicycle_rental`, `amenity=car_sharing` |
| E-Ladepunkte | `amenity=charging_station`; Anschlüsse, Zugang und Leistung ergänzen |
| Tankstellen | `amenity=fuel` |
| Rad- und Wanderverbindungen | Wege und Routenrelationen; Zugangsregeln beachten |

Fahrpläne beispielsweise über [VBB Open Data](https://unternehmen.vbb.de/en/digital-services/datasets/), deutschlandweite Angebote und ihre Lizenzen getrennt prüfen. Nahe am Bahnhof ist nicht gleichbedeutend mit einem dichten Takt oder direkter Verbindung zum Arbeitsplatz.

## Kultur, Gastronomie und Freizeit

| Untergliederung | Typische OSM-Grundlage |
|---|---|
| Restaurants und Gaststätten | `amenity=restaurant`, ergänzend `cuisine=*` |
| Cafés und Eisdielen | `amenity=cafe`, `amenity=ice_cream` |
| Kneipen und Bars | `amenity=pub`, `amenity=bar` |
| Imbisse und Schnellgastronomie | `amenity=fast_food` |
| Kinos | `amenity=cinema` |
| Theater und Kulturzentren | `amenity=theatre`, `amenity=arts_centre` |
| Museen und Galerien | `tourism=museum`, `tourism=gallery` |
| Veranstaltungs- und Gemeinschaftshäuser | `amenity=events_venue`, `amenity=community_centre` |
| Sportzentren, Fitness, Hallen | `leisure=sports_centre`, `leisure=fitness_centre`, `sport=*` |
| Sportplätze und Stadien | `leisure=pitch`, `leisure=stadium`, `sport=*` |
| Schwimmbäder | `leisure=swimming_pool`; öffentliche Zugänglichkeit prüfen |
| Spielplätze | `leisure=playground` |
| Parks und Gärten | `leisure=park`, `leisure=garden` |
| Badestellen und Strände | `leisure=swimming_area`, `natural=beach`; amtliche Badestellen separat |
| Wanderziele und Aussichtspunkte | `tourism=viewpoint`, Wege und Tourismusdaten |
| Picknick- und Rastplätze | `tourism=picnic_site`, `amenity=shelter`, weitere Zugangsmerkmale |
| Hotels, Pensionen und Camping | `tourism=hotel`, `tourism=guest_house`, `tourism=camp_site` |

Grundlagen: [Amenity](https://wiki.openstreetmap.org/wiki/Key:amenity), [Leisure](https://wiki.openstreetmap.org/wiki/Key:leisure), [Tourism](https://wiki.openstreetmap.org/wiki/Key:tourism). Ein privater Pool oder Hotelpark darf nicht als öffentliches Freizeitangebot zählen.

## Öffentliche Dienste, Umwelt und Wohnen

| Untergliederung | Mögliche Grundlage |
|---|---|
| Feuerwehr, Rettungswachen, Polizei | `amenity=fire_station`, `emergency=ambulance_station`, `amenity=police`; Entfernung ist keine Einsatz- oder Hilfsfrist |
| Bürgerbüros und Verwaltung | `amenity=townhall`, `office=government` |
| Recyclinghöfe und Sammelstellen | `amenity=recycling`, `recycling_type=*` |
| Breitband und Mobilfunk | Fachdatensätze der zuständigen Stellen; Funkmastnähe belegt keine Empfangsqualität |
| Lärm und Luftqualität | Amtliche Mess- und Modellflächen; eigene rasterbasierte Methode |
| Hochwasser und Gefahren | Amtliche Gefahrenkarten mit Szenario und Stand |
| Naturschutz und Landschaft | Schutzgebiete, Landbedeckung, amtliche Umweltinformationen |
| Einwohner, Alter, Haushalte | Zensus-/Statistikdaten; Bezugsjahr und Geheimhaltung beachten |
| Wohnkosten, Leerstand, Bausubstanz | Geeignete Statistik- und Marktdaten; Angebotsmieten sind keine vollständigen Bestandsmieten |

Diese Themen lassen sich nicht alle durch die gleiche Entfernungsmethode beschreiben. Umweltwerte, Netzabdeckung, Fahrplantakte und Kapazitäten benötigen eigene Kennzahlen.

## Zusätzliche Filterdimensionen

Zu vielen Angeboten lassen sich, soweit vorhanden und passend lizenziert, weitere Merkmale auswerten: `wheelchair=*`, `access=*`, `opening_hours=*`, `fee=*`, `operator=*`, `capacity=*`, `age_group=*`, `sport=*`, `cuisine=*`, Anschlüsse und Ladeleistung, Sprache und Fachrichtung. Fehlende Angaben bleiben unbekannt. Frei zugängliche Daten dürfen nicht mit beliebig frei nachnutzbaren Daten gleichgesetzt werden.

## Kombination für die Wohnortsuche

Ein sinnvoller Anfang ist ein transparenter Erreichbarkeitsvergleich statt einer allgemeinen Lebensqualitätsnote:

1. Angebote mehrfach auswählen und je Angebot eine maximale Entfernung festlegen.
2. Standard: Alle gewählten Grenzwerte müssen erfüllt sein. Ein sehr naher Supermarkt darf einen viel zu weit entfernten Arzt nicht verdecken.
3. Alternativen wie Grundschule ODER Gymnasium bilden auf Wunsch eine eigene Gruppe. Andere Anforderungen werden damit anschließend per UND kombiniert.
4. Pro Rasterzelle den am stärksten ausgeschöpften Grenzwert darstellen. Bis 100 Prozent sind alle Anforderungen erfüllt; darüber scheitert mindestens eine Anforderung.
5. Fehlende Daten bleiben als unbekannt markiert. Die Karte darf daraus weder perfekte Versorgung noch ein bestätigtes Fehlen machen.

Gewichtete Mittelwerte können später eine bewusst andere Fragestellung beantworten: Kompromisse zwischen Angeboten. Sie werden nicht stillschweigend als strenge Schnittmenge ausgegeben.
