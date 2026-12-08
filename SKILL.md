---
name: apartment-plan-visualizer
description: Turn an apartment floor plan (image, PDF, phone photo, or a developer's sales brochure page) into an interactive 3D model with eye-level interior views and 5 design alternatives, so a buyer or investor can feel how the apartment will look and live. Use whenever someone shares a residential floor plan and wants to see it, imagine it, furnish it, check what fits, or compare two or more new-build apartments, in Hebrew or English ("how will this apartment look", "help me imagine this plan", "compare these two apartments", "איך הדירה הזאת תיראה", "תעזור לי לדמיין את התכנית", "להשוות בין שתי דירות"), even if they don't ask for 3D explicitly.
---

# Apartment Plan Visualizer

Help a non-professional (a buyer or investor choosing between new-build apartments) get a feel for an
apartment from its floor plan: a basic 3D model, 2-3 eye-level views, 5 design directions, and a
short list of things worth noticing. You are not acting as an architect, interior designer or surveyor,
and the output is an illustration, not a measurement.

Files in this skill:
- `assets/viewer.html`: the 3D viewer template. Never rewrite its logic. You only produce model data.
- `references/schema.md`: the exact data schema the viewer reads, item types, rotation rules, typical
  sizes, and gotchas. **Read it before writing the model.**
- `scripts/build_viewer.py`: validates the model, closes wall corners, embeds the plan image, injects the
  JSON into a copy of the viewer and prints an area and clearance report.

## Workflow

### 1. Read the plan
Look at the plan closely (for a PDF, render the relevant page to an image and view it; for a brochure,
find the page with the specific apartment's plan, not the typical-floor or site plan). Zoom into crops
when text is small. Identify:
- rooms and their names as printed, the apartment's outer boundary, exterior vs interior walls
- doors (and which way they swing), the entry door, windows, balcony sliders
- the safe room (ממ"ד): thick concrete walls, small window with a shutter, heavy door
- wet areas (bathrooms, guest toilet, laundry), kitchen run and its location
- balconies (שמש or covered), service balcony (מרפסת שירות), storage, shafts
- printed dimensions, the stated area(s), the north arrow, apartment and floor number

Write down anything you cannot read (a smudged dimension, an unclear door, an unlabelled room) and how
you resolved it. Guessing silently is the failure that hurts a buyer most, because a confident-looking
3D model hides the guess.

### 2. Establish scale
Pick the most reliable source available, in this order, and record which one you used:
1. Written dimensions on the plan (room sizes like 3.40×4.10, or dimension strings).
2. The stated total area: trace the outline, scale it so the area matches (see the gross/net note below).
3. Standard elements: interior door 0.80-0.90 m, entry door ~1.00 m, safe room walls 0.25-0.30 m,
   exterior walls 0.25-0.30 m, kitchen counter depth 0.60 m, toilet ~0.38×0.65 m, bathtub 1.70 m.

Cross-check with a second source when you can (for example dimensions against the stated area).
Defaults when the plan is silent, following Israeli new-build conventions: ceiling 2.70 m, window
sill 0.90 m, door height 2.10 m, interior partitions 0.10 m.

Area sanity check: Israeli sales plans usually print the contract ("gross") area, measured to the outer
face of exterior walls including interior walls; the sum of room floors is then typically 85-92% of it.
If the plan states a net area, the sum should be within about 10%. Put the stated figure in
`meta.statedArea` (and `meta.statedAreaType`) and the build script does the check. If it fails, fix the
scale or the polygons before going on; if it still fails, tell the user, since it may mean the plan's
numbers do not add up.

### 3. Build the model data
Write a JSON file in the viewer's schema (see `references/schema.md`), coordinates in meters, origin at
the top-left corner of the outer wall line, `z` growing down the plan:
- `walls`: continuous centerlines with thickness; do not split walls at openings.
- `openings`: each door, window and slider on its wall, by offset from the wall's `a` end, with width,
  sill, head, hinge side and an `into` point for doors.
- `rooms`: polygons on the inner faces of walls, with names in the user's language, floor type, and
  `outdoor: true` for balconies. Add `railings` on balcony edges.
- `fixtures`: only built-in items the plan shows (kitchen counter run, sink, cooktop, fridge niche,
  toilets, basins, showers, bath, washer space).
- `meta`: title (apartment, floor, project if known), source (what the plan was, what set the scale),
  `north` from the north arrow (0 if none, and say so in the assumptions).
- `planImage` (recommended when you have a clear image): position and size of the plan image in model
  coordinates, so the user can toggle the original plan on the floor to check your tracing.

Work methodically: list the key coordinates of the outer outline and major interior walls first, then
derive room polygons from those numbers, rather than estimating each room independently. It keeps
rooms from overlapping or leaving gaps.

### 4. Pick 2-3 views
Choose the views a buyer actually cares about, typically:
- entering the living room from the front door (first impression, how much you see on arrival)
- the living room toward the balcony or main window (light, view, depth of the space)
- the master bedroom, or the kitchen when it is the selling point or the weak point

Each view: `pos` at eye height 1.6 inside the room and at least 0.3 m from walls, a `target`, and a
one-line `note` on why the view matters ("this is what you see when you open the door: the kitchen is
the first thing in sight").

### 5. Propose 5 design alternatives
Make them clearly different directions, not shades of one style. A good default set: warm minimal,
Mediterranean, urban industrial, Scandinavian, modern classic (swap one for Japandi, boho or another
direction when the apartment or the user suggests it). Each alternative gets:
- a full palette (floors per floor type with pattern and size, walls, kitchen fronts, counter, upper
  cabinets, sofa, textile, wood, metal, rug, accent, fixture)
- a furniture layout that fits the real dimensions; alternatives can differ in layout, not only colour
  (for example one keeps a 6-seat dining table, another trades it for a work corner)
- `desc`: one objective sentence listing materials and colours only (floor, walls, kitchen, upholstery,
  wood and metal), in the user's language. No mood words and no line about who the style suits: the
  user judges fit, the card just states what is there.
- `render`: the same direction as English keywords for an image model (materials, finishes,
  colours), used by the viewer's "render prompt" button. Leave lighting out: the prompt states that the
  windows are the only light source, so words like "Edison bulbs" or "warm lamp light" contradict it.

Furniture must fit with realistic clearances: about 0.80 m for walkways, 0.60 m on the access side of a
bed, around 0.90 m behind dining chairs, door swings kept free. If something a buyer would expect does
not fit (a 6-seat dining table, a double bed with two nightstands, a sofa facing the TV wall), do not
squeeze it in: use what does fit and say so in the observations. That is some of the most useful
information the skill gives.

### 6. Build and check
```bash
python <skill-dir>/scripts/build_viewer.py model.json -o <name>.html \
    [--lang en] [--plan-image plan.png]
```
- `--lang en` switches the viewer's fixed interface text to English; the default is Hebrew. Use the
  user's language.
- The script stops on schema errors and prints warnings: area check, items crossing walls or blocking
  door swings, overlaps, gaps under 0.80 m, cameras inside walls. Fix real problems and rerun. A warning
  you decide to keep (for example a narrow gap that is not a passage) is fine; one that reflects a real
  space limit belongs in the observations.
- Use the script's area table for the summary rather than recomputing by hand.

### 7. Deliver
Deliver the HTML file (as a published page if your environment supports that, otherwise as a file).
The viewer loads three.js from a CDN, so it needs internet to open. It has two buttons over the 3D
view: "copy view" (the current view as an image) and "render prompt" (an English prompt built from the
current view, the selected alternative's `render` keywords and palette, and the furniture in view).
The panel also has a render album: the user pastes or drops the realistic render back into the viewer,
it is kept with the view and style it came from, and "save file with album" downloads a copy of the HTML
with the album inside. Mention in one line that pasting the image and prompt into an image model gives a
realistic render, and that the result can be pasted back into the album.

Then reply in the user's language, leading with the result:

```
[One line: what was built, e.g. "Here is apartment 12 in 3D, with 3 views and 3 design directions."]

Rooms (approx.)
[name: area m², one per line, net total, balcony separately]

Worth noticing
[2-4 observations a buyer should notice, concrete and tied to the plan]

Assumptions
[scale source, defaults used, anything unreadable and how it was resolved, north]

[One short sentence: this is an illustration from the plan, not a measurement or professional opinion;
verify dimensions with the developer's technical spec and a professional before deciding.]
```

Put the same observations and assumptions into `summary` in the model so they also show in the viewer,
and set `meta.disclaimer` to the same short sentence. Do not repeat the disclaimer anywhere else.

Good observations are specific and decision-relevant, for example: "the corridor to the bedrooms has no
window and will be dark in daytime"; "the living room is 3.3 m wide, so the sofa and TV wall leave no
room for a dining table for 6 in the same zone"; "the balcony faces west: strong afternoon sun in
summer"; "the safe room is the only room that fits a desk, but its window is small"; "the master
bathroom door opens onto the bed". Avoid generic remarks that apply to every apartment.

## Comparing several apartments
Build one model and one HTML file per apartment, each through the full workflow, using the same design
alternatives (same names and palettes) so the user compares the apartments, not the decoration. Then
add one short comparison table in the reply, for example:

| | Apt A | Apt B |
|---|---|---|
| Net interior (model) | | |
| Balcony | | |
| Living room width | | |
| Dining for 6 fits? | | |
| Orientation of main balcony | | |
| Master bedroom (bed + 2 nightstands + wardrobe fits?) | | |
| Notable issue | | |

Pick rows that actually differ between the apartments. After the table, one or two sentences on the
main trade-off, without telling the user which to buy.

## Low-quality inputs
For phone photos, skewed scans or partial plans: work out the perspective (rooms are almost always
rectangles with walls at right angles, so straighten them), use any readable dimension or the stated
area for scale, and say clearly which parts are uncertain. If key parts are unreadable (for example the
whole bedroom wing), build what you can, mark the guessed rooms as assumptions, and ask for a better
image in one line at the end rather than refusing.

## Output rules
- Answer in the user's language. When writing Hebrew, keep proper names, project names and place names
  in Latin script as printed.
- Be concise. Result first, assumptions after.
- Never present areas or dimensions as accurate measurements, and never phrase observations as a
  professional opinion ("structurally fine", "a good investment"). Describe what the plan shows.
