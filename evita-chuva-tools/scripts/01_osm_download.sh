#!/usr/bin/env bash
# Passo 1a: baixa o extrato Sul do Brasil (espelho openstreetmap.fr; Geofabrik recusa conexao do ambiente cloud),
# recorta na caixa e filtra vias principais. Idempotente: pula se o resultado ja existe.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; DATA="$HERE/../evita-chuva-data"; WORK="$HERE/work/osm"; mkdir -p "$WORK"
URL="https://download.openstreetmap.fr/extracts/south-america/brazil/south-latest.osm.pbf"
BBOX="-51,-29,-47.5,-24.5"
if [ ! -s "$WORK/box_full.osm.pbf" ]; then
  [ -s "$WORK/south.osm.pbf" ] || curl -fSL -C - --retry 4 -o "$WORK/south.osm.pbf.part" "$URL" && mv -f "$WORK/south.osm.pbf.part" "$WORK/south.osm.pbf" 2>/dev/null || true
  osmium fileinfo "$WORK/south.osm.pbf" -e -g header.option.osmosis_replication_timestamp > "$WORK/source_timestamp.txt" || true
  osmium extract -b "$BBOX" --strategy=complete_ways "$WORK/south.osm.pbf" -o "$WORK/box_full.osm.pbf" --overwrite
  rm -f "$WORK/south.osm.pbf"   # apaga o original na hora
fi
if [ ! -s "$DATA/osm/corridor.osm.pbf" ]; then
  osmium tags-filter "$WORK/box_full.osm.pbf" \
    w/highway=motorway,motorway_link,trunk,trunk_link,primary,primary_link,secondary,secondary_link \
    -o "$DATA/osm/corridor.osm.pbf" --overwrite
fi
ls -la "$DATA/osm" "$WORK"
