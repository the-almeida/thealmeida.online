"""Passo 3: quadros GOES-19 de novembro/2026, recortados na caixa SEM baixar o arquivo inteiro:
o NetCDF4 e lido direto do S3 publico por HTTP range (netCDF-C '#mode=bytes'), so os blocos da caixa.
Uso: python3 -I 04_satellite.py rainrate|c13 [workers]
 rainrate: s3://noaa-enterprise-rainrate-pds/G19/ABI-L2-FLDK-RRQPE-AWIPS (todos, 10 min)
 c13:      s3://noaa-goes19/ABI-L2-CMIPF banda 13, quadros dos minutos 00 e 30
Mantem o nome original. logs/04_<tipo>_index.csv guarda key, s3_last_modified (= available_at), size. Idempotente."""
import sys, os, re, urllib.request, urllib.parse, csv, datetime as dt, time
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crop_goes import crop
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "..", "evita-chuva-data")
kind = sys.argv[1]; NW = int(sys.argv[2]) if len(sys.argv) > 2 else 8
if kind == "rainrate":
    BUCKET = "https://noaa-enterprise-rainrate-pds.s3.amazonaws.com"; OUT = os.path.join(DATA, "satellite", "rainrate")
    prefixes = [f"G19/ABI-L2-FLDK-RRQPE-AWIPS/2026/11/{d:02d}/" for d in range(1, 31)]; keep = lambda k: True
else:
    BUCKET = "https://noaa-goes19.s3.amazonaws.com"; OUT = os.path.join(DATA, "satellite", "ir_c13")
    prefixes = [f"ABI-L2-CMIPF/2026/{doy:03d}/{h:02d}/OR_ABI-L2-CMIPF-M6C13_G19_" for doy in range(305, 335) for h in range(24)]
    keep = lambda k: re.search(r"_s\d{9}(00|30)", k) is not None
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(HERE, "logs", f"04_{kind}.log"), "a")
def log(s): LOG.write(f"{dt.datetime.utcnow().isoformat()}Z {s}\n"); LOG.flush()
def get(url):
    for a in range(5):
        try: return urllib.request.urlopen(url, timeout=120).read()
        except Exception as e: log(f"retry {a} {url} {e}"); time.sleep(5 * (a + 1))
    raise RuntimeError(url)
# 1) lista (com paginacao) e grava indice completo
items = []
for p in prefixes:
    tok = ""
    while True:
        xml = get(f"{BUCKET}/?list-type=2&prefix={p}" + (f"&continuation-token={urllib.parse.quote(tok)}" if tok else "")).decode()
        items += [(k, lm, s) for k, lm, s in re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>", xml) if keep(k)]
        m = re.search(r"<NextContinuationToken>([^<]+)<", xml)
        if not m: break
        tok = m.group(1)
import urllib.parse
with open(os.path.join(HERE, "logs", f"04_{kind}_index.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["key", "s3_last_modified", "size"]); w.writerows(items)
log(f"listados {len(items)}")
# 2) recorta o que falta
def job(key):
    dst = os.path.join(OUT, key.rsplit("/", 1)[1])
    if os.path.exists(dst): return 0
    for a in range(4):
        try: crop(f"{BUCKET}/{key}#mode=bytes", dst); return 1
        except Exception as e: log(f"erro {a} {key} {e}"); time.sleep(10 * (a + 1))
    log(f"FALHOU {key}"); return -1
n = 0
import multiprocessing as mp
with ProcessPoolExecutor(NW, mp_context=mp.get_context("fork")) as ex:
    for fut in as_completed([ex.submit(job, k) for k, _, _ in items]):
        n += 1
        if n % 100 == 0: log(f"progresso {n}/{len(items)}")
log("fim"); print("fim", kind, len(items))
