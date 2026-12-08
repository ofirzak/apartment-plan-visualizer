#!/usr/bin/env python3
"""
Validate an apartment model JSON and inject it into the bundled 3D viewer.

    python build_viewer.py model.json -o apartment.html [--lang he|en] [--plan-image plan.png]

What it does (the viewer's own code is never modified):
  1. Checks the model against the viewer schema (references/schema.md) and stops on hard errors.
  2. Closes L-corner notches by extending one wall per corner by half the other wall's thickness
     (and shifting that wall's opening offsets), unless --no-fix-corners.
  3. Optionally embeds the original plan image as the floor overlay (planImage.src).
  4. Writes a copy of assets/viewer.html with the model in place of __MODEL_DATA__.
  5. Prints a report: room areas, net total vs the stated area, and warnings worth a buyer's attention
     (furniture overlaps, tight gaps, blocked door swings, cameras inside walls...).

Standard library only (Pillow is used for the plan image if installed). Exit code 1 on errors.
"""
import argparse, base64, io, json, math, os, sys
from itertools import combinations

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TEMPLATE = os.path.join(HERE, "..", "assets", "viewer.html")

FLOOR_TYPES = {"main", "wet", "balcony", "plain"}
OPENING_TYPES = {"door", "entry", "window", "slider"}
PATTERNS = {"tile", "wood", "terrazzo", "concrete", "plain"}
PALETTE_STRINGS = ["wall", "kitchenFront", "counter", "upper", "sofa", "textile", "wood", "metal",
                   "rug", "accent", "fixture"]
PALETTE_FLOORS = ["floorMain", "floorWet", "floorBalcony", "floorPlain"]
ITEM_TYPES = {"sofa", "armchair", "coffeeTable", "diningTable", "roundTable", "chair", "tvUnit",
              "sideboard", "rug", "bed", "nightstand", "wardrobe", "desk", "shelves", "plant",
              "floorLamp", "counter", "upperCabinets", "sink", "cooktop", "hood", "fridge", "toilet",
              "vanity", "basin", "bathtub", "shower", "washer", "dryingRack", "box"}
# items that are not on the floor, or sit on/with another item, are skipped in collision checks
NON_FLOOR = {"rug", "upperCabinets", "hood", "sink", "cooktop", "dryingRack", "basin"}
# small items are not checked for walkway gaps
SMALL = NON_FLOOR | {"plant", "floorLamp", "nightstand", "chair"}
# pairs that are meant to sit close together
CLOSE_PAIRS = {frozenset(p) for p in [("sofa", "coffeeTable"), ("armchair", "coffeeTable"),
               ("sofa", "armchair"), ("bed", "nightstand"), ("desk", "chair"), ("counter", "fridge"),
               ("toilet", "vanity"), ("toilet", "basin"), ("counter", "washer"), ("vanity", "shower"),
               ("vanity", "bathtub"), ("toilet", "shower"), ("toilet", "bathtub"), ("sofa", "sofa"),
               ("counter", "counter"), ("wardrobe", "wardrobe"), ("wardrobe", "desk"),
               ("tvUnit", "sideboard"), ("shelves", "desk"), ("washer", "washer")]}
WALKWAY = 0.80
TABLES = {"diningTable", "roundTable", "desk", "coffeeTable"}

EN_UI = [
    ('<html lang="he" dir="rtl">', '<html lang="en" dir="ltr">'),
    ("גרירה: סיבוב · צביטה/גלגלת: זום · הקשה כפולה על הרצפה: לעמוד שם",
     "Drag: rotate · Pinch/wheel: zoom · Double-tap the floor: stand there"),
    ("<h2>מבטים</h2>", "<h2>Views</h2>"),
    ("<h2>חלופות עיצוב</h2>", "<h2>Design alternatives</h2>"),
    ("<h2>שכבות</h2>", "<h2>Layers</h2>"),
    ("checked> ריהוט</label>", "checked> Furniture</label>"),
    ("checked> שמות חדרים</label>", "checked> Room names</label>"),
    ('id="tPlan"> התכנית המקורית על הרצפה</label>', 'id="tPlan"> Original plan on the floor</label>'),
    ("<h2>שטחים (מחושבים מהמודל)</h2>", "<h2>Areas (computed from the model)</h2>"),
    ("<h2>כדאי לשים לב</h2>", "<h2>Worth noticing</h2>"),
    ("<h2>הנחות</h2>", "<h2>Assumptions</h2>"),
    ('מ"ר</span>', "m²</span>"),
    ("name: 'מבט על'", "name: 'Overview'"),
    ("'כל הדירה מלמעלה. גררו לסיבוב.'", "'The whole apartment from above. Drag to rotate.'"),
    ('סה"כ פנים הדירה (נטו)', "Total interior (net)"),
    ("'עומדים במקום שבחרתם. גררו כדי להסתכל סביב.'", "'Standing where you tapped. Drag to look around.'"),
    ("'מודל המחשה בלבד.'", "'Illustrative model only.'"),
    ("|| 'דירה'", "|| 'Apartment'"),
    ('title="העתקת המבט הנוכחי כתמונה">&#128247; העתקת המבט</button>', 'title="Copy the current view as an image">&#128247; Copy view</button>'),
    ('title="פרומפט באנגלית למודל תמונה, להדבקה יחד עם התמונה">&#10024; פרומפט להדמיה</button>',
     'title="Prompt for an image model, paste it together with the image">&#10024; Render prompt</button>'),
    ("ההעתקה האוטומטית נחסמה. אפשר לסמן ולהעתיק ידנית:", "Automatic copy was blocked. Select and copy manually:"),
    ('id="pbClose">סגירה</button>', 'id="pbClose">Close</button>'),
    ("'התמונה הועתקה. מדביקים במודל התמונה יחד עם הפרומפט.'", "'Image copied. Paste it into your image model together with the prompt.'"),
    ("'העתקה אוטומטית נחסמה, אפשר להעתיק מהחלון.'", "'Automatic copy was blocked, copy it from the window.'"),
    ('הדפדפן חסם העתקה אוטומטית. לחיצה ימנית על התמונה ← "העתקת תמונה" (בטלפון: לחיצה ארוכה).',
     'The browser blocked automatic copy. Right-click the image and choose "Copy image" (on a phone: long-press).'),
    ('id="ibDl">הורדה</button>', 'id="ibDl">Download</button>'),
    ('id="ibClose" class="pri">סגירה</button>', 'id="ibClose" class="pri">Close</button>'),
    ("'הפרומפט (באנגלית) הועתק. מדביקים במודל התמונה יחד עם התמונה.'", "'Prompt copied. Paste it into your image model together with the image.'"),
    (".rlabel{direction:rtl;", ".rlabel{direction:ltr;"),
    ("td.n{text-align:left;", "td.n{text-align:right;"),
]

errors, warnings = [], []
def err(m): errors.append(m)
def warn(m): warnings.append(m)

# ---------------- geometry ----------------
def area(poly):
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))) / 2

def inside(pt, poly):
    x, z = pt; c = False
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c

def seg_pt_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L2))
    return math.hypot(px - ax - t * dx, pz - az - t * dz)

def rect(cx, cz, w, d, rot_deg, grow=0.0):
    """Footprint corners. Local x = width, local z = depth; rot about y as in three.js."""
    r = math.radians(rot_deg or 0); c, s = math.cos(r), math.sin(r)
    hw, hd = w / 2 + grow, d / 2 + grow
    out = []
    for lx, lz in [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]:
        out.append((cx + lx * c + lz * s, cz - lx * s + lz * c))
    return out

def overlap(P, Q):
    for poly in (P, Q):
        for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
            nx, nz = z2 - z1, x1 - x2
            a = [nx * x + nz * z for x, z in P]; b = [nx * x + nz * z for x, z in Q]
            if max(a) <= min(b) or max(b) <= min(a):
                return False
    return True

def poly_dist(P, Q):
    if overlap(P, Q): return 0.0
    d = float("inf")
    for A, B in ((P, Q), (Q, P)):
        for p in A:
            for a, b in zip(B, B[1:] + B[:1]):
                d = min(d, seg_pt_dist(p, a, b))
    return d

def wall_len(w):
    return math.hypot(w["b"][0] - w["a"][0], w["b"][1] - w["a"][1])

def wall_rect(w, s0=0.0, s1=None, grow=0.0):
    L = wall_len(w); s1 = L if s1 is None else s1
    ux, uz = (w["b"][0] - w["a"][0]) / L, (w["b"][1] - w["a"][1]) / L
    nx, nz = -uz, ux; ht = w["t"] / 2 + grow
    a = (w["a"][0] + ux * s0, w["a"][1] + uz * s0); b = (w["a"][0] + ux * s1, w["a"][1] + uz * s1)
    return [(a[0] + nx * ht, a[1] + nz * ht), (b[0] + nx * ht, b[1] + nz * ht),
            (b[0] - nx * ht, b[1] - nz * ht), (a[0] - nx * ht, a[1] - nz * ht)]

# ---------------- checks ----------------
def num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
def pt(v): return isinstance(v, list) and len(v) == 2 and all(num(x) for x in v)

def check_structure(D):
    for k in ("walls", "openings", "rooms", "alternatives"):
        if not isinstance(D.get(k), list):
            err(f"top-level '{k}' must be an array")
    if errors: return
    if not D["alternatives"]: err("at least one alternative is required")
    ids = set()
    for w in D["walls"]:
        if w.get("id") in ids: err(f"duplicate wall id {w.get('id')}")
        ids.add(w.get("id"))
        if not (pt(w.get("a")) and pt(w.get("b")) and num(w.get("t"))):
            err(f"wall {w.get('id')}: needs a:[x,z], b:[x,z], t"); continue
        if wall_len(w) < 0.05: err(f"wall {w['id']}: zero length")
        if not 0.05 <= w["t"] <= 0.6: warn(f"wall {w['id']}: thickness {w['t']} m is unusual")
    for r in D["rooms"]:
        poly = r.get("poly")
        if not (isinstance(poly, list) and len(poly) >= 3 and all(pt(p) for p in poly)):
            err(f"room {r.get('id')}: poly needs ≥3 [x,z] points"); continue
        if r.get("floor") not in FLOOR_TYPES: err(f"room {r.get('id')}: floor must be one of {sorted(FLOOR_TYPES)}")
        if "<" in str(r.get("name", "")): err(f"room {r.get('id')}: name must not contain '<'")
        if area(poly) < 0.5: warn(f"room {r.get('id')}: area {area(poly):.2f} m² is tiny, check the polygon")
    for a in D["alternatives"]:
        pal = a.get("palette") or {}
        miss = [k for k in PALETTE_STRINGS + PALETTE_FLOORS if k not in pal]
        if miss: warn(f"alternative {a.get('id')}: palette missing {', '.join(miss)}")
        for k in PALETTE_FLOORS:
            f = pal.get(k)
            if isinstance(f, dict) and f.get("pattern", "plain") not in PATTERNS:
                err(f"alternative {a.get('id')}: {k}.pattern must be one of {sorted(PATTERNS)}")
    for s in (D.get("summary") or {}).get("observations", []) + (D.get("summary") or {}).get("assumptions", []):
        if "<" in s: warn(f"summary item contains '<' (inserted as HTML): {s[:40]}")

def check_openings(D):
    walls = {w["id"]: w for w in D["walls"]}
    by_wall = {}
    for o in D["openings"]:
        w = walls.get(o.get("wall"))
        if not w: err(f"opening on unknown wall '{o.get('wall')}'"); continue
        if o.get("type") not in OPENING_TYPES: err(f"opening on {w['id']}: type must be one of {sorted(OPENING_TYPES)}"); continue
        if not (num(o.get("offset")) and num(o.get("width"))): err(f"opening on {w['id']}: offset and width required"); continue
        L = wall_len(w)
        if o["offset"] < -0.01 or o["offset"] + o["width"] > L + 0.01:
            err(f"opening on {w['id']} ({o['type']}) runs past the wall: offset {o['offset']} + width {o['width']} > length {L:.2f}")
        if o["type"] in ("door", "entry") and "into" not in o:
            warn(f"door on {w['id']} at offset {o['offset']}: no 'into' point, leaf side is a guess")
        if o["type"] == "door" and not 0.6 <= o["width"] <= 1.0:
            warn(f"interior door on {w['id']}: width {o['width']} m is unusual (typ. 0.8-0.9)")
        by_wall.setdefault(w["id"], []).append(o)
    for wid, ops in by_wall.items():
        ops = sorted(ops, key=lambda o: o["offset"])
        for p, q in zip(ops, ops[1:]):
            if q["offset"] < p["offset"] + p["width"] - 0.01:
                err(f"openings overlap on wall {wid} at offsets {p['offset']} and {q['offset']}")

def fix_corners(D):
    """At every shared endpoint, extend each wall by half the thickest non-collinear wall meeting there.
    Closes the notch the viewer would leave at L and T corners; overlaps inside walls are invisible."""
    ws = D["walls"]; tol = 0.01; n = 0
    unit = lambda w: [(w["b"][k] - w["a"][k]) / wall_len(w) for k in (0, 1)]
    orig = [{"a": list(w["a"]), "b": list(w["b"])} for w in ws]
    for i, wi in enumerate(ws):
        ui = unit(wi)
        for end in ("a", "b"):
            P = orig[i][end]; ext = 0
            for j, wj in enumerate(ws):
                if j == i: continue
                if not any(math.hypot(P[0] - orig[j][e][0], P[1] - orig[j][e][1]) <= tol for e in ("a", "b")): continue
                uj = unit(wj)
                if abs(ui[0] * uj[1] - ui[1] * uj[0]) < 0.1: continue  # collinear continuation
                ext = max(ext, wj["t"] / 2)
            if not ext: continue
            n += 1
            if end == "a":
                wi["a"] = [round(wi["a"][k] - ui[k] * ext, 4) for k in (0, 1)]
                for o in D["openings"]:
                    if o.get("wall") == wi["id"]: o["offset"] = round(o["offset"] + ext, 4)
            else:
                wi["b"] = [round(wi["b"][k] + ui[k] * ext, 4) for k in (0, 1)]
    return n

def item_fp(it, grow=0.0):
    w, d = it["w"], it["d"]
    if it["type"] == "diningTable":  # include chairs
        n = it.get("seats", 4); long = d >= w
        if long: w += 0.8; d += 0.8 if n > 4 else 0
        else: d += 0.8; w += 0.8 if n > 4 else 0
    return rect(it["x"], it["z"], w, d, it.get("rot", 0), grow)

def label(it):
    return f"{it['type']}@({it['x']:.2f},{it['z']:.2f})"

def check_items(D, items, tag):
    rooms = [r for r in D["rooms"]]
    walls = D["walls"]
    for it in items:
        if not all(num(it.get(k)) for k in ("x", "z", "w", "d")):
            err(f"{tag}: item {it.get('type')} needs x, z, w, d"); return
        if it.get("type") not in ITEM_TYPES: warn(f"{tag}: unknown type '{it.get('type')}' will render as a box")
    floor = [it for it in items if it["type"] not in NON_FLOOR]
    for it in items:
        if not any(inside((it["x"], it["z"]), r["poly"]) for r in rooms):
            warn(f"{tag}: {label(it)} is not inside any room")
    # walls (minus openings, so items may sit in front of windows)
    for it in floor:
        fp = item_fp(it, -0.03)
        for w in walls:
            if overlap(fp, wall_rect(w)):
                warn(f"{tag}: {label(it)} crosses wall {w['id']}"); break
    # door swings
    wmap = {w["id"]: w for w in walls}
    for o in D["openings"]:
        if o.get("type") not in ("door", "entry") or o.get("wall") not in wmap: continue
        w = wmap[o["wall"]]; L = wall_len(w)
        ux, uz = (w["b"][0] - w["a"][0]) / L, (w["b"][1] - w["a"][1]) / L
        nx, nz = -uz, ux
        hs = o["offset"] if o.get("hinge") == "start" else o["offset"] + o["width"]
        hx, hz = w["a"][0] + ux * hs, w["a"][1] + uz * hs
        if o.get("into") and (o["into"][0] - hx) * nx + (o["into"][1] - hz) * nz < 0: nx, nz = -nx, -nz
        mid = o["offset"] + o["width"] / 2
        cx = w["a"][0] + ux * mid + nx * (w["t"] / 2 + o["width"] / 2)
        cz = w["a"][1] + uz * mid + nz * (w["t"] / 2 + o["width"] / 2)
        swing = rect(cx, cz, o["width"], o["width"], math.degrees(math.atan2(nx, nz)), -0.05)
        for it in floor:
            if overlap(item_fp(it), swing):
                warn(f"{tag}: {label(it)} is in the swing of the {o['type']} on wall {w['id']}")
    # overlaps and walkway gaps
    for a, b in combinations(floor, 2):
        pair = frozenset((a["type"], b["type"]))
        if "chair" in pair and pair & TABLES:
            continue  # chairs tuck under tables and desks
        fa, fb = item_fp(a, -0.02), item_fp(b, -0.02)
        if overlap(fa, fb):
            warn(f"{tag}: {label(a)} overlaps {label(b)}"); continue
        if a["type"] in SMALL or b["type"] in SMALL or pair in CLOSE_PAIRS: continue
        seg = [(a["x"], a["z"]), (b["x"], b["z"])]
        if any(overlap(seg, wall_rect(w, grow=-0.01)) for w in walls):
            continue  # a wall separates them, so the gap is not a walkway
        g = poly_dist(item_fp(a), item_fp(b))
        if 0.05 < g < WALKWAY:
            warn(f"{tag}: only {g:.2f} m between {label(a)} and {label(b)} (walkway ≥ {WALKWAY} m), check this is not a passage")

def check_views(D):
    for v in D.get("views", []):
        p = v.get("pos")
        if not (isinstance(p, list) and len(p) == 3): err(f"view '{v.get('name')}': pos must be [x,1.6,z]"); continue
        if abs(p[1] - 1.6) > 0.2: warn(f"view '{v.get('name')}': eye height {p[1]} (use 1.6)")
        if not any(inside((p[0], p[2]), r["poly"]) for r in D["rooms"]):
            warn(f"view '{v.get('name')}': camera is not inside any room")
        for w in D["walls"]:
            if seg_pt_dist((p[0], p[2]), w["a"], w["b"]) < w["t"] / 2 + 0.25:
                warn(f"view '{v.get('name')}': camera within 25 cm of wall {w['id']}"); break

def area_report(D):
    lines, net, outdoor = [], 0.0, 0.0
    for r in D["rooms"]:
        a = area(r["poly"])
        if r.get("outdoor") or r.get("ceiling") is False: outdoor += a
        else: net += a
        lines.append(f"  {r.get('name', r.get('id'))}: {a:.1f} m²" + ("  (outdoor/excluded)" if r.get("outdoor") or r.get("ceiling") is False else ""))
    lines.append(f"  NET INTERIOR (sum of rooms): {net:.1f} m²")
    if outdoor: lines.append(f"  balconies/excluded: {outdoor:.1f} m²")
    meta = D.get("meta") or {}
    st = meta.get("statedArea")
    if num(st) and st > 0:
        kind = meta.get("statedAreaType", "gross")
        ratio = net / st
        lines.append(f"  stated area: {st} m² ({kind}); rooms sum = {ratio*100:.0f}% of it")
        if kind == "net" and abs(ratio - 1) > 0.10:
            warn(f"AREA CHECK: rooms sum {net:.1f} m² is {abs(ratio-1)*100:.0f}% off the stated net area {st} m², scale or polygons are probably wrong")
        if kind == "gross" and not 0.80 <= ratio <= 0.97:
            warn(f"AREA CHECK: rooms sum {net:.1f} m² is {ratio*100:.0f}% of the stated gross area {st} m² (expected ~85-92%), scale or polygons are probably wrong")
    else:
        lines.append("  no meta.statedArea given, area cross-check skipped")
    return "\n".join(lines)

def embed_plan(D, path):
    pi = D.get("planImage")
    if not isinstance(pi, dict) or not all(num(pi.get(k)) for k in ("x", "z", "width", "depth")):
        warn("--plan-image given but planImage {x,z,width,depth} missing in the model, overlay skipped"); return
    raw = open(path, "rb").read(); mime = "image/png"
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw)); im.thumbnail((1600, 1600))
        buf = io.BytesIO()
        if im.mode in ("RGBA", "LA", "P"): im.save(buf, "PNG", optimize=True)
        else: im.convert("RGB").save(buf, "JPEG", quality=80); mime = "image/jpeg"
        raw = buf.getvalue()
    except Exception:
        ext = os.path.splitext(path)[1].lower()
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/png")
    pi["src"] = f"data:{mime};base64," + base64.b64encode(raw).decode()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model"); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--template", default=DEFAULT_TEMPLATE)
    ap.add_argument("--lang", choices=["he", "en"], default="he")
    ap.add_argument("--plan-image")
    ap.add_argument("--no-fix-corners", action="store_true")
    a = ap.parse_args()

    D = json.load(open(a.model, encoding="utf-8"))
    check_structure(D)
    if not errors:
        check_openings(D)
    if not errors:
        if not a.no_fix_corners:
            n = fix_corners(D)
            if n: print(f"extended {n} wall end(s) to close corner joints")
        check_items(D, D.get("fixtures", []) + D.get("furniture", []), "base")
        for alt in D["alternatives"]:
            if alt.get("furniture"):
                check_items(D, D.get("fixtures", []) + alt["furniture"], f"alt {alt.get('id')}")
        check_views(D)
    if errors:
        print("ERRORS (nothing written):"); [print("  - " + e) for e in errors]; sys.exit(1)

    pi = D.get("planImage")
    if a.plan_image: embed_plan(D, a.plan_image)
    elif isinstance(pi, dict) and not str(pi.get("src", "")).startswith("data:"):
        D.pop("planImage")  # placeholder without image: hide the toggle

    html = open(a.template, encoding="utf-8").read()
    if html.count("__MODEL_DATA__") != 1: print("template must contain __MODEL_DATA__ exactly once"); sys.exit(1)
    if a.lang == "en":
        for old, new in EN_UI:
            if old not in html: print(f"warning: UI string not found for --lang en: {old[:40]}")
            html = html.replace(old, new)
    title = (D.get("meta") or {}).get("title")
    if title: html = html.replace("<title>Apartment Plan Visualizer</title>", f"<title>{title.replace('<', '')}</title>", 1)
    payload = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace("__MODEL_DATA__", payload)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(html)

    print(f"wrote {a.out} ({len(html)//1024} KB)")
    print("AREAS"); print(area_report(D))
    if warnings:
        print(f"WARNINGS ({len(warnings)}):"); [print("  - " + w) for w in warnings]
    else:
        print("no warnings")

if __name__ == "__main__":
    main()
