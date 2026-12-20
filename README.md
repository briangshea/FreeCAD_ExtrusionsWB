# FreeCAD Extrusions Workbench

Parametric V-slot and T-slot aluminium extrusions for FreeCAD.

This workbench generates editable **PartDesign bodies** for aluminium extrusion
profiles. Each profile is built as a solid prism, with the slot cross-section
cut around it and the cuts patterned to every face.

## Status

Working for 20-series V-slot profiles. The builder reproduces the measured
20-series reference to 0.08 mm³ in 18431 (see the verification table in
[`Docs/plans/plan.md`](Docs/plans/plan.md)).

- 2020 — verified against a hand-modelled reference.
- 2040 — builds a valid single solid, but intentionally does not match its
  reference volume: through-all slot cuts are used instead of the reference's
  depth-limited pockets (recorded as a deliberate difference in the plan).
- 3060 — catalogue row exists, but the 30-series slot profile is unmeasured, so
  the builder raises a clear error rather than inventing geometry.
- T-Slot — family scaffolding only; no reference geometry available to measure.

Run the tests with:

```
FreeCADCmd tests/run_tests.py
```

## Features

- **Profile families** — V-slot now; T-slot scaffolded. One toolbar button per
  family.
- **Sizes** — 2020, 2040, 3060 (each a row in `Commands/profiles/sizes.profile`).
- **Slot series** — 20 / 30 / 45, keyed to the slot cross-section in
  `Commands/profiles/series.json`.
- **Central tube** — rectangular extrusions carry an explicit, customisable
  central hollow; empty points mean no tube cut. It is cut as a blind pocket so
  the section stays in one piece.
- **PartDesign-native** — output is an editable `Body` containing Sketch / Pad /
  Pocket / PolarPattern features, so you can add bores and machining as further
  PartDesign features in the same body.
- **Task panel** — pick a size and length; everything else comes from the
  catalogue.

## Installation

FreeCAD discovers this directory as a workbench when it sits in a `Mod` folder.
Which `Mod` folder depends on the build: versioned builds (1.x, 27.x and later)
use a per-version data directory, so the plain user directory is *not* the one
being scanned.

Ask FreeCAD where its user data actually lives, rather than assuming:

```
FreeCAD.getUserAppDataDir()
# e.g. /home/<user>/.local/share/FreeCAD/v27-1/
```

The addon goes in `<that path>/Mod/Extrusions`.

- **Standard** (a copy, independent of the repository):

  ```
  cp -r /path/to/FreeCAD_ExtrusionsWB "$(…)/Mod/Extrusions"
  ```

- **Development** (edits take effect on restart, nothing to copy):

  ```
  ln -s /path/to/FreeCAD_ExtrusionsWB "<userAppDataDir>/Mod/Extrusions"
  ```

To cover every profile at once, repeat the link for each version directory, for
example `v1-1`, `v1-2` and `v27-1` alongside the unversioned `Mod`.

Verify a link resolves before restarting — a dangling link is silently ignored
and the workbench simply never appears:

```
test -e "<userAppDataDir>/Mod/Extrusions/InitGui.py" && echo OK || echo DANGLING
```

Restart FreeCAD, then select **Extrusions** from the workbench selector. Editing
`InitGui.py` is not enough on its own: workbenches register only at startup.

## Adding a size

Add one row to `Commands/profiles/sizes.profile`:

```
"Size","Family","Width","Height","CornerRadius","SlotSeries","DefaultLength","Tube"
"4040","V-Slot",40,40,1.25,"20",500,"No"
```

No code change is required.

## Adding a slot series

Add an entry to `Commands/profiles/series.json` with the half-profile points:

```json
"20": {
  "points": [[4.58, 0.0], [3.125, 1.455], [3.125, 1.8],
             [5.5, 1.8], [5.5, 3.4393], [6.5607, 4.5], [2.8393, 6.1]],
  "tube": []
}
```

## Adding a profile family

Create a new module in `Functions/` implementing that family's cross-section,
then register a command button for it. See `Docs/plans/plan.md` for the
family/size/series architecture.

## Layout

```
Init.py, InitGui.py       Workbench entry points
FSUtils.py                Paths and CSV helpers
exProfile.py              Wire/face helper used by the builders
Functions/                One module per profile family
Commands/                 Toolbar commands and dialogs
Commands/profiles/        Data: sizes.profile, series.json
Icons/                    Workbench icon
Resources/translations/   Translation catalogues
Docs/plans/               Design plans
Tests/                    Local test documents (not tracked)
```

## Licence

LGPL-2.1-or-later. See [LICENSE](LICENSE).
