"""Gemeinsamer Kategorienvertrag für Import, Berechnung, API und Oberfläche."""


def category(label, singular, parent, description, icon, measure="distance"):
    group = {"hospital": "medical", "doctors": "medical", "supermarket": "everyday", "daycare": "everyday", "schools": "everyday", "restaurant":"everyday", "cinema":"leisure", "bathing":"leisure", "swimming_pool":"leisure", "theatre":"leisure", "bowling":"leisure", "diy":"everyday", "cars":"mobility", "fuel":"mobility", "charging":"mobility", "rail": "mobility"}[parent]
    return {"label": label, "singular": singular, "parent": parent, "group": group, "description": description, "icon": icon, "measure": measure}


SPECIALTIES = {
    "cardiology": {"cardiology", "cardiac_surgery", "cardiovascular_surgery"},
    "orthopedics": {"orthopaedics", "orthopedics", "orthopaedic_surgery", "trauma", "traumatology"},
    "surgery": {"surgery", "general_surgery"},
    "neurology": {"neurology", "neurosurgery"},
    "pediatrics": {"paediatrics", "pediatrics", "paediatric", "pediatric", "paediatric_surgery"},
    "ophthalmology": {"ophthalmology"},
    "ent": {"otolaryngology", "otorhinolaryngology", "ent"},
    "gynecology": {"gynaecology", "gynecology", "obstetrics", "gynaecology_and_obstetrics"},
    "dermatology": {"dermatology"},
}

GROUPS = {"medical": "Medizin", "everyday": "Alltag & Bildung", "mobility": "Mobilität", "leisure":"Freizeit & Kultur"}
FAMILIES = {
    "hospital": {"label": "Krankenhäuser", "subtitle": "Nach Fachgebiet auswählen", "group": "medical", "icon": "hospital"},
    "doctors": {"label": "Arztpraxen", "subtitle": "Haus-, Kinder-, Zahn- und Fachärzte", "group": "medical", "icon": "cross"},
    "supermarket": {"label": "Supermärkte", "subtitle": "Lebensmittel einkaufen", "group": "everyday", "icon": "shop"},
    "daycare": {"label": "Kindertagesstätten", "subtitle": "Kitas und Kinderbetreuung", "group": "everyday", "icon": "child"},
    "schools": {"label": "Schulen", "subtitle": "Alle Schulen, Grundschulen, Gymnasien", "group": "everyday", "icon": "school"},
    "rail": {"label": "Bahnhöfe", "subtitle": "Eisenbahn und S-Bahn", "group": "mobility", "icon": "rail"},
    "restaurant": {"default":"gastronomy", "label": "Gastronomie", "subtitle": "Restaurants, Cafés, Eis und mehr", "group": "everyday", "icon": "shop"},
    "cinema": {"label": "Kinos", "subtitle": "Film und Kultur", "group": "leisure", "icon": "info"},
    "bathing":{"label":"Badestellen","subtitle":"Erfasste Badeplätze an Naturgewässern","group":"leisure","icon":"water"},
    "swimming_pool":{"label":"Schwimmbäder","subtitle":"Hallen-, Frei- und Erlebnisbäder","group":"leisure","icon":"water"},
    "theatre":{"label":"Theater","subtitle":"Bühnen und Aufführungsorte","group":"leisure","icon":"info"},
    "bowling":{"label":"Bowling & Kegeln","subtitle":"Bowlingbahnen und Kegelangebote","group":"leisure","icon":"info"},
    "diy":{"label":"Baumärkte","subtitle":"Heimwerken und Baubedarf","group":"everyday","icon":"shop"},
    "cars":{"label":"Auto & Werkstatt","subtitle":"Autohäuser und Reparatur","group":"mobility","icon":"car"},
    "fuel":{"label":"Tankstellen","subtitle":"Erfasste Tankstellen","group":"mobility","icon":"car"},
    "charging":{"label":"E-Ladesäulen","subtitle":"Ladeangebote für Elektroautos","group":"mobility","icon":"charge"},
}

CATALOG = {
    "hospital": category("Alle Krankenhäuser", "Krankenhaus", "hospital", "Erfasste Krankenhausstandorte. Kein Nachweis einer allgemeinen Akut- oder Notfallversorgung.", "hospital"),
    "hospital_cardiology": category("Herz / Kardiologie", "Herz-/Kardiologiestandort", "hospital", "Nur ausdrücklich erfasste Kardiologie oder Herzchirurgie. Kein vollständiges Klinik-Fachabteilungsverzeichnis.", "hospital"),
    "hospital_orthopedics": category("Orthopädie / Unfallchirurgie", "Orthopädie-/Unfallchirurgiestandort", "hospital", "Explizite orthopädische oder traumatologische Fachrichtung. Das belegt noch keine bestimmte Schulteroperation.", "hospital"),
    "hospital_surgery": category("Chirurgie", "Chirurgiestandort", "hospital", "Krankenhäuser mit ausdrücklich erfasster chirurgischer Fachrichtung.", "hospital"),
    "hospital_neurology": category("Neurologie / Neurochirurgie", "Neurologiestandort", "hospital", "Krankenhäuser mit ausdrücklich erfasster neurologischer oder neurochirurgischer Fachrichtung.", "hospital"),
    "hospital_pediatrics": category("Kinder- und Jugendmedizin", "kinderklinischen Standort", "hospital", "Krankenhäuser mit ausdrücklich erfasster kinderärztlicher Fachrichtung.", "hospital"),
    "gp": category("Hausarztpraxen", "Hausarztpraxis", "doctors", "Standorte mit ausdrücklich erfasster allgemeinmedizinischer Fachrichtung.", "cross"),
    "pediatric": category("Kinderarztpraxen", "Kinderarztpraxis", "doctors", "Standorte mit ausdrücklich erfasster kinderärztlicher Fachrichtung.", "child"),
    "dentist": category("Zahnarztpraxen", "Zahnarztpraxis", "doctors", "Als Zahnmedizin erfasste Praxen. Keine Aussage zu freien Terminen.", "cross"),
    "cardiology": category("Kardiologie", "kardiologischen Praxis", "doctors", "Arztstandorte mit ausdrücklich erfasster Kardiologie.", "cross"),
    "orthopedics": category("Orthopädie", "orthopädischen Praxis", "doctors", "Arztstandorte mit ausdrücklich erfasster Orthopädie oder Traumatologie.", "cross"),
    "ophthalmology": category("Augenheilkunde", "Augenarztpraxis", "doctors", "Arztstandorte mit ausdrücklich erfasster Augenheilkunde.", "cross"),
    "ent": category("Hals, Nase, Ohren", "HNO-Praxis", "doctors", "Arztstandorte mit ausdrücklich erfasster HNO-Heilkunde.", "cross"),
    "gynecology": category("Frauenheilkunde", "gynäkologischen Praxis", "doctors", "Arztstandorte mit ausdrücklich erfasster Frauenheilkunde oder Geburtshilfe.", "cross"),
    "dermatology": category("Hautheilkunde", "Hautarztpraxis", "doctors", "Arztstandorte mit ausdrücklich erfasster Dermatologie.", "cross"),
    "neurology": category("Neurologie", "neurologischen Praxis", "doctors", "Arztstandorte mit ausdrücklich erfasster neurologischer Fachrichtung.", "cross"),
    "supermarket": category("Supermärkte", "Supermarkt", "supermarket", "Als Supermarkt erfasste Geschäfte; kleine Läden und Drogerien werden nicht automatisch mitgezählt.", "shop"),
    "daycare": category("Kindertagesstätten", "Kindertagesstätte", "daycare", "Erfasste Kitas und Kinderbetreuungsangebote. Keine Aussage zu freien Plätzen oder Altersgruppen.", "child"),
    "school": category("Alle Schulen", "Schulstandort", "schools", "Alle als Schule erfassten Standorte, unabhängig von der Schulform.", "school"),
    "primary_school": category("Grundschulen", "Grundschule", "schools", "Primarstufe aus Schulform, ISCED-Stufe 1 oder ausdrücklicher Grundschulbezeichnung. Kombinierte Schulen können enthalten sein.", "school"),
    "gymnasium": category("Gymnasien", "Gymnasium", "schools", "Explizite Schulform oder Bezeichnung Gymnasium. Eine Oberstufe allein reicht nicht zur Zuordnung.", "school"),
    "main_school": category("Hauptschulen", "Hauptschule", "schools", "Explizite Schulform oder Bezeichnung Hauptschule. Sekundarstufe allein ist kein Nachweis dieser Schulform.", "school"),
    "restaurant": category("Restaurants & Gaststätten", "Restaurant", "restaurant", "Als Restaurant erfasste gastronomische Betriebe. Keine Bewertung von Qualität, Preis oder Öffnungszeit.", "shop"),
    "cinema": category("Kinos", "Kino", "cinema", "Erfasste Kinostandorte; Programme und Vorstellungszeiten werden nicht ausgewertet.", "info"),
    "rail_station": category("Bahnhöfe", "Bahnhof / Eisenbahnhaltepunkt", "rail", "Eisenbahn und S-Bahn; reine U-Bahn- und explizite Spielbahnstationen sind ausgeschlossen. Zugtakt und aktuelle Bedienung sind noch nicht geprüft.", "rail"),
    "bathing":category("Badestellen","Badestelle","bathing","Explizite Badeplätze, Strandbäder oder zum Schwimmen erfasste Strände. Kein amtlicher Nachweis von Badegewässerqualität oder Sicherheit.","water"),
    "swimming_pool":category("Schwimmbäder","Schwimmbad","swimming_pool","Schwimmsportzentren, Wasserparks und ausdrücklich zugängliche Becken. Private und erkennbare Hotelpools werden ausgeschlossen; Öffnungszeiten sind nicht geprüft.","water"),
    "theatre":category("Theater","Theater","theatre","Als Theater erfasste Aufführungsorte. Keine Aussage über Spielplan oder Öffnungszeiten.","info"),
    "bowling":category("Bowling- und Kegelbahnen","Bowling-/Kegelstandort","bowling","Explizite Bowlingzentren und Angebote für 10-Pin-Bowling oder 9-Pin-Kegeln.","info"),
    "diy":category("Baumärkte","Baumarkt","diy","Als Baumarkt erfasste Geschäfte; keine automatische Zuordnung kleiner Eisenwarenläden.","shop"),
    "car_dealer":category("Autohäuser","Autohaus","cars","Als Autohandel erfasste Standorte, einschließlich Gebrauchtwagenhandel.","car"),
    "car_repair":category("Kfz-Werkstätten","Kfz-Werkstatt","cars","Explizit als Autoreparatur erfasste Werkstätten. Keine automatische Ableitung aus einem Autohaus.","car"),
    "fuel":category("Tankstellen","Tankstelle","fuel","Erfasste Tankstellen ohne ausdrücklich privaten oder gesperrten Zugang.","car"),
    "charging":category("E-Ladesäulen","E-Ladestandort","charging","Erfasste Ladestandorte für Elektroautos, ohne ausdrücklich privaten oder reinen Fahrradzugang. Keine Live-Belegung, Tarif- oder Kompatibilitätsgarantie.","charge"),
    "hospital_mental":category("Psychiatrie / Psychosomatik","psychiatrischen Krankenhausstandort","hospital","Ausdrücklich als Krankenhaus mit psychiatrischer oder psychosomatischer Fachrichtung erfasst. Reine Reha-Einrichtungen werden getrennt behandelt.","hospital"),
    "gastronomy":category("Alle Gastronomieangebote","Gastronomiestandort","restaurant","Gemeinsame Ansicht der erfassten Restaurants, Cafés, Eisdielen, Imbisse, Kneipen, Bars, Biergärten und Foodcourts.","shop"),
    "cafe":category("Cafés","Café","restaurant","Als Café erfasste Angebote. Küchenrichtung und Öffnungszeiten soweit ausdrücklich eingetragen.","shop"),
    "ice_cream":category("Eisdielen","Eisdiele","restaurant","Als Eisdiele, Eisgeschäft oder ausdrücklich als Eiscafé erfasste Standorte. Keine Zuordnung allein aus dem Namen.","shop"),
    "fast_food":category("Imbisse / Fast Food","Imbiss","restaurant","Als Fast-Food-Angebot erfasste Imbisse. Keine Bewertung der Qualität oder Öffnungszeit.","shop"),
    "pub":category("Kneipen / Pubs","Kneipe","restaurant","Ausdrücklich als Pub oder Kneipe erfasste Betriebe.","shop"),
    "bar":category("Bars","Bar","restaurant","Ausdrücklich als Bar erfasste Betriebe.","shop"),
    "biergarten":category("Biergärten","Biergarten","restaurant","Eigenständige Biergärten und Gastronomiebetriebe mit ausdrücklich erfasstem Biergarten.","shop"),
    "food_court":category("Foodcourts","Foodcourt","restaurant","Erfasste gemeinschaftliche Essbereiche mit mehreren Gastronomieangeboten.","shop"),
}
