# Viewer model schema (assets/viewer.html)

The viewer reads one JSON object from `<script type="application/json" id="model-data">`, where the
template holds the literal placeholder `__MODEL_DATA__`. `scripts/build_viewer.py` does the injection;
never edit the viewer's code.

## Contents
1. Coordinates and units
2. Top-level object
3. meta
4. walls
5. openings
6. rooms
7. railings
8. fixtures and furniture (item types, rotation, palette keys each type uses)
9. views
10. alternatives and palette
11. summary
12. planImage
13. Behaviours and gotchas taken from the viewer code
14. Minimal complete example

## 1. Coordinates and units
- Meters everywhere.
- Plan view: `x` grows to the right, `z` grows **down** the plan. Origin at any plan corner (use the
  top-left corner of the apartment's outer wall line, so all coordinates are positive).
- Height is `y`; finished floor = 0. Eye height for views = 1.6.
- `meta.north` is the angle in degrees of true north relative to "up" on the plan (0 = plan-up is north,
  90 = north points to plan-right). It rotates the compass and the sun.

## 2. Top-level object
| key | required | type |
|---|---|---|
| meta | recommended | object |
| walls | **yes** | array |
| openings | **yes** (may be `[]`) | array |
| rooms | **yes** | array |
| railings | no | array |
| fixtures | no | array (always shown, not affected by alternatives) |
| furniture | no | array (base layout; hidden by the "furniture" toggle) |
| views | no | array (the viewer adds an automatic overview first) |
| alternatives | **yes, at least 1** | array |
| summary | recommended | object |
| planImage | no | object |

Unknown keys are ignored by the viewer, so the build script's extra key `meta.statedArea` is safe.

## 3. meta
```json
{ "title": "דירה 4 חדרים, קומה 7", "source": "תכנית מכירה, Building B", "ceiling": 2.7,
  "north": 0, "statedArea": 98.5, "statedAreaType": "gross", "disclaimer": "..." }
```
- `title`: panel heading. `source`: small line under it (what the plan was and where scale came from).
- `ceiling`: default wall height and ceiling plane height. Default 2.7.
- `statedArea` (build script only): the apartment area printed on the plan, in m², without balconies.
- `statedAreaType` (build script only): `"gross"` (default) or `"net"`. Israeli sales plans usually print
  the contract area, which is measured to the outer face of exterior walls and includes interior walls
  ("gross"); the sum of room polygons is then typically 85-92% of it. If the plan states a net/usable
  area ("שטח נטו"), use `"net"` and the check expects ±10%.
- `disclaimer`: footer text in the panel. If omitted the viewer shows "מודל המחשה בלבד." (or the English
  equivalent with `--lang en`).

## 4. walls
```json
{ "id": "w1", "a": [0, 0], "b": [9.6, 0], "t": 0.25, "h": 2.7 }
```
- Centerline segment from `a` to `b`, thickness `t`, optional height `h` (default meta.ceiling).
- Draw walls continuous; do **not** break them at doors or windows. Openings cut them.
- `id` must be unique; openings reference it.
- Corner joints: the viewer draws each wall as a box exactly `a`→`b`, so two walls that meet at a shared
  endpoint leave a small notch at the outer corner. `build_viewer.py` closes these automatically (at each
  shared endpoint it extends the walls by half the thickness of the walls meeting them, and shifts
  opening offsets to match), so write plain shared endpoints. Make walls that meet actually share the
  exact endpoint coordinate.
- Doorless openings (an arch or passage between hall and living room, an open kitchen side): the viewer
  has no empty-opening type, so end the wall at the passage and continue with a second wall after it.
  This is the one case where a wall is split.
- Typical Israeli new-build thicknesses: exterior 0.25-0.30, ממ"ד walls 0.25-0.30 (concrete),
  interior partitions 0.10-0.12 (gypsum or block), shaft walls 0.10-0.20.

## 5. openings
```json
{ "wall": "w1", "type": "window", "offset": 1.2, "width": 1.6, "sill": 0.9, "head": 2.2 }
{ "wall": "w7", "type": "door", "offset": 0.3, "width": 0.8, "hinge": "start", "into": [3.1, 4.0] }
```
- `type`: `door` (interior leaf, light), `entry` (front door, dark leaf), `window`, `slider`
  (floor-to-head glazing, e.g. to the balcony).
- `offset`: distance along the wall **from `a`** to where the opening starts. `width`: clear width.
  `offset + width` must be ≤ wall length.
- `sill`: windows only, default 0.9. Doors and sliders start at floor.
- `head`: top of opening. Defaults: door/entry 2.1, window 2.2, slider 2.3.
- `hinge`: `start` (hinge at the end nearer `a`) or `end` (default).
- `into`: any point inside the room the leaf opens into. The leaf is drawn open at 90° on that side.
  Without it the leaf goes to the left-hand normal of a→b, which is often wrong, so always give it.
- Windows wider than 1.2 m and all sliders get a central mullion.
- ממ"ד window: usually ~1.0 × 1.0 with sill ~1.0 and a steel shutter. Model as a window.

## 6. rooms
```json
{ "id": "living", "name": "סלון ופינת אוכל", "floor": "main",
  "poly": [[0.125,0.125],[6.2,0.125],[6.2,4.9],[0.125,4.9]], "ceiling": true, "outdoor": false }
```
- `poly`: inner faces of the walls (the clear floor), as a simple polygon, no repeated last point.
  Areas in the summary table are computed from it (shoelace), so tracing the inner face matters.
- `floor`: `main` (living, bedrooms, corridors, kitchen), `wet` (bathrooms, laundry), `balcony`,
  `plain` (storage, shafts, technical).
- `outdoor: true` for balconies and terraces: floor drawn 3 cm lower, no ceiling, and excluded from the
  "net interior" total.
- `ceiling: false` to skip the ceiling (also excludes the room from the interior total).
- `name` is inserted as HTML inside the label: plain text, no `<`.
- Open-plan living+kitchen can be one room or two touching polygons. Two polygons give two area lines,
  which buyers usually find clearer.

## 7. railings
```json
{ "a": [6.4, 5.1], "b": [9.6, 5.1], "h": 1.05 }
```
Glass balustrade with a top rail, along a balcony's open edge. Default height 1.05.

## 8. fixtures and furniture
```json
{ "type": "sofa", "x": 2.4, "z": 3.6, "w": 2.2, "d": 0.9, "rot": 180, "color": "#8a8f86" }
```
- `x`,`z`: footprint center. `w`: width along the item's own left-right. `d`: depth front-back.
- `rot` (degrees): direction the **front** faces. 0 = +z (plan down), 90 = +x (plan right),
  180 = -z (plan up), 270 = -x (plan left). The back of a sofa/bed/wardrobe/counter is opposite the
  front, so an item against the top wall of a room faces 0; against the left wall faces 90.
- After rotation by 90 or 270 the item's `w` runs along plan `z`.
- `h`: only used by `box`. `color`: overrides the palette for that item. `seats`: diningTable only.
- `fixtures[]` = things the plan shows as built-in (kitchen run, sink, cooktop, fridge space, toilet,
  basin, shower, bath, washer space). They stay in every alternative.
- `furniture[]` = movable items. An alternative's own `furniture` array **replaces** this list.

| type | built shape and default heights | palette keys used |
|---|---|---|
| sofa | seat 0.42, back on rear edge, two arms | sofa |
| armchair | same as sofa, use w≈0.8 d≈0.8 | sofa |
| coffeeTable | top at 0.42 | wood, metal |
| diningTable | top 0.77, four legs, chairs added automatically from `seats` (default 4; >4 adds end chairs); chairs sit 0.18 m outside the edge | wood, metal |
| roundTable | disc top 0.75, `w` = diameter, no chairs | wood, metal |
| chair | seat 0.47 with back on rear edge | wood (or color), metal |
| tvUnit | low unit 0.45 + TV panel on the rear edge | wood |
| sideboard | 0.75 high | wood |
| rug | flat, no shadow | rug |
| bed | frame, mattress, headboard on rear edge, blanket; w ≥ 1.2 gets two pillows | wood, textile, accent |
| nightstand | 0.5 high + lamp | wood, accent |
| wardrobe | 2.4 high with door seams on the front | upper |
| desk | top 0.76 | wood, metal |
| shelves | 5 shelves, 2.1 high | wood, metal |
| plant | pot + foliage, ~1.1 high | fixed colors |
| floorLamp | 1.6 high | metal |
| counter | base cabinets 0.86 + top 0.04 (total 0.90), plinth set back from the front | kitchenFront, counter |
| upperCabinets | 0.75 high, bottom at 1.525 | upper |
| sink | steel plate on counter height + tap at rear | fixed steel |
| cooktop | black glass on counter height | fixed |
| hood | steel box at 1.6 | fixed steel |
| fridge | 1.85 high steel | fixed steel |
| toilet | bowl + cistern at rear | fixture |
| vanity | cabinet + top at 0.88 + mirror on rear edge | wood, fixture |
| basin | slab at 0.82 | fixture |
| bathtub | 0.55 high | fixture |
| shower | tray + one glass panel on the +x side (local) | fixture |
| washer | 0.85 high with door on front | fixed white |
| dryingRack | rods at 1.2 | metal |
| box | generic, height `h` (default 0.8) | wood |

Unknown types fall back to `box`. Sink and cooktop are flat plates: place them on top of a `counter`
(same x,z area) or they float at counter height.

Typical sizes (m): sofa 3-seat 2.2×0.9, 2-seat 1.7×0.9, corner sofa model as two sofas; armchair
0.8×0.8; coffee table 1.1×0.6; dining for 4 1.2×0.8, for 6 1.8×0.9, for 8 2.2×1.0 (add ~0.6 m per
side for chairs pulled out); double bed 1.6×2.0 (Israeli standard), queen 1.8×2.0, single 0.9×1.9;
nightstand 0.45×0.4; wardrobe depth 0.6; desk 1.2×0.6; kitchen counter depth 0.6; uppers depth 0.35;
fridge 0.7×0.7; toilet 0.38×0.65; vanity 0.8×0.5; shower 0.9×0.9; bath 1.7×0.7; washer 0.6×0.6.

## 9. views
```json
{ "name": "כניסה לסלון", "pos": [1.0, 1.6, 6.8], "target": [4.5, 1.3, 2.0], "note": "..." }
```
- `pos[1] < 2.2` switches the viewer into eye-level mode (wider FOV, drag to look around, no zoom).
  Always use 1.6.
- `target`: the point looked at. Keep its y around 1.2-1.4 for a natural horizon.
- `pos` must be inside a room polygon and at least ~0.3 m from walls, or the camera starts inside a wall.
- `note`: one line shown under the view chips: why this view matters to a buyer.
- The viewer prepends an automatic overview (bird's-eye) view; do not add one.

## 10. alternatives and palette
```json
{ "id": "warm", "name": "מינימליזם חם",
  "desc": "פרקט אלון בהיר, קירות שמנת, חזיתות מטבח בגוון חול, ריפוד פשתן בז', מתכת שחורה.",
  "render": "warm minimalism: light oak planks, cream walls, sand handleless kitchen, beige linen, black metal",
  "furniture": [ ... optional, replaces base furniture ... ],
  "palette": {
    "floorMain":    { "color": "#d9cbb5", "pattern": "wood", "size": [0.2, 1.2] },
    "floorWet":     { "color": "#cfcac2", "pattern": "tile", "size": [0.6, 0.6] },
    "floorBalcony": { "color": "#bdb6aa", "pattern": "concrete", "size": [0.6, 0.6] },
    "floorPlain":   { "color": "#cfcac2", "pattern": "plain" },
    "wall": "#f4f0e8", "kitchenFront": "#e8e1d4", "counter": "#efece6", "upper": "#ede6da",
    "sofa": "#b9a98f", "textile": "#efe9df", "wood": "#a7825c", "metal": "#2e2b28",
    "rug": "#d8ccb8", "accent": "#8c6d4f", "fixture": "#f7f7f5"
  } }
```
- Floor specs: `pattern` is `tile | wood | terrazzo | concrete | plain`; `size` is the tile/plank size
  in meters `[along x, along z]` (default 0.6×0.6). Plank floors: e.g. `[0.2, 1.2]`.
- All 11 string keys should be present; a missing one leaves items of that key at the default grey.
- `desc`: one objective sentence on materials and colours only, shown on the card. No mood words and
  no "suits whom" line.
- `render` (optional, English): style keywords used by the "render prompt" button: materials, finishes
  and colours, no lighting (the prompt makes the windows the only light source). Without it the prompt
  falls back to `name` and `desc`.
- The swatches on each card show floorMain, wall, kitchenFront, sofa, wood, accent: make those six
  distinct across alternatives so the cards read differently at a glance.
- The first alternative is applied on load.

## 11. summary
```json
{ "observations": ["..."], "assumptions": ["..."] }
```
Lists shown in the panel ("worth noticing" and "assumptions"). Items are inserted as HTML: plain text,
avoid `<`.

## 12. planImage
```json
{ "src": "data:image/png;base64,...", "x": -0.4, "z": -0.3, "width": 11.2, "depth": 8.6 }
```
Optional overlay of the original plan on the floor (toggle in the panel). `x`,`z` = where the image's
top-left corner falls in model coordinates; `width`,`depth` = the image's size in meters at the scale you
established. Compute it from the pixel scale rather than eyeballing: if the plan image is `Wpx × Hpx`,
the model origin (0,0) sits at pixel `(ox, oy)` and the scale is `k` pixels per meter, then
`x = -ox/k`, `z = -oy/k`, `width = Wpx/k`, `depth = Hpx/k`. Turn the overlay on in a test render (or
reason through one wall corner) to confirm it lines up. Do not paste base64 yourself: put `"src": "@plan"` (or omit `src`) and pass
`--plan-image path` to `build_viewer.py`, which embeds a downscaled copy. If `planImage` is absent the
toggle is hidden.

## 13. Behaviours and gotchas from the viewer code
- Model bounds (camera framing, sun, shadows) come from wall endpoints and room polygons only.
- Room labels show only when the camera is higher than 3 m (overview), and only if "room names" is on.
- Double-click/tap on any floor moves the camera to eye level there.
- Ceilings are one-sided (visible from below, invisible from above), so the overview sees into rooms.
- Wall tops are drawn dark, like a section cut.
- Door leaves are drawn fully open; check that an open leaf does not collide with furniture.
- The viewer UI text is Hebrew and right-to-left. `build_viewer.py --lang en` swaps only the fixed
  interface strings for English (no logic change). Model strings (titles, room names, notes) are yours:
  write them in the user's language.
- The viewer loads three.js 0.160 from cdn.jsdelivr.net, so the file needs internet to render.
- Two buttons over the 3D view: "copy view" copies the canvas to the clipboard as PNG (room labels are
  not included). Where the browser blocks clipboard access, typically inside an embedded preview, it
  opens the image in a window for right-click "Copy image", with a download button; it never downloads
  on its own, and "render prompt" copies an English render
  prompt built from the camera (room, area, ceiling, facing direction from `meta.north`), the selected
  alternative (`render`, palette hex values, floor pattern of the room) and the items in view. Its light
  section is strict: the windows and glass doors are the only light source (it names which way the
  room's openings face), every lamp is off, and no openings may be added. If the
  clipboard is blocked the prompt opens in a box for manual copy.
- Render album (panel section): the user adds realistic renders by pasting (Ctrl/Cmd+V), dropping, or
  picking image files. Each is stored as a JPEG (max 1600 px) with the camera pose, view name and
  alternative, so "go to this view" restores both. Each render can be named in its lightbox; the name
  shows under the thumbnail and is the default file name. Every download (render, album file, view image
  fallback) first asks for a file name, prefilled. Albums persist in the browser's IndexedDB per
  apartment; "save file with album" downloads a copy of the page with them in
  `<script type="application/json" id="album-data">`. The build script leaves that block as `[]`.

## 14. Minimal complete example
A 1-room studio with a balcony, enough to see every section once:
```json
{
  "meta": { "title": "Studio", "source": "example", "ceiling": 2.7, "north": 0, "statedArea": 27, "statedAreaType": "net" },
  "walls": [
    { "id": "n", "a": [0,0], "b": [6,0], "t": 0.25 },
    { "id": "e", "a": [6,0], "b": [6,5], "t": 0.25 },
    { "id": "s", "a": [6,5], "b": [0,5], "t": 0.25 },
    { "id": "w", "a": [0,5], "b": [0,0], "t": 0.25 }
  ],
  "openings": [
    { "wall": "w", "type": "entry", "offset": 0.5, "width": 1.0, "hinge": "start", "into": [1,4] },
    { "wall": "s", "type": "slider", "offset": 1.5, "width": 2.4 }
  ],
  "rooms": [
    { "id": "r", "name": "Living", "floor": "main", "poly": [[0.125,0.125],[5.875,0.125],[5.875,4.875],[0.125,4.875]] },
    { "id": "b", "name": "Balcony", "floor": "balcony", "outdoor": true, "poly": [[0,5.125],[6,5.125],[6,6.6],[0,6.6]] }
  ],
  "railings": [ { "a": [0,6.6], "b": [6,6.6] } ],
  "fixtures": [ { "type": "counter", "x": 5.55, "z": 1.5, "w": 2.4, "d": 0.6, "rot": 270 } ],
  "furniture": [ { "type": "sofa", "x": 2.5, "z": 0.6, "w": 2.0, "d": 0.9, "rot": 0 } ],
  "views": [ { "name": "From the door", "pos": [0.8,1.6,4.2], "target": [5,1.3,1], "note": "First impression." } ],
  "alternatives": [ { "id": "a", "name": "Light", "desc": "", "palette": {
    "floorMain": {"color":"#d9cbb5","pattern":"wood","size":[0.2,1.2]},
    "floorWet": {"color":"#cfcac2","pattern":"tile","size":[0.6,0.6]},
    "floorBalcony": {"color":"#bdb6aa","pattern":"concrete","size":[0.6,0.6]},
    "floorPlain": {"color":"#cfcac2","pattern":"plain"},
    "wall":"#f4f0e8","kitchenFront":"#e8e1d4","counter":"#efece6","upper":"#ede6da","sofa":"#b9a98f",
    "textile":"#efe9df","wood":"#a7825c","metal":"#2e2b28","rug":"#d8ccb8","accent":"#8c6d4f","fixture":"#f7f7f5" } } ],
  "summary": { "observations": [], "assumptions": [] }
}
```
