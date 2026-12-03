"""Passo 2B: Open-Meteo Historical Forecast API (best_match), 2026-11-01..30, horario.
Locais: pontos 5 km + cidades da rota + grade 0,25 na caixa. Lotes de ate 50 coordenadas por chamada.
Cada arquivo .json.gz guarda: request_url, retrieved_at, model, locations, response (crua).
Idempotente: pula arquivo existente. Respeita limites com pausa entre chamadas."""
import json, gzip, os, time, urllib.request, urllib.error, datetime as dt
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "..", "evita-chuva-data")
OUT = os.path.join(DATA, "openmeteo", "historical_forecast", "best_match"); os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(HERE, "logs", "03_openmeteo_historical.log"), "a")
V = "precipitation,rain,showers,precipitation_probability,weather_code,cloud_cover,wind_speed_10m,wind_direction_10m,cape"
def log(*a): s = " ".join(map(str, a)); print(s); LOG.write(dt.datetime.utcnow().isoformat() + "Z " + s + "\n"); LOG.flush()
R = os.path.join(DATA, "route")
sets = {}
sets["route_points"] = [(f["properties"]["id"], *f["geometry"]["coordinates"]) for f in json.load(open(os.path.join(R, "route_points_5km.geojson")))["features"]]
sets["cities"] = [(f["properties"]["name"], *f["geometry"]["coordinates"]) for f in json.load(open(os.path.join(R, "cities_on_route.geojson")))["features"]]
sets["grid_0p25"] = [(f"G{la:+.2f}{lo:+.2f}", lo, la) for la in [-29 + 0.25 * i for i in range(19)] for lo in [-51 + 0.25 * j for j in range(15)]]
for name, locs in sets.items():
    for b in range(0, len(locs), 50):
        chunk = locs[b:b + 50]; fn = os.path.join(OUT, f"{name}_b{b // 50:02d}_2026-11.json.gz")
        if os.path.exists(fn): continue
        url = ("https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=" + ",".join(f"{y:.4f}" for _, x, y in chunk)
               + "&longitude=" + ",".join(f"{x:.4f}" for _, x, y in chunk)
               + f"&hourly={V}&start_date=2026-11-01&end_date=2026-11-30&timezone=GMT")
        for attempt in range(5):
            try: raw = urllib.request.urlopen(url, timeout=180).read(); break
            except urllib.error.HTTPError as e:
                log("HTTP", e.code, e.read()[:200]); time.sleep(60 * (attempt + 1))
        else: raise SystemExit("falhou " + fn)
        resp = json.loads(raw); resp = resp if isinstance(resp, list) else [resp]
        missing = sorted(k for k in V.split(",") if all(v is None for v in resp[0]["hourly"].get(k, [None])))
        if missing: log(name, "variaveis sem dados:", missing)
        rec = dict(request_url=url, retrieved_at=dt.datetime.utcnow().isoformat() + "Z", model="best_match (padrao Open-Meteo)",
                   period="2026-11-01T00:00Z..2026-11-30T23:00Z", locations=[dict(id=i, lon=x, lat=y) for i, x, y in chunk], response=resp)
        tmp = fn + ".tmp"; gzip.open(tmp, "wt").write(json.dumps(rec, ensure_ascii=False)); os.replace(tmp, fn)
        log("ok", fn, os.path.getsize(fn)); time.sleep(10)
