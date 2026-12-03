"""Passo 1b: rota Florianopolis (centro) -> Curitiba (centro) pela BR-101 e BR-376.
Roteamento por menor tempo num grafo das vias principais (corridor.osm.pbf), com penalidade
para trechos fora de BR-101/BR-376 (exceto acessos urbanos nas pontas). Gera route.geojson,
route_points_5km.geojson, cities_on_route.geojson, fuel_on_route.geojson. Idempotente (sobrescreve)."""
import json, math, sys, os
import osmium, networkx as nx
from shapely.geometry import LineString, Point, mapping
from shapely.ops import transform
from pyproj import Transformer, Geod

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "..", "evita-chuva-data")
CORR = os.path.join(DATA, "osm", "corridor.osm.pbf")
FULL = os.path.join(HERE, "work", "osm", "box_full.osm.pbf")
geod = Geod(ellps="WGS84")
to_m = Transformer.from_crs(4326, 31982, always_xy=True).transform   # SIRGAS 2000 / UTM 22S
SPEED = {"motorway":100,"trunk":90,"primary":70,"secondary":55,"motorway_link":50,"trunk_link":45,"primary_link":40,"secondary_link":35}
TARGET_REFS = ("BR-101", "BR-376")

G = nx.DiGraph(); coords = {}
class W(osmium.SimpleHandler):
    def way(self, w):
        hw = w.tags.get("highway")
        if hw not in SPEED: return
        ref = w.tags.get("ref", ""); ow = w.tags.get("oneway", "no")
        if hw in ("motorway",) and ow == "no": ow = "yes"
        on_target = any(r in ref for r in TARGET_REFS)
        try: nds = [(n.ref, n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError: return
        for (a, ax, ay), (b, bx, by) in zip(nds, nds[1:]):
            coords[a] = (ax, ay); coords[b] = (bx, by)
            d = geod.inv(ax, ay, bx, by)[2]
            t = d / (SPEED[hw] / 3.6)
            attrs = dict(length=d, time=t, ref=ref, hw=hw, on_target=on_target, name=w.tags.get("name", ""))
            if ow in ("yes", "true", "1"): G.add_edge(a, b, **attrs)
            elif ow == "-1": G.add_edge(b, a, **attrs)
            else: G.add_edge(a, b, **attrs); G.add_edge(b, a, **attrs)
W().apply_file(CORR, locations=True)

class P(osmium.SimpleHandler):
    def __init__(s): super().__init__(); s.places=[]; s.fuel=[]
    def _fuel(s, tags, lon, lat, oid):
        s.fuel.append(dict(osm_id=oid, name=tags.get("name"), brand=tags.get("brand") or tags.get("operator"), lon=lon, lat=lat))
    def node(s, n):
        pl = n.tags.get("place")
        if pl in ("city","town","village"):
            s.places.append(dict(osm_id=f"n{n.id}", name=n.tags.get("name"), place=pl, lon=n.location.lon, lat=n.location.lat))
        if n.tags.get("amenity") == "fuel": s._fuel(n.tags, n.location.lon, n.location.lat, f"n{n.id}")
    def way(s, w):
        if w.tags.get("amenity") == "fuel":
            try:
                xs=[(n.lon,n.lat) for n in w.nodes]; s._fuel(w.tags, sum(x for x,_ in xs)/len(xs), sum(y for _,y in xs)/len(xs), f"w{w.id}")
            except osmium.InvalidLocationError: pass
p = P(); p.apply_file(FULL, locations=True)

def place(name):
    c = [x for x in p.places if x["name"] == name and x["place"] == "city"]
    assert c, name; return c[0]
src, dst = place("Florianópolis"), place("Curitiba")
nodes = list(coords)
def nearest(lon, lat):
    return min(nodes, key=lambda k: (coords[k][0]-lon)**2 + (coords[k][1]-lat)**2 if k in G else 9e9)
s, t = nearest(src["lon"], src["lat"]), nearest(dst["lon"], dst["lat"])
def cost(u, v, d):
    pen = 1.0
    if not d["on_target"]:
        # acessos urbanos nas pontas (ate ~25 km do centro) sem penalidade; no resto, penaliza
        x, y = coords[u]
        near_end = min(geod.inv(x, y, src["lon"], src["lat"])[2], geod.inv(x, y, dst["lon"], dst["lat"])[2]) < 25000
        pen = 1.0 if near_end else 3.0
    return d["time"] * pen
path = nx.shortest_path(G, s, t, weight=cost)
line = [coords[n] for n in path]
km = sum(G[a][b]["length"] for a, b in zip(path, path[1:])) / 1000
hrs = sum(G[a][b]["time"] for a, b in zip(path, path[1:])) / 3600
# resumo por ref
by_ref = {}
for a, b in zip(path, path[1:]):
    r = G[a][b]["ref"] or "(sem ref) " + (G[a][b]["name"] or G[a][b]["hw"])
    by_ref[r] = by_ref.get(r, 0) + G[a][b]["length"] / 1000
route = LineString(line); route_m = transform(to_m, route)

def km_along(lon, lat):
    pm = transform(to_m, Point(lon, lat))
    frac = route_m.project(pm) / route_m.length
    return round(frac * km, 2), round(route_m.distance(pm) / 1000, 3)

def fc(features): return {"type": "FeatureCollection", "features": features}
def feat(geom, props): return {"type": "Feature", "geometry": geom, "properties": props}
gen = "OpenStreetMap (© OpenStreetMap contributors, ODbL); rota calculada por evita-chuva-tools/scripts/02_route.py"
json.dump(fc([feat(mapping(route), dict(origin="Florianópolis (centro, nó place=city OSM)", destination="Curitiba (centro, nó place=city OSM)",
        via=list(TARGET_REFS), length_km=round(km, 2), est_drive_time_h_free_flow=round(hrs, 2),
        km_by_ref={k: round(v, 2) for k, v in sorted(by_ref.items(), key=lambda x: -x[1])}, source=gen))]),
          open(os.path.join(DATA, "route", "route.geojson"), "w"), ensure_ascii=False)

# pontos a cada 5 km (geodesico, ao longo da linha), inclui o ponto final
pts = []; seg = [0.0]
for (ax, ay), (bx, by) in zip(line, line[1:]): seg.append(seg[-1] + geod.inv(ax, ay, bx, by)[2])
target, i = 0.0, 0
while target <= seg[-1]:
    while seg[i+1] < target: i += 1
    (ax, ay), (bx, by) = line[i], line[i+1]
    f = 0 if seg[i+1] == seg[i] else (target - seg[i]) / (seg[i+1] - seg[i])
    pts.append((ax + f*(bx-ax), ay + f*(by-ay), target/1000)); target += 5000
if seg[-1]/1000 - pts[-1][2] > 0.5: pts.append((line[-1][0], line[-1][1], seg[-1]/1000))
json.dump(fc([feat({"type":"Point","coordinates":[round(x,6),round(y,6)]}, dict(id=f"P{k:03d}", km=round(d,2))) for k,(x,y,d) in enumerate(pts)]),
          open(os.path.join(DATA, "route", "route_points_5km.geojson"), "w"), ensure_ascii=False)

cities = []
for c in p.places:
    k, dist = km_along(c["lon"], c["lat"])
    if dist < 5: cities.append(feat({"type":"Point","coordinates":[c["lon"],c["lat"]]}, dict(name=c["name"], place=c["place"], osm_id=c["osm_id"], route_km=k, dist_to_route_km=dist)))
cities.sort(key=lambda f: f["properties"]["route_km"])
json.dump(fc(cities), open(os.path.join(DATA, "route", "cities_on_route.geojson"), "w"), ensure_ascii=False)
fuel = []
for c in p.fuel:
    k, dist = km_along(c["lon"], c["lat"])
    if dist < 1: fuel.append(feat({"type":"Point","coordinates":[round(c["lon"],6),round(c["lat"],6)]}, dict(name=c["name"], brand=c["brand"], osm_id=c["osm_id"], route_km=k, dist_to_route_km=dist)))
fuel.sort(key=lambda f: f["properties"]["route_km"])
json.dump(fc(fuel), open(os.path.join(DATA, "route", "fuel_on_route.geojson"), "w"), ensure_ascii=False)
print(json.dumps(dict(length_km=round(km,1), drive_h=round(hrs,2), points=len(pts), cities=len(cities), fuel=len(fuel),
      fuel_with_name=sum(1 for f in fuel if f["properties"]["name"]), fuel_with_brand=sum(1 for f in fuel if f["properties"]["brand"]),
      km_by_ref={k: round(v,1) for k,v in sorted(by_ref.items(), key=lambda x:-x[1])[:12]}), ensure_ascii=False, indent=1))
