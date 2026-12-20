"""Tests for the Extrusions workbench.

Run headless against the FreeCAD build that ships this addon:

    FreeCADCmd -c "import pytest,sys; sys.exit(pytest.main(['-q','tests']))"

The suite is plain ``unittest`` so it runs under the FreeCAD interpreter
without any extra package being installed.
"""

import math
import os
import sys
import unittest

ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ADDON_ROOT not in sys.path:
    sys.path.insert(0, ADDON_ROOT)
for sub in ("Functions", "Commands"):
    path = os.path.join(ADDON_ROOT, sub)
    if path not in sys.path:
        sys.path.insert(0, path)

import FreeCAD  # noqa: E402  (FreeCAD supplies this at runtime)
import Part  # noqa: E402  (the Part module, not an attribute of FreeCAD)

from Functions import _body  # noqa: E402
from FSUtils import csv2dict, profilepath  # noqa: E402

# Reference values measured from the contributor's documents.
REFERENCE_2020_MATERIAL = 170.4527      # mm^2/mm, excluding the centre bore
REFERENCE_2020_VOLUME_100 = 18430.71    # mm^3 at length 100 (no bore)
REFERENCE_2020_VOLUME_BORED = 17045.27  # mm^3 at length 100, with the M5 drill
REFERENCE_TUBE_AREA = 150.2945          # mm^2, 20-series tube loop
M5_TAP_DRILL = 4.2                      # 5.0 nominal - 0.8 pitch

EXPECTED_20_POINTS = [
    (4.5800, 0.0000),
    (3.1250, 1.4550),
    (3.1250, 1.8000),
    (5.5000, 1.8000),
    (5.5000, 3.4393),
    (2.8393, 6.1000),
]


class CatalogueTests(unittest.TestCase):
    """The data files that drive everything else."""

    def test_profile_directory_resolves(self):
        self.assertTrue(
            os.path.isdir(profilepath),
            "profilepath must point at the real directory: %s" % profilepath,
        )

    def test_sizes_catalogue_loads(self):
        sizes = _body.load_sizes()
        for name in ("2020", "2040", "3060"):
            self.assertIn(name, sizes, "size %s missing from catalogue" % name)
        row = sizes["2020"]
        self.assertEqual(row["Family"], "V-Slot")
        self.assertAlmostEqual(row["Width"], 20.0)
        self.assertAlmostEqual(row["Height"], 20.0)
        self.assertAlmostEqual(row["CornerRadius"], 1.25)
        self.assertEqual(str(row["SlotSeries"]).strip(), "20")

    def test_csv2dict_regression(self):
        """``csv2dict`` used to raise NameError for want of ``import csv``."""
        tables = csv2dict(
            os.path.join(profilepath, "sizes.profile"), "Extrusion Sizes",
            fieldsnamed=True,
        )
        self.assertIn("Extrusion Sizes", tables)
        self.assertIn("2020", tables["Extrusion Sizes"])

    def test_series_json_loads(self):
        series = _body.load_series()
        self.assertIn("20", series)
        self.assertNotIn("_comment", series, "documentation keys must be stripped")

    def test_series_20_points_match_reference(self):
        points = _body.series_points("20")
        self.assertEqual(len(points), len(EXPECTED_20_POINTS))
        for got, want in zip(points, EXPECTED_20_POINTS):
            self.assertAlmostEqual(got[0], want[0], places=4)
            self.assertAlmostEqual(got[1], want[1], places=4)

    def test_series_30_and_45_are_empty_placeholders(self):
        series = _body.load_series()
        for name in ("30", "45"):
            self.assertEqual(series[name]["points"], [])

    def test_missing_points_raise(self):
        with self.assertRaises(ValueError):
            _body.series_points("30")


class GeometryTests(unittest.TestCase):
    """The pure-geometry helpers, no document required."""

    def test_rounded_rect_area(self):
        # A rounded rectangle loses r^2 - pi r^2/4 per corner.
        geometry = _body.rounded_rect_geometry(20, 40, 1.25)
        self.assertEqual(len(geometry), 8)
        expected = 20 * 40 - 4 * (1.25 ** 2 - math.pi * 1.25 ** 2 / 4.0)
        wire = Part.Wire([Part.Edge(g) for g in geometry])
        self.assertAlmostEqual(Part.Face(wire).Area, expected, places=4)

    def test_zero_radius_gives_plain_rectangle(self):
        self.assertEqual(len(_body.rounded_rect_geometry(20, 20, 0.0)), 4)

    def test_slot_void_area_matches_reference(self):
        """One slot removes 53.5877 mm^2/mm; the reference confirms this."""
        half = _body.series_points("20")
        boundary = _body.slot_boundary(half, 10.0)
        # The polygon includes the margin outside the face; subtract it.
        enclosed = _body.polygon_area(boundary)
        margin_area = (2 * 4.58) * _body.OUTWARD_MARGIN
        # Rebuild without margin for an exact comparison.
        tight = _body.slot_boundary(half, 10.0, margin=1e-9)
        self.assertAlmostEqual(_body.polygon_area(tight), 53.5877, places=3)
        self.assertGreater(enclosed, 53.0)

    def test_slot_boundary_rotates(self):
        """Rotation is counter-clockwise: +Y -> -X -> -Y -> +X."""
        half = _body.series_points("20")

        def facing(angle):
            points = _body.slot_boundary(half, 10.0, angle=angle)
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            if max(ys) > 9.0:
                return "+Y"
            if min(ys) < -9.0:
                return "-Y"
            if max(xs) > 9.0:
                return "+X"
            if min(xs) < -9.0:
                return "-X"
            return "?"

        self.assertEqual(facing(0), "+Y")
        self.assertEqual(facing(90), "-X")
        self.assertEqual(facing(180), "-Y")
        self.assertEqual(facing(270), "+X")

        # Rotation must not change the area of the cutter.
        areas = [_body.polygon_area(_body.slot_boundary(half, 10.0, angle=a))
                 for a in (0, 90, 180, 270)]
        for area in areas[1:]:
            self.assertAlmostEqual(area, areas[0], places=6)

    def test_tube_loop_area_matches_reference(self):
        tube = _body.series_tube("20")
        self.assertEqual(len(tube), 12)
        self.assertAlmostEqual(_body.polygon_area(tube), REFERENCE_TUBE_AREA, places=3)


class BuildTests(unittest.TestCase):
    """End-to-end body construction through PartDesign."""

    def setUp(self):
        self.doc = FreeCAD.newDocument("ExtrusionTest")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def test_square_2020_matches_reference_volume(self):
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        self.assertEqual(len(body.Shape.Solids), 1)
        self.assertTrue(body.Shape.isValid())
        # The centre hole is part of the profile, so the finished volume is
        # the reference minus the M5 tap drill.
        self.assertAlmostEqual(
            body.Shape.Volume, REFERENCE_2020_VOLUME_BORED, delta=1.0
        )

    def test_centre_hole_is_m5_tap_drill(self):
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        bores = [
            f for f in body.Shape.Faces
            if f.Surface.__class__.__name__ == "Cylinder"
            and abs(f.Surface.Radius - M5_TAP_DRILL / 2.0) < 1e-6
        ]
        self.assertEqual(len(bores), 1, "expected one M5 tap-drill bore")

    def test_sketches_are_constrained(self):
        """Every sketch must solve to zero degrees of freedom."""
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        for feature in body.Group:
            if feature.TypeId == "Sketcher::SketchObject":
                self.assertGreater(
                    feature.ConstraintCount, 0,
                    "%s has no constraints" % feature.Name,
                )
                self.assertEqual(
                    feature.solve(), 0,
                    "%s is not fully constrained" % feature.Name,
                )

    def test_sketches_are_hidden(self):
        """A consumed sketch must not stay drawn over the finished solid.

        Only meaningful with a GUI; skipped headlessly where ViewObject is
        absent.
        """
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        sketches = [f for f in body.Group
                    if f.TypeId == "Sketcher::SketchObject"]
        self.assertTrue(sketches)
        checked = 0
        for feature in sketches:
            view = getattr(feature, "ViewObject", None)
            if view is None:
                continue
            checked += 1
            self.assertFalse(view.Visibility,
                             "%s is still visible" % feature.Name)
        if checked == 0:
            self.skipTest("no GUI view providers available")

    def test_square_2020_envelope(self):
        # Cross-section lies in XY; the extrusion runs along Z.
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        bb = body.Shape.BoundBox
        self.assertAlmostEqual(bb.XLength, 20.0, places=3)
        self.assertAlmostEqual(bb.YLength, 20.0, places=3)
        self.assertAlmostEqual(bb.ZLength, 100.0, places=3)

    def test_square_2020_has_four_slots(self):
        """Four openings at the mid-section, one per face."""
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        # Section across the extrusion axis (Z) at mid-length.
        plane = Part.makePlane(200, 200, FreeCAD.Vector(-100, -100, 50),
                               FreeCAD.Vector(0, 0, 1))
        section = body.Shape.common(plane)
        self.assertEqual(len(section.Faces), 1)
        # One opening per face means four distinct arcs reaching the boundary.
        openings = set()
        for edge in section.Faces[0].OuterWire.Edges:
            a = edge.Vertexes[0].Point
            openings.add((round(abs(a.x), 2), round(abs(a.y), 2)))
        self.assertGreaterEqual(len(openings), 8)

    def test_square_2020_has_no_tube(self):
        """2020 declares Tube=No; only the slots are cut."""
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        names = [o.Name for o in body.Group]
        self.assertNotIn("Tube", names)
        self.assertNotIn("TubePocket", names)

    def test_centre_hole_can_be_suppressed(self):
        """The catalogue can turn the centre hole off per size."""
        series = _body.load_series()
        sizes = _body.load_sizes()
        sizes["2020"] = dict(sizes["2020"])
        sizes["2020"]["CentreHole"] = "No"
        body = _body.build_extrusion(
            self.doc, "2020", length=100.0, sizes=sizes, series=series
        )
        bores = [
            f for f in body.Shape.Faces
            if f.Surface.__class__.__name__ == "Cylinder"
            and abs(f.Surface.Radius - M5_TAP_DRILL / 2.0) < 1e-6
        ]
        self.assertEqual(bores, [], "hole produced despite CentreHole=No")
        names = [o.Name for o in body.Group]
        self.assertNotIn("CentreHole", names)

    def test_rectangular_2040_is_one_solid(self):
        """The tube must not sever the section."""
        body = _body.build_extrusion(self.doc, "2040", length=100.0)
        self.assertEqual(
            len(body.Shape.Solids), 1,
            "the tube cut disconnected the profile",
        )
        self.assertTrue(body.Shape.isValid())

    def test_rectangular_2040_envelope(self):
        body = _body.build_extrusion(self.doc, "2040", length=100.0)
        bb = body.Shape.BoundBox
        self.assertAlmostEqual(bb.XLength, 20.0, places=3)
        self.assertAlmostEqual(bb.YLength, 40.0, places=3)
        self.assertAlmostEqual(bb.ZLength, 100.0, places=3)

    def test_rectangular_2040_has_tube(self):
        body = _body.build_extrusion(self.doc, "2040", length=100.0)
        names = [o.Name for o in body.Group]
        self.assertIn("Tube", names)
        self.assertIn("TubePocket", names)

    def test_tube_empty_means_no_cut(self):
        """A size whose series has an empty tube list gets no tube cut."""
        series = _body.load_series()
        series["20"] = dict(series["20"])
        series["20"]["tube"] = []
        body = _body.build_extrusion(
            self.doc, "2040", length=100.0, series=series
        )
        names = [o.Name for o in body.Group]
        self.assertNotIn("Tube", names)
        self.assertEqual(len(body.Shape.Solids), 1)

    def test_tube_geometry_is_taken_verbatim(self):
        """Changing the tube points changes the cut: no derivation."""
        base = _body.build_extrusion(self.doc, "2040", length=100.0)
        base_volume = base.Shape.Volume

        doc2 = FreeCAD.newDocument("ExtrusionTest2")
        try:
            series = _body.load_series()
            series["20"] = dict(series["20"])
            series["20"]["tube"] = [
                [2.0, 4.0], [6.0, 4.0], [6.0, -4.0], [-6.0, -4.0],
                [-6.0, 4.0], [-2.0, 4.0],
            ]
            altered = _body.build_extrusion(
                doc2, "2040", length=100.0, series=series
            )
            self.assertNotAlmostEqual(
                altered.Shape.Volume, base_volume, places=1,
                msg="tube points were ignored; geometry is being derived",
            )
        finally:
            FreeCAD.closeDocument(doc2.Name)

    def test_unknown_size_raises(self):
        with self.assertRaises(KeyError):
            _body.build_extrusion(self.doc, "9999", length=100.0)

    def test_default_length_comes_from_catalogue(self):
        body = _body.build_extrusion(self.doc, "2020")
        self.assertAlmostEqual(
            body.Shape.BoundBox.ZLength, 500.0, places=3
        )

    def test_body_is_partdesign_native(self):
        """The result must be an editable PartDesign body, not a plain shape."""
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        self.assertEqual(body.TypeId, "PartDesign::Body")
        types = sorted(o.TypeId for o in body.Group)
        self.assertIn("PartDesign::Pad", types)
        self.assertIn("PartDesign::Pocket", types)
        self.assertIn("Sketcher::SketchObject", types)

    def test_square_uses_polar_pattern(self):
        body = _body.build_extrusion(self.doc, "2020", length=100.0)
        types = [o.TypeId for o in body.Group]
        self.assertIn("PartDesign::PolarPattern", types)


class FamilyTests(unittest.TestCase):
    """The family modules that the commands dispatch to."""

    def test_vslot_family_lists_sizes(self):
        from Functions import makeVSlot
        self.assertEqual(makeVSlot.FAMILY, "V-Slot")
        self.assertEqual(
            sorted(makeVSlot.sizes()), ["2020", "2040", "3060"]
        )

    def test_tslot_family_is_scaffolded_but_empty(self):
        from Functions import makeTSlot
        self.assertEqual(makeTSlot.FAMILY, "T-Slot")
        self.assertEqual(makeTSlot.sizes(), {})

    def test_vslot_create(self):
        from Functions import makeVSlot
        doc = FreeCAD.newDocument("FamilyTest")
        try:
            body = makeVSlot.create(doc, "2020", length=50.0)
            self.assertAlmostEqual(body.Shape.BoundBox.ZLength, 50.0, places=3)
        finally:
            FreeCAD.closeDocument(doc.Name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
