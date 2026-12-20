# Plan: Finish the Extrusions Workbench (Repair + Generalise)

Status: **Phase 2 — planning complete.** All decisions agreed with the contributor.
Implementation follows in a separate test-driven phase.

## 1. Objective

Repair the currently non-functional Extrusions workbench and generalise it into an
extensible, data-driven, PartDesign-native tool that:

1. Reproduces the contributor's measured V-slot reference geometry **exactly**.
2. Supports multiple slot **families** (V-slot now, T-slot and others later).
3. Supports multiple **sizes** (2020, 2040, 3060) and a per-size **slot series**
   (20 / 30 / 45) with minimal code change to add more.
4. Keeps all geometry parameters in **data files**; only the construction algorithm is code.
5. Generates an **editable PartDesign Body** (Pad / Pocket / PolarPattern), so bores
   are added as PartDesign features in the same Body, matching the contributor's
   hand-built reference.
6. Is testable headlessly against the running FreeCAD 27.1.0 build.

## 2. Agreed decisions

| # | Question | Decision |
|---|----------|----------|
| Q1 | Scope | Repair **and** generalise |
| Q2 | Slot numbers source | Slot geometry is a property of the **slot series**, not body size |
| Q3 | Parameter model | Series-driven with an **override** toggle for non-standard slots |
| Q4 | Storage | **.profile CSV catalogue** (sizes) + **one Python module per family** (construction) |
| Q5 | Solid contents | Envelope + 4 corner fillets + 4 slots; **no bores** |
| Q6 | Version control | **Local git**, branch, plan as local markdown |
| Q7 | UI | **Expanded toolbar**, one button per family, task-panel dialog |
| Q8 | Slot cross-section data | **JSON** (`series.json`), stdlib |
| Q9 | Object model | **PartDesign-native Body** (Pad / Pocket / PolarPattern) |
| Q10 | Construction & tube | prism → cut slot → cut tube → pattern; tube is an **explicit point set** in data (empty = no tube) |

## 3. Reference geometry (ground truth)

Measured from the contributor's live documents via MCP sectioning. All 2020 and 2040
bodies yield a **byte-identical** slot cross-section, confirming the slot is a function
of series only.

### 3.1 Envelope
- 2020: 20 × 20, corner fillet **R 1.25** (all four corners).
- 2040: 20 × 40, same corner fillet and slot.
- 3060: 30 × 60 (envelope confirmed; no reference file — placeholder).

### 3.2 20-series slot (half-profile, `u` = lateral from slot centre, `v` = depth from face)

| `u` | `v` | Feature |
|-----|-----|---------|
| 4.5800 | 0.0000 | opening at face |
| 3.1250 | 1.4550 | 45° entry chamfer end |
| 3.1250 | 1.8000 | lip end |
| 5.5000 | 1.8000 | lip underside → cavity |
| 5.5000 | 3.4393 | cavity wall bottom |
| 6.5607 | 4.5000 | V-flank shoulder |
| 2.8393 | 6.1000 | V-flank → floor |

Full-width summary: opening 9.16 · throat 6.25 · cavity 11.0 · floor 5.679 ·
chamfer depth 1.455 (45°) · lip depth 1.8 · cavity depth 3.4393 · floor depth 6.1 ·
flank 45°.

### 3.3 Central tube (rectangular extrusions only, e.g. 2040)

Measured from `_2040_Profile1` wire 2. The tube is a structural octagonal hollow that
does **not** touch the outside faces. It is stored as an **explicit, customisable
point set** in `series.json` (see §6.2); an empty list means no tube cut.

20-series tube cross-section (X-Z plane, full closed loop, centred at origin):

| x | z |
|---|---|
| 2.8393 | 6.1 |
| 6.2393 | 2.7 |
| 8.2 | 2.7 |
| 8.2 | −2.7 |
| 6.2393 | −2.7 |
| 2.8393 | −6.1 |
| −2.8393 | −6.1 |
| −6.2393 | −2.7 |
| −8.2 | −2.7 |
| −8.2 | 2.7 |
| −6.2393 | 2.7 |
| −2.8393 | 6.1 |

Key relationships (slot wall 1.8, floor depth 6.1): outer width 16.4 (x = ±8.2),
outer height 12.2 (z = ±6.1), flat band 5.679 (x = ±2.8393), 45° chamfers, vertical
walls at x = ±8.2.

Square profiles (2020) have **no tube** — the `tube` entry is empty and the size's
`Tube` column is `No`.

## 4. Current defects (each confirmed by execution)

1. `makeVSlot` has **no `return`** → returns `None`.
2. `makeVSlot` calls `makeCenterCut(obj, baseObj)` with 2 args; `makeCenterCut(obj)`
   takes 1 → `TypeError` every call.
3. `FSUtils.py` uses `csv.reader` but **never imports `csv`** → `NameError`.
4. `profilepath` points at `Extrusions/profiles` (doesn't exist); file is at
   `Commands/profiles/v_slot.profile`.
5. `CreateExtrusion.py:43` logs `item` but loop var is `fileitem` → undefined name.
6. `makeVSlot` cuts only `slot1`; `slot2..4` built but shape applies one slope/side.
7. Missing `__init__.py` in `Functions/` and `Commands/`.
8. `CreateExtrusion.py:81` guards `hasattr(obj, "SlotHeight")` but creates `SlotDepth`.
9. `w2` and `SlotDepth` declared but unused.
10. Hardcoded `V_Slot20x20`; no size/family/series selection.

## 5. Target architecture

Three levels:

| Level | Holds | Extend by |
|-------|-------|-----------|
| **Family** | `V-Slot`, `T-Slot` slot cross-section construction | New builder module |
| **Size** | `2020`, `2040`, `3060` → W×H, corner radius, series, default length, tube? | Catalogue CSV row |
| **Series** | `20` / `30` / `45` → slot half-profile polyline | `series.json` entry |

```mermaid
flowchart TD
    A[Task-panel dialog: family/size/series/length] --> B[Family builder module]
    B --> C[PartDesign Body generator]
    C --> D[sizes.profile CSV]
    C --> E[series.json]
    C --> F[Sketch + Pad envelope]
    C --> G[Sketch + Pocket slot]
    C --> H[Pocket tube if rectangular]
    C --> I[PolarPattern x4]
    F --> J[Editable Body]
    G --> J
    H --> J
    I --> J
```

### Object model (PartDesign-native)

Generated `Body` contains (like the contributor's reference):
- `Sketch` (envelope rectangle with 4 corner fillets) → `Pad` (length).
- `Sketch001` (slot profile) → `Pocket` → `PolarPattern` ×4.
- `Sketch002` (tube, rectangular only) → `Pocket` (single, not patterned).

The parametric driver is a lightweight `App::FeaturePython` controller (or the dialog
writes properties to a controller object) exposing:

- `Family` (`App::PropertyString`)
- `Size` (`App::PropertyEnumeration` from catalogue)
- `Length` (`App::PropertyLength`, default from catalogue)
- `SlotSeries` (`App::PropertyEnumeration` `20`/`30`/`45`)
- `Width`, `Height`, `CornerRadius` (derived, read-only from catalogue)
- `Override` (`App::PropertyBool`): `False` auto-populates slot numerics from series;
  `True` lets them be edited manually.
- Slot numerics (editable when `Override`): `Opening`, `CavityWidth`, `CavityDepth`,
  `FloorWidth`, `FloorDepth`, `FlankAngle`.

Dropped legacy properties: `w1`, `w2`, `d1`, `r1`, `SlotDepth`, `Thickness`,
`BaseObject` (no live document depends on them — zero addon objects across 45 docs).

### PartDesign scripting facts (verified against FreeCAD 27.1.0)

- `Body.newObject("PartDesign::Pad")` / `"PartDesign::Pocket"` /
  `"PartDesign::PolarPattern"` / `"Sketcher::SketchObject"` create features in the Body.
- `Pad.Profile = (sketch, [''])` links the profile sketch.
- `PolarPattern.Originals` (list), `.Axis`, `.Occurrences`, `.Offset`, `.Mode`.
- Sketches are filled via `SketchObject.addGeometry(...)`.

## 6. Data model

### 6.1 `Commands/profiles/sizes.profile` (CSV — add a size = add a row)

```
"Extrusion Sizes"
"Size","Family","Width","Height","CornerRadius","SlotSeries","DefaultLength","Tube"
"2020","V-Slot",20,20,1.25,"20",500,"No"
"2040","V-Slot",20,40,1.25,"20",500,"Yes"
"3060","V-Slot",30,60,1.25,"30",500,"Yes"
```

### 6.2 `Commands/profiles/series.json` (slot cross-section — add a series = add an entry)

```json
{
  "20": {
    "points": [
      [4.5800, 0.0000],
      [3.1250, 1.4550],
      [3.1250, 1.8000],
      [5.5000, 1.8000],
      [5.5000, 3.4393],
      [6.5607, 4.5000],
      [2.8393, 6.1000]
    ],
    "tube": [
      [2.8393, 6.1],
      [6.2393, 2.7],
      [8.2, 2.7],
      [8.2, -2.7],
      [6.2393, -2.7],
      [2.8393, -6.1],
      [-2.8393, -6.1],
      [-6.2393, -2.7],
      [-8.2, -2.7],
      [-8.2, 2.7],
      [-6.2393, 2.7],
      [-2.8393, 6.1]
    ]
  },
  "30": { "points": [], "tube": [] },
  "45": { "points": [], "tube": [] }
}
```

The `tube` key is an **explicit closed point set** (X-Z, centred at origin) that the
builder cuts as-is — no derivation, fully customisable. An **empty list means no tube
cut**. The `Tube` column in `sizes.profile` (§6.1) is the per-size trigger (square sizes
set `No`); the geometry itself always comes from this data.

### 6.3 Family builder modules (construction logic — add a family = add a module)

- `Functions/makeVSlot.py` — V-slot: T-slot upper + 45° V-flank floor.
- `Functions/makeTSlot.py` — T-slot: T-slot upper + flat-bottomed cavity.
- `Functions/_body.py` — shared core: builds the PartDesign Body (envelope Pad, slot
  Pocket + polar pattern, optional tube Pocket) from size + series data; the tube
  geometry is read verbatim from `series.json["<series>"]["tube"]`.

## 7. File inventory

### Modified
- `FSUtils.py` — add `import csv`; fix `profilepath` to `Commands/profiles`.
- `InitGui.py` — dynamic toolbar/menu (one command per family).
- `Commands/CreateExtrusion.py` — rework into family-driven command + task-panel dialog;
  fix `item`/`fileitem` and `SlotHeight` bugs.
- `Functions/makeVSlot.py` — rewrite to consume `series.json` and drive the Body builder.

### Added
- `Commands/profiles/sizes.profile` — size catalogue (replaces `v_slot.profile`).
- `Commands/profiles/series.json` — slot cross-section data.
- `Functions/_body.py` — shared PartDesign Body builder.
- `Functions/makeTSlot.py` — T-slot family builder.
- `Functions/__init__.py`, `Commands/__init__.py`.
- `tests/` — pytest suite.
- `.gitignore` — ignore `__pycache__`, `*.pyc`, `Tests/*.FCStd`.

### Untouched (ground truth)
- `Tests/*.FCStd` and external documents (`.../Extrusions/2020_Profile*.FCStd`,
  `.../2020.FCStd`, `.../Plate_Corner_2020.FCStd`).

## 8. Verification path

Headless runner: `/opt/FreeCAD/build/debug/bin/FreeCADCmd` (FreeCAD 27.1.0 Dev — same
build as the running GUI). Tests import the addon with its root on `sys.path`.

## 9. Test strategy (failing first)

1. `test_csv2dict_works` — `FSUtils.csv2dict` runs (regression for missing `import csv`).
2. `test_sizes_catalogue_loads` — `sizes.profile` parses; contains `2020`, `2040`, `3060`.
3. `test_series_json_loads` — `series.json` loads; `["20"]["points"]` equals measured
   half-profile (assert each tuple).
4. `test_build_2020_matches_reference` — build 2020 (length 100); sectioned slot profile
   equals the measured reference point set.
5. `test_build_2040_envelope_and_tube` — 2040 yields 20 × 40 envelope **and** the
   measured central tube (16.4 × 12.2 octagon).
6. `test_four_slots` — built solid exposes exactly 4 slot cavities.
7. `test_square_has_no_tube` — 2020 has no central tube (only slots).
8. `test_no_bores` — built solid has no Ø4.2 bore.
9. `test_volume` — 2020 length 530 volume ≈ 90079 (matches `Body` in `2020.FCStd`);
   2040 length 530 volume ≈ 158537 (matches `Body001`).
10. `test_tube_empty_no_cut` — a series with an empty `tube` list produces no tube cut.
11. `test_tube_customisable` — changing `series.json` tube points changes the cut
    geometry (customisation, not derivation).

## 10. Implementation steps (ordered)

1. `git init` + branch; add `.gitignore`.
2. Add `__init__.py` to `Functions/` and `Commands/`.
3. Fix `FSUtils.py` (`import csv`, `profilepath`).
4. Add `Commands/profiles/series.json` (20 measured; 30/45 placeholders).
5. Add `Commands/profiles/sizes.profile`; remove/replace `v_slot.profile`.
6. Add `Functions/_body.py` (PartDesign Body generator).
7. Rewrite `Functions/makeVSlot.py`; add `Functions/makeTSlot.py`.
8. Rework `Commands/CreateExtrusion.py` (family-driven command + task-panel dialog).
9. Update `InitGui.py` (dynamic toolbar per family).
10. Write tests (§9) and confirm they fail against current code.
11. Iterate code → test → refine until all tests pass.
12. Clear stale `__pycache__`.

## 11. Example / pseudo-code

```python
# Functions/_body.py
import json, os, Part, FreeCAD

def load_series():
    p = os.path.join(os.path.dirname(__file__), '..', 'Commands', 'profiles', 'series.json')
    with open(p) as fp:
        return json.load(fp)

def build_body(doc, size_row, length):
    W, H = size_row["Width"], size_row["Height"]
    R   = size_row["CornerRadius"]
    pts = load_series()[size_row["SlotSeries"]]["points"]

    body = doc.addObject("PartDesign::Body", "ExtrusionBody")
    body.Label = size_row["Size"]

    # 1) envelope
    sk = body.newObject("Sketcher::SketchObject", "Envelope")
    add_rounded_rectangle(sk, W, H, R)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = (sk, [""])
    pad.Length = length

    # 2) slot pocket + polar pattern x4
    sk2 = body.newObject("Sketcher::SketchObject", "Slot")
    add_slot_profile(sk2, pts)
    pocket = body.newObject("PartDesign::Pocket", "SlotPocket")
    pocket.Profile = (sk2, [""])
    pocket.Type = "ThroughAll"
    pat = body.newObject("PartDesign::PolarPattern", "SlotPattern")
    pat.Originals = [pocket]
    pat.Occurrences = 4

    # 3) tube (explicit point set from series; empty = no cut)
    tube_pts = load_series()[size_row["SlotSeries"]].get("tube", [])
    if size_row.get("Tube", "No") == "Yes" and tube_pts:
        sk3 = body.newObject("Sketcher::SketchObject", "Tube")
        add_tube_profile(sk3, tube_pts)
        tp = body.newObject("PartDesign::Pocket", "TubePocket")
        tp.Profile = (sk3, [""])
        tp.Type = "ThroughAll"

    doc.recompute()
    return body
```

## 12. Out of scope (this phase)

- Fastener-stack automation (follow-on) — `SlotSeries` + `series.json` are the datum it
  will read to pick a `GN507` T-nut.
- Bore/tap generation (Q5: manual in PartDesign).
- 3060 and 30/45 series geometry — placeholders until supplied.
- T-slot reference geometry — none exists in the contributor's files; the T-slot builder
  is scaffolding that reuses the V-slot core until a datasheet is provided.
