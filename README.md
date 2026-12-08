# Apartment Plan Visualizer

An [Agent Skill](https://agentskills.io) that turns an apartment floor plan (image, PDF, phone photo or a
developer's sales brochure page) into an interactive 3D model, so a buyer or investor choosing between
new-build apartments can get a feel for how the apartment will look and live.

![Overview](examples/overview.png)

## What it produces

- One self-contained HTML viewer per apartment (three.js, opens in any browser)
- 2-3 eye-level views a buyer cares about (entering, living room toward the balcony, master bedroom or kitchen)
- 5 design alternatives, each with a palette, a furniture layout that fits the real dimensions, and an
  objective materials-and-colours description
- A short summary: room areas, assumptions (scale source, defaults), and 2-4 observations worth noticing
- For several apartments: one viewer each plus a comparison table
- Two buttons in the viewer: copy the current view as an image, and copy a render prompt
  (paste both into an image model for a realistic render of that view)
- A render album: paste or drop the realistic renders back into the viewer; each one remembers its view and
  style and can be named, and "save file with album" downloads a copy of the HTML with the album inside

It is an illustration from the plan, not a measurement and not a professional opinion.

![Eye-level view](examples/eye-level-view.png)

## Layout

```
SKILL.md                 workflow and output rules (what the agent reads)
assets/viewer.html       3D viewer template; the agent only injects model data into a copy
references/schema.md     the viewer's data schema, item types, rotation rules, typical sizes
scripts/build_viewer.py  validates the model, closes wall corners, embeds the plan image,
                         injects the JSON, prints an area and clearance report
evals/                   4 test cases (clean plan, brochure with area only, two-apartment
                         comparison, low-quality phone photo) with synthetic plans
examples/                a sample viewer and its model JSON
```

## Install

**Download:** [`dist/apartment-plan-visualizer.zip`](dist/apartment-plan-visualizer.zip) (the skill plus this README and
the examples, one folder). Upload it where your tool manages skills, or unzip it into your skills directory.

Copy the folder (or the parts listed under Layout, without `evals/` and `examples/`) into your agent's
skills directory, or zip it and upload it where your tool manages skills. Claude uses it as is; other
tools that support the Agent Skills standard should load it too, but it has only been tested with Claude.

The build step needs Python 3 (standard library; Pillow is used for the plan overlay if installed):

```bash
python scripts/build_viewer.py model.json -o apartment.html [--lang en] [--plan-image plan.png]
```

The default viewer interface is Hebrew (right-to-left); `--lang en` switches the fixed interface text to
English. The viewer loads three.js from a CDN, so it needs internet to open.

## Tests

The cases in `evals/` follow the layout `claude plugin eval` reads:

```bash
claude plugin eval . --allow-tools Write,Edit,Bash --scaffold
```

## License

MIT, see [LICENSE](LICENSE).
