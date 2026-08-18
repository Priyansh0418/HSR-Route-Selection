"""
update_routes.py — Rebuild routes.geojson from scratch using the 3 route
LineString features already in routes.geojson.

Reads:   backend/data/routes.geojson   (existing 3-route FeatureCollection)
Writes:  backend/data/routes.geojson   (clean, enriched rebuild)

Enrichment added per-route:
  - route        : human-readable name  ("Route 1" / "Route 2" / "Route 3")
  - color        : hex color matching frontend ROUTE_COLORS
  - length_km    : approximate corridor length (from PRD data)
  - key_stations : ordered list of major stations along the alignment
  - description  : one-line summary
"""

import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GEOJSON_FILE = os.path.join(BASE_DIR, "data", "routes.geojson")


# ── Haversine distance (km) between two [lng, lat] points ─────────────────────
def haversine(p1, p2):
    R = 6371.0
    lat1, lon1 = math.radians(p1[1]), math.radians(p1[0])
    lat2, lon2 = math.radians(p2[1]), math.radians(p2[0])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


def polyline_length_km(coords):
    return sum(haversine(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


# ── Per-route metadata (from PRD §3 / criteria.json) ─────────────────────────
ROUTE_META = {
    11: {
        "route":        "Route 1",
        "color":        "#3B82F6",
        "key_stations": ["Mumbai (CSMT)", "Kalyan", "Pune", "Solapur", "Gulbarga", "Hyderabad (KSR)"],
        "description":  "Coastal-aligned corridor via Pune & Solapur; high population catchment."
    },
    22: {
        "route":        "Route 2",
        "color":        "#EF4444",
        "key_stations": ["Mumbai (LTT)", "Lonavala", "Pune", "Osmanabad", "Bidar", "Hyderabad (SCR)"],
        "description":  "Inland alignment via Lonavala Ghats; highest forest & water crossings."
    },
    33: {
        "route":        "Route 3",
        "color":        "#10B981",
        "key_stations": ["Mumbai (BKC)", "Panvel", "Pune", "Sholapur", "Raichur", "Hyderabad (NZB)"],
        "description":  "Optimal alignment; highest industrial connectivity & inter-modal harmony. [SELECTED]"
    },
}


def rebuild_geojson():
    # 1. Load existing routes.geojson (contains 3 LineString features)
    with open(GEOJSON_FILE, encoding="utf-8") as f:
        src = json.load(f)

    if src.get("type") != "FeatureCollection":
        print("ERROR: routes.geojson is not a FeatureCollection.", file=sys.stderr)
        sys.exit(1)

    features = []
    for feat in src["features"]:
        feat_id = feat["properties"].get("id")
        meta = ROUTE_META.get(feat_id)
        if meta is None:
            print(f"WARNING: Unknown feature id={feat_id}, skipping.", file=sys.stderr)
            continue

        coords = feat["geometry"]["coordinates"]
        length_km = round(polyline_length_km(coords), 2)

        new_props = {
            "id":           feat_id,
            "route":        meta["route"],
            "color":        meta["color"],
            "length_km":    length_km,
            "key_stations": meta["key_stations"],
            "description":  meta["description"],
        }

        features.append({
            "type": "Feature",
            "properties": new_props,
            "geometry": {
                "type": "LineString",
                "coordinates": coords,
            },
        })

    # Sort by id so order is always Route 1 → Route 2 → Route 3
    features.sort(key=lambda f: f["properties"]["id"])

    output = {
        "type": "FeatureCollection",
        "name": "HSR_Mumbai_Pune_Hyderabad_Routes",
        "features": features,
    }

    # 2. Write back (compact, no extra whitespace to keep file small)
    with open(GEOJSON_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, separators=(",", ":"), ensure_ascii=False)

    print(f"routes.geojson rebuilt: {len(features)} routes written to {GEOJSON_FILE}")
    for feat in features:
        p = feat["properties"]
        print(f"  {p['route']} | coords={len(feat['geometry']['coordinates'])} | ~{p['length_km']} km")


if __name__ == "__main__":
    rebuild_geojson()
