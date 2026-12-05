"""Rebuild the capstone's Philadelphia gentrification index (2012 -> 2019) from public ACS data.

Method follows the 2021 Temple MPP capstone:
  six factors, % change per census tract 2012 -> 2019, min-max normalized 0-1
  (direction flipped for poverty so "less poverty" = higher), zeros -> 0.001,
  geometric mean = gentrification coefficient. Tracts with 2012 median household
  income > $60,000 are flagged ineligible (already developed).
Differences from the paper: % changes are winsorized at the 2nd/98th percentile
before normalizing so single outliers don't flatten the scale.

Run:  uvx --with geopandas --with pyogrio python -I build_index.py <outdir>
Output: <outdir>/capstone_tracts.json  (SVG paths + values per tract)
"""
import io, json, math, sys, urllib.request, zipfile, statistics as st
import geopandas as gpd

OUT = sys.argv[1]
ST, CO = "42", "101"  # Pennsylvania, Philadelphia County

VARS = {
    "pov_n": "B17001_002E", "pov_d": "B17001_001E",
    "rent": "B25064_001E", "value": "B25077_001E",
    "ed_d": "B15003_001E",
    "hs": ["B15003_%03dE" % i for i in range(17, 26)],   # HS diploma or higher
    "ba": ["B15003_%03dE" % i for i in range(22, 26)],   # bachelor's or higher
    "wh_n": "B03002_003E", "wh_d": "B03002_001E",        # non-Hispanic white share
    "inc": "B19013_001E", "pop": "B01003_001E",
}

def fetch(year):
    cols = []
    for v in VARS.values():
        cols += v if isinstance(v, list) else [v]
    cols = sorted(set(cols))
    url = (f"https://api.census.gov/data/{year}/acs/acs5?get=NAME,{','.join(cols)}"
           f"&for=tract:*&in=state:{ST}%20county:{CO}")
    rows = json.load(urllib.request.urlopen(url, timeout=60))
    head, data = rows[0], rows[1:]
    out = {}
    for r in data:
        d = dict(zip(head, r))
        g = d["state"] + d["county"] + d["tract"]
        num = lambda k: (float(d[k]) if d[k] not in (None, "") and float(d[k]) >= 0 else None)
        rec = {k: (sum(num(c) or 0 for c in v) if isinstance(v, list) else num(v)) for k, v in VARS.items()}
        out[g] = rec
    return out

def rate(n, d):
    return n / d if n is not None and d else None

def factors(r):
    return {
        "poverty": rate(r["pov_n"], r["pov_d"]),
        "rent": r["rent"], "value": r["value"],
        "hs": rate(r["hs"], r["ed_d"]), "ba": rate(r["ba"], r["ed_d"]),
        "white": rate(r["wh_n"], r["wh_d"]),
    }

a, b = fetch(2012), fetch(2019)
FAC = ["poverty", "rent", "value", "hs", "ba", "white"]
chg = {}
for g in a:
    if g not in b or not a[g]["pop"]:
        continue
    fa, fb = factors(a[g]), factors(b[g])
    c = {}
    for f in FAC:
        if fa[f] and fb[f] is not None and fa[f] > 0:
            c[f] = (fb[f] - fa[f]) / fa[f]
    chg[g] = c

def pct(vals, p):
    s = sorted(vals); k = (len(s) - 1) * p; lo = math.floor(k)
    return s[lo] + (s[min(lo + 1, len(s) - 1)] - s[lo]) * (k - lo)

norm = {g: {} for g in chg}
for f in FAC:
    vals = [c[f] for c in chg.values() if f in c]
    lo, hi = pct(vals, .02), pct(vals, .98)
    for g, c in chg.items():
        if f in c:
            v = min(max(c[f], lo), hi)
            n = (v - lo) / (hi - lo)
            if f == "poverty":
                n = 1 - n                       # falling poverty = gentrifying
            norm[g][f] = max(n, 0.001)

def gmean(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals)) if vals else None

# geometry: 2010 tract boundaries (used by both the 2012 and 2019 ACS)
zurl = "https://www2.census.gov/geo/tiger/GENZ2019/shp/cb_2019_42_tract_500k.zip"
zbytes = urllib.request.urlopen(zurl, timeout=120).read()
gdf = gpd.read_file(io.BytesIO(zbytes))
gdf = gdf[gdf["COUNTYFP"] == CO].to_crs(2272)          # PA South state plane (ft)
gdf["geometry"] = gdf.geometry.simplify(60)
minx, miny, maxx, maxy = gdf.total_bounds
W = 800.0; scale = W / (maxx - minx); H = (maxy - miny) * scale

def path(geom):
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    parts = []
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            pts = [((x - minx) * scale, (maxy - y) * scale) for x, y in ring.coords]
            parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(parts)

def to_xy(lon, lat):
    import pyproj
    t = pyproj.Transformer.from_crs(4326, 2272, always_xy=True)
    x, y = t.transform(lon, lat)
    return round((x - minx) * scale, 1), round((maxy - y) * scale, 1)

tracts = []
for _, row in gdf.iterrows():
    g = row["GEOID"]
    if g not in chg:
        continue
    n = norm[g]
    idx = gmean([n[f] for f in FAC if f in n]) if len(n) >= 5 else None
    idx_nodemo = gmean([n[f] for f in FAC if f in n and f != "white"]) if len(n) >= 4 else None
    r12, r19 = a[g], b[g]
    nonwhite12 = (r12["wh_d"] or 0) - (r12["wh_n"] or 0)
    nonwhite19 = (r19["wh_d"] or 0) - (r19["wh_n"] or 0)
    tracts.append({
        "id": g, "name": row["NAME"], "d": path(row.geometry),
        "idx": round(idx, 3) if idx else None,
        "idx_nd": round(idx_nodemo, 3) if idx_nodemo else None,
        "eligible": bool(r12["inc"] is not None and r12["inc"] <= 60000),
        "pop12": r12["pop"], "inc12": r12["inc"],
        "norm": {f: round(v, 3) for f, v in n.items()},
        "chg": {f: round(v, 4) for f, v in chg[g].items()},
        "raw12": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in factors(r12).items()},
        "raw19": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in factors(r19).items()},
        "white_share_chg": (round(chg[g]["white"], 4) if "white" in chg[g] else None),
        "nonwhite_chg": int(nonwhite19 - nonwhite12),
    })

labels = {
    "Fishtown": (-75.1340, 39.9710), "Point Breeze": (-75.1790, 39.9350),
    "Brewerytown": (-75.1810, 39.9780), "Strawberry Mansion": (-75.1800, 39.9930),
    "Spring Garden": (-75.1640, 39.9630), "University City": (-75.1960, 39.9530),
    "Sharswood": (-75.1690, 39.9770), "Temple / Cecil B. Moore": (-75.1560, 39.9810),
    "Center City": (-75.1650, 39.9520),
}
json.dump({
    "w": W, "h": round(H, 1), "tracts": tracts,
    "labels": [{"name": k, "xy": to_xy(*v)} for k, v in labels.items()],
    "note": "Rebuilt from ACS 2008-2012 and 2015-2019 5-year estimates.",
}, open(f"{OUT}/capstone_tracts.json", "w"), separators=(",", ":"))

# summary for the page copy
el = [t for t in tracts if t["eligible"] and t["idx"]]
def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs)); sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)
pairs = [(t["idx_nd"], t["white_share_chg"]) for t in el if t["idx_nd"] and t["white_share_chg"] is not None]
pairs3 = [(t["idx_nd"], t["nonwhite_chg"]) for t in el if t["idx_nd"]]
print("tracts", len(tracts), "eligible w/ index", len(el), "ineligible", sum(not t["eligible"] for t in tracts))
print("index range", min(t["idx"] for t in el), max(t["idx"] for t in el))
print("r(index w/o demo, white share change)", round(corr(*zip(*pairs)), 3))
print("r(index w/o demo, raw nonwhite change)", round(corr(*zip(*pairs3)), 3))
print("top 10:", [(t["name"], t["idx"]) for t in sorted(el, key=lambda t: -t["idx"])[:10]])
