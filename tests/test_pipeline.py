import numpy as np
import pytest

from scripts import domain


def feature(name):
    result = getattr(domain, name, None)
    assert callable(result), f"Fachfunktion {name} fehlt"
    return result


def test_specialties_are_explicit_and_can_overlap():
    classify = feature("classify")
    assert classify({"amenity": "doctors"}) == ["unclassified"]
    assert classify({"healthcare": "doctor", "healthcare:speciality": "general;paediatrics"}) == ["gp", "pediatric"]
    assert classify({"healthcare": "doctor", "healthcare:speciality": "cardiology"}) == ["cardiology"]
    assert classify({"amenity": "pharmacy"}) == []


def test_hospital_is_separate_from_clinic_and_rehabilitation():
    classify = feature("classify")
    assert classify({"amenity": "hospital"}) == ["hospital"]
    assert classify({"amenity": "clinic"}) == ["other"]
    assert classify({"amenity": "hospital", "healthcare:speciality": "psychiatry"}) == ["hospital","hospital_mental"]
    assert classify({"amenity": "hospital", "healthcare:speciality": "rehabilitation"}) == ["specialized"]
    assert classify({"amenity": "doctors", "disused": "yes"}) == []

@pytest.mark.parametrize('tags,expected',[
    ({'amenity':'cafe'},['gastronomy','cafe']),
    ({'amenity':'cafe','cuisine':'ice_cream'},['gastronomy','cafe','ice_cream']),
    ({'shop':'ice_cream'},['gastronomy','ice_cream']),
    ({'amenity':'pub','biergarten':'yes'},['gastronomy','pub','biergarten']),
    ({'amenity':'bar'},['gastronomy','bar']),
    ({'amenity':'fast_food'},['gastronomy','fast_food']),
    ({'amenity':'food_court'},['gastronomy','food_court']),
    ({'amenity':'ice_cream','access':'private'},[]),
    ({'amenity':'cafe','disused':'yes'},[]),
])
def test_gastronomy_types_are_explicit_and_respect_access(tags,expected):
    assert domain.classify(tags)==expected

def test_incremental_dedup_preserves_source_ids_and_does_not_merge_placeholder_names():
    rows=[{'id':'n1','source_ids':['n1','w1'],'name':'Hausarztpraxis ohne Namensangabe','x':0,'y':0,'categories':['gp']},
          {'id':'n2','name':'Hausarztpraxis ohne Namensangabe','x':2,'y':0,'categories':['gp']}]
    result=domain.deduplicate(rows)
    assert len(result)==2 and result[0]['source_ids']==['n1','w1']


def test_access_restrictions_and_explicit_foot_permission():
    allowed = feature("walk_allowed")
    assert allowed({"highway": "residential"})
    assert not allowed({"highway": "motorway"})
    assert not allowed({"highway": "path", "access": "private"})
    assert allowed({"highway": "path", "access": "private", "foot": "yes"})
    assert not allowed({"highway": "footway", "foot": "no"})
    assert not allowed({"highway": "construction"})


def test_duplicate_edges_take_minimum_instead_of_sum():
    graph = feature("make_graph")(3, [(0, 1, 8.0), (0, 1, 2.0), (1, 2, 3.0)])
    assert graph[0, 1] == 2.0


def test_routes_are_from_resident_to_destination_not_reversed():
    graph = feature("make_graph")(4, [(0, 1, 2.0), (1, 2, 3.0)])
    distance, pred = feature("to_targets")(graph, [(2, 1.5)])
    np.testing.assert_allclose(distance[:3], [6.5, 4.5, 1.5])
    assert np.isinf(distance[3])
    assert pred[0] == 1 and pred[1] == 2


def test_two_facilities_choose_shortest_total_path_including_connectors():
    graph = feature("make_graph")(3, [(0, 1, 2.0), (0, 2, 4.0)])
    distance, _ = feature("to_targets")(graph, [(1, 8.0), (2, 0.5), (2, 2.0)])
    assert distance[0] == pytest.approx(4.5)


def test_empty_category_stays_missing_instead_of_zero_minutes():
    graph = feature("make_graph")(2, [(0, 1, 2.0)])
    distance, pred = feature("to_targets")(graph, [])
    assert np.all(np.isinf(distance))
    assert np.all(pred < 0)


def test_deduplication_keeps_source_ids_and_distinct_practices():
    rows = [
        {"id": "n1", "name": "Praxis Nord", "x": 0, "y": 0, "categories": ["gp"]},
        {"id": "w2", "name": "Praxis Nord", "x": 12, "y": 4, "categories": ["gp"]},
        {"id": "n3", "name": "Praxis Sued", "x": 12, "y": 4, "categories": ["pediatric"]},
    ]
    result = feature("deduplicate")(rows)
    assert len(result) == 2
    assert result[0]["source_ids"] == ["n1", "w2"]


def test_grid_marks_unknown_separately_from_long_travel():
    encode = feature("encode_minutes")
    assert encode(float("inf")) is None
    assert encode(180.0) == 180.0
    assert encode(0.0) == 0.0


@pytest.mark.parametrize('tags,expected', [
    ({'shop': 'supermarket'}, ['supermarket']),
    ({'shop': 'convenience'}, []),
    ({'amenity': 'kindergarten'}, ['daycare']),
    ({'amenity': 'childcare'}, ['daycare']),
    ({'amenity': 'school'}, ['school']),
    ({'amenity': 'school', 'isced:level': '1;2'}, ['school', 'primary_school']),
    ({'amenity': 'school', 'name': 'Einstein-Gymnasium'}, ['school', 'gymnasium']),
    ({'amenity': 'school', 'isced:level': '3', 'name': 'Gesamtschule Nord'}, ['school']),
    ({'railway': 'station', 'name': 'Hauptbahnhof'}, ['rail_station']),
    ({'railway': 'halt'}, ['rail_station']),
    ({'railway': 'station', 'station': 'subway'}, []),
    ({'railway': 'station', 'subway': 'yes', 'train': 'no'}, []),
    ({'railway': 'station', 'station': 'light_rail', 'train': 'yes'}, ['rail_station']),
    ({'railway': 'station', 'station': 'subway', 'train': 'yes'}, ['rail_station']),
    ({'railway': 'halt', 'station': 'miniature', 'train': 'yes'}, []),
    ({'railway': 'station', 'usage': 'tourism'}, []),
    ({'railway': 'station', 'disused': 'yes'}, []),
])
def test_everyday_categories_do_not_guess_school_types(tags, expected):
    assert domain.classify(tags) == expected


def test_medical_subgroups_require_explicit_specialty():
    assert domain.classify({'amenity': 'hospital', 'healthcare:speciality': 'cardiology'}) == ['hospital', 'hospital_cardiology']
    assert domain.classify({'amenity': 'hospital', 'healthcare:speciality': 'orthopaedics'}) == ['hospital', 'hospital_orthopedics']
    assert domain.classify({'amenity': 'dentist'}) == ['dentist']
    assert domain.classify({'healthcare': 'doctor', 'healthcare:speciality': 'ophthalmology'}) == ['ophthalmology']
    assert domain.classify({'healthcare': 'doctor', 'healthcare:speciality': 'cardiology'}) == ['cardiology']


def test_more_school_and_leisure_categories():
    assert domain.classify({'amenity':'school','name':'Hauptschule Mitte'}) == ['school','main_school']
    assert domain.classify({'amenity':'restaurant'}) == ['gastronomy','restaurant']
    assert domain.classify({'amenity':'cinema'}) == ['cinema']


@pytest.mark.parametrize('tags,expected',[
    ({'leisure':'bathing_place'},['bathing']),
    ({'leisure':'beach_resort'},['bathing']),
    ({'natural':'beach','swimming':'yes'},['bathing']),
    ({'natural':'beach'},[]),
    ({'leisure':'swimming_area'},[]),
    ({'leisure':'bathing_place','access':'private'},[]),
    ({'leisure':'bathing_place','swimming':'no'},[]),
    ({'leisure':'sports_centre','sport':'swimming'},['swimming_pool']),
    ({'leisure':'water_park'},['swimming_pool']),
    ({'leisure':'swimming_pool','access':'yes'},['swimming_pool']),
    ({'leisure':'swimming_pool'},[]),
    ({'leisure':'swimming_pool','access':'private'},[]),
    ({'leisure':'swimming_pool','access':'customers','tourism':'hotel'},[]),
    ({'amenity':'theatre'},['theatre']),
    ({'leisure':'bowling_alley'},['bowling']),
    ({'leisure':'sports_centre','sport':'10pin;9pin'},['bowling']),
    ({'amenity':'restaurant','sport':'9pin'},['gastronomy','restaurant','bowling']),
    ({'leisure':'bowling_alley','access':'private'},[]),
    ({'leisure':'water_park','disused':'yes'},[]),
])
def test_leisure_requires_explicit_purpose_and_excludes_known_private_access(tags,expected):
    assert domain.classify(tags)==expected


@pytest.mark.parametrize('tags,expected',[
    ({'shop':'doityourself'},['diy']),
    ({'shop':'hardware'},[]),
    ({'shop':'car'},['car_dealer']),
    ({'shop':'car_repair'},['car_repair']),
    ({'amenity':'fuel'},['fuel']),
    ({'amenity':'charging_station'},['charging']),
    ({'amenity':'charging_station','access':'private'},[]),
    ({'amenity':'charging_station','motorcar':'no','bicycle':'yes'},[]),
    ({'shop':'car_repair','disused':'yes'},[]),
])
def test_vehicle_supply_and_motorcar_charging(tags,expected):
    assert domain.classify(tags)==expected
