"""Gleiche Punkt- und Rastereinheiten sowie Landesgrenzen im nationalen Modell."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import threading
import numpy as np
import pytest
from shapely.geometry import box
from scripts.country_routes import CountryRoutes
from scripts.build_germany import numeric_png,target_seeds
from scripts.domain import make_graph,to_targets
from scripts.network_access import NetworkAccess, assign_facility_approaches


def route_fixture():
    routes=object.__new__(CountryRoutes)
    routes.shapes={'DE-BB':box(12,51,14,53)}
    routes.lon=np.array([13.,13.01]);routes.lat=np.array([52.,52.])
    routes.seeds={'hospital':{'1':{'id':'n2','connector_m':35.}}}
    routes.facilities={'n2':{'id':'n2','name':'Ziel','lon':13.01,'lat':52.,'connector_m':0}}
    routes.project=type('Projection',(),{'transform':lambda self,x,y:(0,0)})()
    routes.lock=threading.RLock()
    routes.access_candidates=lambda code,points:(np.array([[0,1]]),np.array([[0.,np.inf]]))
    routes.fields=lambda category:(np.array([15.,0]),np.array([1,2]))
    return routes


def test_country_route_follows_predecessors_and_reports_distance():
    result=route_fixture().query(13,52,'hospital','DE-BB')
    assert result['status']=='ok'
    assert result['meters']==1000
    assert result['km']==1
    assert result['geometry']['coordinates'][0]==(13.,52.)
    assert result['geometry']['coordinates'][-1]==(13.01,52.)
    assert result['destination_connector_m']==35.


@pytest.mark.parametrize('lon,lat,category,region',[(0,0,'hospital','DE-BB'),(13,52,'bad','DE-BB'),(13,52,'hospital','bad'),(float('nan'),52,'hospital','DE-BB')])
def test_country_rejects_outside_and_invalid_selection(lon,lat,category,region):
    with pytest.raises(ValueError):route_fixture().query(lon,lat,category,region)


def test_numerical_png_preserves_metres_missing_and_outside():
    image=numeric_png(np.array([[15.,3600.,np.inf,15.]]),np.array([[True,True,True,False]]))
    decoded=image[0,:,0].astype(int)*65536+image[0,:,1].astype(int)*256+image[0,:,2]
    assert decoded.tolist()[:2]==[1000,240000]
    assert image[0,:,3].tolist()==[255,255,128,0]


def test_reused_reverse_graph_preserves_direction_and_connectors():
    graph=make_graph(4,[(0,1,2),(1,2,3)])
    expected=to_targets(graph,[(2,1.5)])
    actual=to_targets(graph,[(2,1.5)],reverse=graph.T.tocsr())
    np.testing.assert_equal(actual[0],expected[0])
    np.testing.assert_equal(actual[1],expected[1])


def test_target_cache_identity_changes_for_closer_or_different_facility():
    rows=[{'id':'n1','network_node':7,'connector_m':12.,'routable':True},{'id':'n2','network_node':7,'connector_m':5.,'routable':True},{'id':'n3','network_node':9,'connector_m':900.,'routable':False}]
    assert target_seeds(rows)=={'7':{'id':'n2','connector_m':5.}}
    assert target_seeds(rows[:1])!=target_seeds(rows)


def test_isolated_target_keeps_its_local_approach_and_connects_to_nearby_main_network():
    graph = make_graph(5, [(0, 1, 15), (3, 4, 1)])
    access = NetworkAccess(
        np.array([-1000., 40., 0., 0., 0.]), np.array([0., 0., 1000., 10., 11.]),
        np.array([0, 1, 3, 4]), np.array([0, 0, 2, 1, 1]), 0,
    )
    nodes, connectors = access.candidates(np.array([[0., 0.], [0., 100.]]), 500)
    row = {'id': 'verified/clinic'}
    assign_facility_approaches(row, nodes[0], connectors[0])
    assert row['access_nodes'] == [[3, 10.], [1, 40.]]
    assert np.isinf(connectors[1, 1])
    seeds = target_seeds([row])
    field, _ = to_targets(graph, [(int(node), value['connector_m'] / (4000 / 60)) for node, value in seeds.items()])
    assert field[0] == pytest.approx(15.6)


def test_point_can_use_nearby_main_network_after_an_isolated_origin():
    routes = route_fixture()
    routes.access_candidates = lambda code, points: (np.array([[0, 1]]), np.array([[8., 50.]]))
    result = routes.query(13, 52, 'hospital', 'DE-BB')
    assert result['meters'] == 50
    assert result['connector_m'] == 50
