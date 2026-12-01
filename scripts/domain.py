"""Fachregeln und gerichtete Erreichbarkeitsberechnung."""

import math
import re
import unicodedata

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scripts.catalog import SPECIALTIES

GP = {"general", "general_practice", "general_medicine", "family_medicine"}
PEDIATRIC = {"paediatrics", "pediatrics", "paediatric", "pediatric"}


def classify(tags):
    if any(tags.get(key) == "yes" for key in ("disused", "abandoned", "demolished")):
        return []
    return list(dict.fromkeys([*_classify_base(tags),*_classify_extra(tags)]))


def _classify_extra(tags):
    if tags.get('access') in {'private','no','members','guests','hotel_guests'}:return []
    leisure=tags.get('leisure','');amenity=tags.get('amenity','');shop=tags.get('shop','')
    sports=set(re.split(r'[;, ]+',tags.get('sport','')))
    result=[]
    if tags.get('swimming')!='no' and (leisure in {'bathing_place','beach_resort'} or (tags.get('natural')=='beach' and tags.get('swimming') in {'yes','designated'})):
        result.append('bathing')
    if tags.get('tourism') not in {'hotel','motel','guest_house'} and tags.get('swimming')!='no':
        if leisure=='water_park' or (leisure=='sports_centre' and 'swimming' in sports) or (leisure=='swimming_pool' and tags.get('access') in {'yes','public','permissive','customers','designated'}):
            result.append('swimming_pool')
    if amenity=='theatre':result.append('theatre')
    if leisure=='bowling_alley' or sports&{'10pin','9pin'}:result.append('bowling')
    if shop=='doityourself':result.append('diy')
    if shop=='car':result.append('car_dealer')
    if shop=='car_repair':result.append('car_repair')
    if amenity=='fuel':result.append('fuel')
    if amenity=='charging_station' and tags.get('motorcar')!='no':result.append('charging')
    return result


def _classify_base(tags):
    amenity, healthcare = tags.get("amenity", ""), tags.get("healthcare", "")
    if amenity in {'restaurant','cafe','ice_cream','fast_food','pub','bar','biergarten','food_court'} or tags.get('shop')=='ice_cream':
        if tags.get('access') in {'private','no','members','guests','hotel_guests'}:return []
        result=['gastronomy',amenity if amenity in {'restaurant','cafe','ice_cream','fast_food','pub','bar','biergarten','food_court'} else 'ice_cream']
        if amenity=='cafe' and 'ice_cream' in tags.get('cuisine','').split(';'):result.append('ice_cream')
        if tags.get('biergarten')=='yes':result.append('biergarten')
        return list(dict.fromkeys(result))
    if amenity=='cinema':return ['cinema']
    if tags.get("shop") == "supermarket":
        return ["supermarket"]
    if amenity in {"kindergarten", "childcare"}:
        return ["daycare"]
    if amenity == "school":
        result = ["school"]
        name = tags.get("name", "").casefold()
        school_type = " ".join(tags.get(key, "").casefold() for key in ("school", "school:de", "school:DE", "school:type"))
        levels = set(re.split(r"[;, ]+", tags.get("isced:level", "")))
        if "1" in levels or "primary" in school_type or "grundschule" in school_type or "grundschule" in name:
            result.append("primary_school")
        if "gymnasium" in school_type or "gymnasium" in name:
            result.append("gymnasium")
        if "hauptschule" in school_type or "hauptschule" in name:
            result.append("main_school")
        return result
    if tags.get("railway") in {"station", "halt"}:
        if tags.get("station") in {"tram", "monorail", "miniature"} or tags.get("train") == "no" or tags.get("passenger") == "no" or tags.get("usage") == "tourism":
            return []
        if (tags.get("station") == "subway" or tags.get("subway") == "yes") and tags.get("train") != "yes":
            return []
        return ["rail_station"]
    if amenity == "dentist" or healthcare == "dentist":
        return ["dentist"]
    kinds = {kind.strip() for kind in re.split(r"[;,]", tags.get("healthcare:speciality", tags.get("speciality", "")).lower())}
    kinds.discard("")
    if amenity == "hospital" or healthcare == "hospital":
        if kinds and kinds <= {"rehabilitation"}:
            return ["specialized"]
        return ["hospital"] + [f"hospital_{key}" for key in ("cardiology", "orthopedics", "surgery", "neurology", "pediatrics") if kinds & SPECIALTIES[key]]+(['hospital_mental'] if kinds&{'psychiatry','psychosomatic','child_psychiatry'} else [])
    if amenity not in {"doctors", "clinic"} and healthcare not in {"doctor", "clinic", "centre"}:
        return []
    result = []
    if kinds & GP or tags.get("doctor") == "general":
        result.append("gp")
    if kinds & PEDIATRIC:
        result.append("pediatric")
    for key in ("cardiology", "orthopedics", "ophthalmology", "ent", "gynecology", "dermatology", "neurology"):
        if kinds & SPECIALTIES[key]:
            result.append(key)
    if "dentistry" in kinds:
        result.append("dentist")
    return result or (["unclassified"] if not kinds and (amenity == "doctors" or healthcare == "doctor") else ["other"])


def walk_allowed(tags):
    highway = tags.get("highway", "")
    if not highway or highway in {"construction", "proposed", "raceway", "bus_guideway"}:
        return False
    foot = tags.get("foot", "")
    if foot in {"no", "private", "use_sidepath"}:
        return False
    if foot in {"yes", "designated", "permissive", "destination"}:
        return True
    if highway in {"motorway", "motorway_link", "trunk", "trunk_link"}:
        return False
    return tags.get("access", "") not in {"private", "no", "customers", "permit"}


def make_graph(node_count, edges):
    values = np.asarray(edges, dtype=float)
    if not len(values):
        return csr_matrix((node_count, node_count), dtype=float)
    return graph_from_arrays(node_count, values[:, 0], values[:, 1], values[:, 2])


def graph_from_arrays(node_count, rows, cols, costs):
    rows, cols, costs = np.asarray(rows, dtype=np.int32), np.asarray(cols, dtype=np.int32), np.asarray(costs, dtype=float)
    order = np.lexsort((cols, rows))
    rows, cols, costs = rows[order], cols[order], costs[order]
    start = np.r_[True, (rows[1:] != rows[:-1]) | (cols[1:] != cols[:-1])]
    indexes = np.flatnonzero(start)
    return csr_matrix((np.minimum.reduceat(costs, indexes), (rows[indexes], cols[indexes])), shape=(node_count, node_count))


def to_targets(graph, targets, *, reverse=None):
    size = graph.shape[0]
    if not targets:
        return np.full(size, np.inf), np.full(size, -9999, dtype=np.int32)
    seeds = {}
    for node, cost in targets:
        seeds[int(node)] = min(seeds.get(int(node), np.inf), float(cost))
    if reverse is None:
        reverse = graph.T.tocsr()
    # Extend CSR directly: a virtual source has outgoing target connectors,
    # while ordinary nodes have no edge to the extra column.
    augmented = csr_matrix((np.r_[reverse.data, list(seeds.values())],
                            np.r_[reverse.indices, np.array(list(seeds), dtype=np.int32)],
                            np.r_[reverse.indptr, reverse.nnz + len(seeds)]), shape=(size + 1, size + 1))
    distance, predecessor = dijkstra(augmented, directed=True, indices=size, return_predecessors=True)
    return distance[:size], predecessor[:size]


def deduplicate(rows):
    result, by_name = [], {}
    for row in rows:
        raw_name=row.get('name','')
        name = '' if raw_name.endswith(' ohne Namensangabe') else re.sub(r"\W+", "", unicodedata.normalize("NFKC", raw_name).casefold())
        candidates = by_name.get(name, []) if name else []
        match = next((r for r in candidates if math.hypot(r["x"] - row["x"], r["y"] - row["y"]) <= 60 and set(r["categories"]) & set(row["categories"])), None)
        if match is not None:
            match["source_ids"]=list(dict.fromkeys([*match["source_ids"],*row.get('source_ids',[row['id']])]))
            match["categories"] = sorted(set(match["categories"]) | set(row["categories"]))
            if not match.get('cuisine') and row.get('cuisine'):match['cuisine']=row['cuisine']
            continue
        copy = dict(row, source_ids=list(row.get('source_ids',[row['id']])))
        result.append(copy)
        by_name.setdefault(name, []).append(copy)
    return result


def encode_minutes(value):
    return round(float(value), 1) if math.isfinite(value) else None
