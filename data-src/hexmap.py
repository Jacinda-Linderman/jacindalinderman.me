"""Hero graphic: Philadelphia as a hex map, with a newly founded city at City Hall.

Land hexes = hex centres inside Philadelphia County; water hexes = centres inside the
Delaware or Schuylkill river polygons (Census TIGER area water). Writes ../_hexmap.svg.
The page script grows the city's borders one hex at a time.

Run: uvx --with geopandas --with pyogrio --with pyproj python -I data-src/hexmap.py
"""
import io, math, os, urllib.request
import geopandas as gpd
from shapely.geometry import Point
from shapely.ops import unary_union
from pyproj import Transformer

HEX_FT = 2250.0          # hex radius on the ground (feet, EPSG:2272)
R = 10.0                 # hex radius in SVG units
SQ3 = math.sqrt(3)

def get(url):
    return gpd.read_file(io.BytesIO(urllib.request.urlopen(url, timeout=120).read()))

county = get("https://www2.census.gov/geo/tiger/GENZ2019/shp/cb_2019_us_county_500k.zip")
county = county[(county.STATEFP == "42") & (county.COUNTYFP == "101")].to_crs(2272)
water = get("https://www2.census.gov/geo/tiger/TIGER2019/AREAWATER/tl_2019_42101_areawater.zip").to_crs(2272)
rivers = water[water.FULLNAME.fillna("").str.contains("Delaware Riv|Schuylkill Riv", regex=True)]
land = county.geometry.iloc[0]
riv = unary_union(list(rivers.geometry))
delaware = unary_union(list(rivers[rivers.FULLNAME.str.contains("Delaware")].geometry))
schuyl = unary_union(list(rivers[rivers.FULLNAME.str.contains("Schuylkill")].geometry))
area = unary_union([land, riv])

# grid origin at City Hall so the city is hex (0, 0)
ox, oy = Transformer.from_crs(4326, 2272, always_xy=True).transform(-75.1636, 39.9524)

def centre_ft(q, r):
    return ox + HEX_FT * SQ3 * (q + r / 2), oy - HEX_FT * 1.5 * r   # +r goes south

from shapely.geometry import Polygon
def hex_ft(q, r):
    cx, cy = centre_ft(q, r)
    return Polygon([(cx + HEX_FT * math.cos(math.radians(60 * k - 30)),
                     cy + HEX_FT * math.sin(math.radians(60 * k - 30))) for k in range(6)])

schuyl_wide = schuyl.buffer(250)
minx, miny, maxx, maxy = area.bounds
tiles = {}
cand_del, cand_sch = set(), set()
for r in range(-40, 41):
    for q in range(-40, 41):
        x, y = centre_ft(q, r)
        if not (minx - HEX_FT <= x <= maxx + HEX_FT and miny - HEX_FT <= y <= maxy + HEX_FT):
            continue
        h = hex_ft(q, r); A = h.area
        f_del = h.intersection(delaware).area / A
        f_sch = h.intersection(schuyl_wide).area / A
        f_land = h.intersection(land.difference(riv)).area / A
        if f_del > .3:
            cand_del.add((q, r))
        if land.contains(Point(x, y)) or f_land > .45:
            tiles[(q, r)] = "land"

# trace both rivers along their banks so each forms an unbroken chain of hexes
def hex_at(x, y):
    fx, fy = (x - ox) / HEX_FT, (oy - y) / HEX_FT
    rr = fy / 1.5; qq = fx / SQ3 - rr / 2; yc = -qq - rr
    rx, ry, rz = round(qq), round(yc), round(rr)
    dx, dy, dz = abs(rx - qq), abs(ry - yc), abs(rz - rr)
    if dx > dy and dx > dz: rx = -ry - rz
    elif dy > dz: ry = -rx - rz
    else: rz = -rx - ry
    return int(rx), int(rz)
for geom, step, cand in ((schuyl, 300, cand_sch), (delaware, 300, cand_del)):
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    for poly in polys:
        if poly.area < 2e5:
            continue
        ring = poly.exterior
        for i in range(int(ring.length / step)):
            pt = ring.interpolate(i * step)
            if geom is delaware and not land.buffer(HEX_FT * .4).contains(pt):
                continue          # only the Pennsylvania-side shore
            cand.add(hex_at(pt.x, pt.y))

# thin each river to one clean chain: cheapest path from its upstream end to its downstream end,
# preferring hexes whose centre sits closest to the water
import heapq
NB6 = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
def river_path(cand, geom, start, goal):
    def cost(k):
        d = Point(*centre_ft(*k)).distance(geom) / HEX_FT
        return 1 + 3 * d + (0 if k in cand else 6)
    pool = set(cand) | set(tiles)
    best, prev, pq = {start: 0}, {}, [(0, start)]
    while pq:
        c, k = heapq.heappop(pq)
        if k == goal: break
        if c > best.get(k, 1e18): continue
        for dq, dr in NB6:
            n = (k[0] + dq, k[1] + dr)
            if n not in pool: continue
            nc = c + cost(n)
            if nc < best.get(n, 1e18):
                best[n] = nc; prev[n] = k; heapq.heappush(pq, (nc, n))
    path, k = [goal], goal
    while k != start:
        k = prev[k]; path.append(k)
    return path

north = lambda k: centre_ft(*k)[1]
sch_start = max(cand_sch, key=north)                          # enters at Manayunk
del_start = max(cand_del, key=lambda k: north(k) + centre_ft(*k)[0])   # north-east corner
del_goal = min(cand_del, key=north)                           # leaves south-west, past the airport
conf = Point(Transformer.from_crs(4326, 2272, always_xy=True).transform(-75.2050, 39.8840))
del_path = river_path(cand_del, delaware, del_start, del_goal)
sch_goal = min(del_path, key=lambda k: Point(*centre_ft(*k)).distance(conf))  # meets the Delaware
sch_path = river_path(cand_sch, schuyl, sch_start, sch_goal)
for k in set(del_path) | set(sch_path):
    tiles[k] = "water"
# trim: drop land tiles left stranded outside the Delaware, and lone single tiles
def nbrs(k): return [(k[0] + dq, k[1] + dr) for dq, dr in NB6]
for k in list(tiles):
    if tiles[k] == "land" and sum(n in tiles for n in nbrs(k)) <= 1:
        del tiles[k]

# districts: nearest hex to each landmark
def axial_of(lon, lat):
    x, y = Transformer.from_crs(4326, 2272, always_xy=True).transform(lon, lat)
    fx, fy = (x - ox) / HEX_FT, (oy - y) / HEX_FT
    rr = fy / 1.5; qq = fx / SQ3 - rr / 2
    # cube rounding
    xq, zr = qq, rr; yc = -xq - zr
    rx, ry, rz = round(xq), round(yc), round(zr)
    dx, dy, dz = abs(rx - xq), abs(ry - yc), abs(rz - zr)
    if dx > dy and dx > dz: rx = -ry - rz
    elif dy > dz: ry = -rx - rz
    else: rz = -rx - ry
    return int(rx), int(rz)

DISTRICTS = [
    ("South Philly", "eagle", -75.1700, 39.9010),
    ("West Philly", "campus", -75.1930, 39.9530),
    ("North Philly", "campus", -75.1550, 39.9810),
    ("Old City", "landmark", -75.1440, 39.9520),
    ("Northern Liberties", "houses", -75.1420, 39.9640),
    ("Fishtown", "houses", -75.1230, 39.9800),
    ("Fairmount Park", "park", -75.2050, 39.9920),
    ("Manayunk", "houses", -75.2240, 40.0260),
    ("Germantown", "houses", -75.1730, 40.0340),
    ("Northeast", "houses", -75.0450, 40.0750),
    ("Airport", "airport", -75.2450, 39.8780),
    ("Chestnut Hill", "houses", -75.2070, 40.0760),
    ("Kensington", "houses", -75.1300, 39.9950),
    ("Frankford", "train", -75.0850, 40.0180),
    ("Somerton", "houses", -75.0150, 40.1150),
    ("Overbrook", "houses", -75.2470, 39.9830),
    ("Southwest", "houses", -75.2300, 39.9230),
]
district = {}
for name, kind, lon, lat in DISTRICTS:
    k = axial_of(lon, lat)
    if tiles.get(k) != "land" or k in district or k == (0, 0):   # nudge onto free land
        k = min((t for t, v in tiles.items() if v == "land" and t not in district and t != (0, 0)),
                key=lambda t: (t[0]-k[0])**2 + (t[1]-k[1])**2 + (t[0]-k[0])*(t[1]-k[1]))
    district[k] = (name, kind)
tiles[(0, 0)] = "land"

# ---------------- highways and subways ----------------
roads_gdf = get("https://www2.census.gov/geo/tiger/TIGER2019/ROADS/tl_2019_42101_roads.zip").to_crs(2272)
HIGHWAYS = [("95", "I-95", roads_gdf.FULLNAME == "I- 95"),
            ("76", "I-76", roads_gdf.FULLNAME == "I- 76"),
            ("676", "I-676", roads_gdf.FULLNAME == "I- 676"),
            ("1", "Roosevelt Blvd", roads_gdf.FULLNAME.isin(["Roosevelt Blvd", "US Hwy 1"]) & roads_gdf.MTFCC.isin(["S1100", "S1200"]))]
to_ft = Transformer.from_crs(4326, 2272, always_xy=True).transform
from shapely.geometry import LineString
STATIONS = {
  "BSL": [(-75.1366, 40.0414), (-75.1446, 40.0390), (-75.1515, 40.0090), (-75.1545, 39.9963), (-75.1580, 39.9797),
          (-75.1610, 39.9620), (-75.1636, 39.9524), (-75.1655, 39.9446), (-75.1673, 39.9356), (-75.1696, 39.9246),
          (-75.1716, 39.9167), (-75.1726, 39.9055)],
  "MFL": [(-75.2464, 39.9629), (-75.2251, 39.9601), (-75.2143, 39.9590), (-75.2020, 39.9575), (-75.1897, 39.9560),
          (-75.1830, 39.9547), (-75.1650, 39.9525), (-75.1534, 39.9512), (-75.1435, 39.9497), (-75.1406, 39.9605),
          (-75.1361, 39.9688), (-75.1338, 39.9787), (-75.1316, 39.9853), (-75.1272, 39.9887), (-75.1226, 39.9914),
          (-75.1135, 39.9965), (-75.1075, 40.0010), (-75.0963, 40.0058), (-75.0888, 40.0110), (-75.0838, 40.0166),
          (-75.0778, 40.0230)],
}
def chain_along(line, pool_ok):
    """Hexes along a line, thinned to one connected chain between its two ends (land only)."""
    pts = [line.interpolate(d) for d in range(0, int(line.length), 300)]
    hexes = [hex_at(p.x, p.y) for p in pts]
    hexes = [h for h in hexes if pool_ok(h)]
    if len(hexes) < 2:
        return []
    a, b = hexes[0], hexes[-1]
    def cost(k):
        return 1 + 3 * Point(*centre_ft(*k)).distance(line) / HEX_FT + (4 if tiles.get(k) == "water" else 0)
    best, prev, pq = {a: 0}, {}, [(0, a)]
    while pq:
        c, k = heapq.heappop(pq)
        if k == b: break
        if c > best.get(k, 1e18): continue
        for dq, dr in NB6:
            n = (k[0] + dq, k[1] + dr)
            if not pool_ok(n): continue
            nc = c + cost(n)
            if nc < best.get(n, 1e18):
                best[n] = nc; prev[n] = k; heapq.heappush(pq, (nc, n))
    if b not in best: return []
    path, k = [b], b
    while k != a:
        k = prev[k]; path.append(k)
    return path[::-1]
from shapely.ops import linemerge
land_ok = lambda k: k in tiles   # roads may bridge a river tile (cost penalty above)
road_of, routes = {}, []
for code, name, mask in HIGHWAYS:
    geom = linemerge(unary_union(list(roads_gdf[mask].geometry)))
    lines = [geom] if geom.geom_type == "LineString" else sorted(geom.geoms, key=lambda g: -g.length)
    # use the longest continuous run (dual carriageways merge into near-parallel lines; one is enough)
    main = lines[0]
    if main.length < 8000:
        continue
    chain = chain_along(main, land_ok)
    routes.append(("road", code, name, chain))
    for k in chain: road_of.setdefault(k, set()).add(code)
transit_of = {}
for line_name, stops in STATIONS.items():
    line = LineString([to_ft(*s) for s in stops])
    chain = chain_along(line, lambda k: k in tiles)
    routes.append(("transit", line_name, {"BSL": "Broad Street Line", "MFL": "Market-Frankford Line"}[line_name], chain))
    for k in chain: transit_of.setdefault(k, set()).add(line_name)

def centre(q, r):
    return R * SQ3 * (q + r / 2), R * 1.5 * r

def corners(q, r, s=0.94):
    cx, cy = centre(q, r)
    return [(cx + R * s * math.cos(math.radians(60 * k - 30)),
             cy + R * s * math.sin(math.radians(60 * k - 30))) for k in range(6)]

xs = [c[0] for t in tiles for c in corners(*t, 1)]
ys = [c[1] for t in tiles for c in corners(*t, 1)]
pad = 6
vb = f"{min(xs)-pad:.0f} {min(ys)-pad:.0f} {max(xs)-min(xs)+2*pad:.0f} {max(ys)-min(ys)+2*pad:.0f}"

def dist(q, r):
    return max(abs(q), abs(r), abs(q + r))

out = [f'<svg class="hexmap" viewBox="{vb}" role="img" '
       'aria-label="Philadelphia drawn as a hex map, with a city founded at City Hall. Click to grow its borders.">',
       '<g class="tiles">']
for (q, r), t in sorted(tiles.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in corners(q, r))
    cls = "t-city" if (q, r) == (0, 0) else f"t-{t}"
    title = "Center City"
    if (q, r) in district:
        cls += " t-district"; title = district[(q, r)][0]
    elif t == "water":
        title = "Schuylkill River" if centre_ft(q, r)[0] < ox + HEX_FT * 2 and centre_ft(q, r)[1] > oy - HEX_FT * 8 else "Delaware River"
    elif (q, r) != (0, 0):
        title = ""
    tt = f"<title>{title}</title>" if title else ""
    extra = ""
    if (q, r) in road_of: extra += f' data-road="{" ".join(sorted(road_of[(q, r)]))}"'
    if (q, r) in transit_of: extra += f' data-transit="{" ".join(sorted(transit_of[(q, r)]))}"'
    out.append(f'<polygon class="{cls}" data-q="{q}" data-r="{r}" data-d="{dist(q, r)}"{extra} points="{pts}">{tt}</polygon>')
out.append('</g>')
def svg_path(geom):
    geom = geom.simplify(120)
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    d = ""
    for poly in polys:
        for ring in [poly.exterior] + list(poly.interiors):
            d += "M" + "L".join(f"{(x-ox)*R/HEX_FT:.1f},{(oy-y)*R/HEX_FT:.1f}" for x, y in ring.coords) + "Z"
    return d
LABEL_POS = {"West Philly": "left", "Old City": "right", "North Philly": "left", "Fishtown": "right",
             "Northern Liberties": "right", "Manayunk": "left", "Fairmount Park": "left", "Germantown": "right",
             "Northeast": "below", "South Philly": "below", "Airport": "left", "Chestnut Hill": "left",
             "Kensington": "right", "Frankford": "right", "Somerton": "right", "Overbrook": "below",
             "Southwest": "left", "Navy Yard": "right"}
ICON = {
  "eagle": '<path d="M-6.2,-2.2c2.2,-.2 3.8,.4 5,1.6l.8,-2.6c.4,-1 1.6,-1.6 2.6,-1.2l1.6,.6l-1.4,.6l-.2,1.4c1.2,.2 2.2,.8 3,1.8c-1.6,-.4 -3,-.2 -4.2,.6l.6,3.4l-1.4,-1.8l-1.2,2l-.2,-2.6c-1.8,-.6 -3.6,-1.8 -5,-3.8z"/>',
  "port": '<path d="M0,-5v9M-4,1q4,5 8,0M-2.5,-3.5h5"/>',
  "campus": '<path d="M-5,-1l5,-3l5,3l-5,3z"/><path d="M-3,1v2.5q3,2 6,0v-2.5"/>',
  "houses": '<rect x="-5" y="-0.5" width="4" height="4"/><path d="M-5.5,-0.5l2.5,-2.5l2.5,2.5z"/><rect x="1" y="0" width="4" height="3.5"/><path d="M0.5,0l2.5,-2.3l2.5,2.3z"/>',
  "landmark": '<path d="M-3,4v-6l3,-2.5l3,2.5v6z"/><rect x="-0.8" y="-7.5" width="1.6" height="3.5"/>',
  "park": '<path d="M-3,-4.5l2.8,5h-5.6zM3,-3l2.6,4.6h-5.2z"/><rect x="-3.5" y="0.5" width="1" height="2.5"/><rect x="2.5" y="1.6" width="1" height="2"/>',
  "train": '<rect x="-4" y="-4.5" width="8" height="7" rx="1.6"/><rect class="cut" x="-2.8" y="-3.3" width="5.6" height="2.6" rx=".5"/><path d="M-3,3.5l-1.4,2M3,3.5l1.4,2" stroke-width="1.1" stroke-linecap="round"/>',
  "airport": '<path d="M0,-5.5l0.9,3.6l4.6,2.2v1.2l-4.6,-1.1l-0.4,2.8l1.5,1.2v0.9l-2,-0.6l-2,0.6v-0.9l1.5,-1.2l-0.4,-2.8l-4.6,1.1v-1.2l4.6,-2.2z"/>',
}
out.append('<g class="marks" aria-hidden="true">')
for (q, r), t in tiles.items():
    x, y = centre(q, r)
    if t == "water":
        out.append(f'<path class="m-wave" d="M{x-4.5:.1f},{y-1:.1f}q2.2,-2.2 4.5,0t4.5,0M{x-4.5:.1f},{y+2.5:.1f}q2.2,-2.2 4.5,0t4.5,0"/>')
for (q, r), (name, kind) in district.items():
    x, y = centre(q, r)
    out.append(f'<g class="icon i-{kind}" transform="translate({x:.1f} {y:.1f})">{ICON[kind]}</g>')
out.append('</g>')
out.append('<g class="labels" aria-hidden="true">')
for (q, r), (name, kind) in district.items():
    x, y = centre(q, r)
    pos = LABEL_POS.get(name, "below")
    if pos == "below": tx, ty, anc = x, y + R + 5, "middle"
    elif pos == "above": tx, ty, anc = x, y - R - 1.5, "middle"
    elif pos == "left": tx, ty, anc = x - R - 1, y + 2, "end"
    else: tx, ty, anc = x + R + 1, y + 2, "start"
    out.append(f'<text class="d-name" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anc}">{name}</text>')
out.append('</g>')
out.append('<g class="routes" aria-hidden="true">')
for kind, code, name, chain in routes:
    if len(chain) < 2: continue
    d = "M" + "L".join(f"{centre(*k)[0]:.1f},{centre(*k)[1]:.1f}" for k in chain)
    cls = f"road" if kind == "road" else f"transit t-{code.lower()}"
    out.append(f'<path class="{cls}" d="{d}"/>')
for kind, code, name, chain in routes:
    if kind != "road" or len(chain) < 4: continue
    mx, my = centre(*chain[2 * len(chain) // 3])
    w = 5 + 3.2 * len(code)
    out.append(f'<g class="shield" transform="translate({mx:.1f} {my:.1f})"><rect x="{-w/2:.1f}" y="-4.2" width="{w:.1f}" height="8.4" rx="2"/><text y="2.6" text-anchor="middle">{code}</text></g>')
out.append('</g>')
out.append('<path class="border"/>')
out.append('<g class="city" aria-hidden="true">'
           '<rect x="-6" y="-0.5" width="4.4" height="4.4"/><path d="M-6.5,-0.5l2.7,-2.6l2.7,2.6z"/>'
           '<rect x="1.8" y="0.3" width="4.4" height="3.6"/><path d="M1.3,0.3l2.7,-2.4l2.7,2.4z"/>'
           '<rect x="-1.8" y="-6.2" width="3.6" height="10.1"/><path d="M-2.3,-6.2l2.3,-2.9l2.3,2.9z"/>'
           '<rect class="door" x="-0.7" y="1.6" width="1.4" height="2.3"/>'
           '</g>')
out.append('<text class="city-name" x="0" y="21" text-anchor="middle">Philadelphia</text>')
out.append('</svg>')

here = os.path.dirname(os.path.abspath(__file__))
open(os.path.join(here, "..", "_hexmap.svg"), "w").write("\n".join(out))
n_w = sum(1 for t in tiles.values() if t == "water")
print([(k, n, len(c)) for k, _, n, c in routes], "\n", len(tiles), "tiles,", n_w, "water; viewBox", vb, "; max ring", max(dist(*t) for t in tiles))
