# ***************************************************************************
# *   Copyright (c) 2025 Brian G. Shea bgshea@gmail.com                     *
# *                                                                         *
# *   This file is part of the FreeCAD CAx development system.              *
# *                                                                         *
# *   This program is free software; you can redistribute it and/or modify  *
# *   it under the terms of the GNU Lesser General Public License (LGPL)    *
# *   as published by the Free Software Foundation; either version 2 of     *
# *   the License, or (at your option) any later version.                   *
# *   for detail see the LICENSE text file.                                 *
# *                                                                         *
# *   FreeCAD is distributed in the hope that it will be useful,            *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU Lesser General Public License for more details.                   *
# *                                                                         *
# *   You should have received a copy of the GNU Library General Public     *
# *   License along with FreeCAD; if not, write to the Free Software        *
# *   Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  *
# *   USA                                                                   *
# *                                                                         *
# ***************************************************************************

"""Shared builder for extrusion profiles.

Everything geometric is read from the data files in ``Commands/profiles``:

* ``sizes.profile``  -- one row per size (envelope, corner radius, series, tube)
* ``series.json``    -- per-series slot half-profile and optional tube loop

This module contains only the construction algorithm: a rounded-rectangle
envelope is padded, the slot cross-section is pocketed through and patterned to
every face, and an optional central tube is pocketed through.  The result is a
PartDesign ``Body`` with editable features, so further machining (bores, taps)
can be added in the same body.
"""

import json
import math
import os

import FreeCAD
import Part
import Sketcher

from FSUtils import csv2dict, profilepath

Constraint = Sketcher.Constraint

# M5 x 0.8 coarse thread.
#
# The centre hole is a *tap drill*, not a clearance hole: 5.0 - 0.8 = 4.2 mm,
# which is the standard drill for cutting an M5 thread.  Nominal 5.0 mm would
# leave no material for the thread, and 5.4 mm would be a clearance fit.
M5_TAP_DRILL = 4.2

SERIES_FILE = os.path.join(profilepath, "series.json")
SIZES_FILE = os.path.join(profilepath, "sizes.profile")

SIZES_TABLE = "Extrusion Sizes"

# How far the slot cutter is extended outside the outer face so the pocket
# opens cleanly.  Any value larger than the geometry tolerance works.
OUTWARD_MARGIN = 3.0


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------

def load_series(path=None):
    """Return the slot-series table from ``series.json``.

    Keys beginning with ``_`` are documentation and are stripped.
    """
    with open(path or SERIES_FILE) as handle:
        raw = json.load(handle)
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def load_sizes(path=None):
    """Return the size catalogue as ``{size: {column: value}}``.

    Values keep their CSV order and are typed by ``csv2dict`` (numbers become
    floats, quoted text stays text).
    """
    tables = csv2dict(path or SIZES_FILE, SIZES_TABLE, fieldsnamed=True)
    titles = tables["titles"][SIZES_TABLE]
    rows = tables[SIZES_TABLE]
    sizes = {}
    for name, values in rows.items():
        sizes[name] = dict(zip([t.strip() for t in titles], values))
    return sizes


def series_points(series_name, series=None):
    """Return the slot half-profile as a list of ``(u, v)`` tuples."""
    table = series if series is not None else load_series()
    points = table[series_name]["points"]
    if not points:
        raise ValueError(
            "slot series %r has no measured profile points" % series_name
        )
    return [(float(p[0]), float(p[1])) for p in points]


def series_tube(series_name, series=None):
    """Return the tube loop as a list of ``(x, z)`` tuples, or ``[]``."""
    table = series if series is not None else load_series()
    tube = table[series_name].get("tube") or []
    return [(float(p[0]), float(p[1])) for p in tube]


# ---------------------------------------------------------------------------
# profile geometry (pure Part, no document needed)
# ---------------------------------------------------------------------------

def rounded_rect_geometry(width, height, radius):
    """Return the sketch geometry for a rounded rectangle.

    Eight items in anticlockwise order, starting at the bottom edge: four
    straight edges each followed by the corner arc that turns into the next
    edge.  A radius of zero yields a plain four-line rectangle.
    """
    w = width / 2.0
    h = height / 2.0
    r = min(radius, w, h)

    if r <= 0.0:
        corners = [(-w, -h), (w, -h), (w, h), (-w, h)]
        return [
            Part.LineSegment(
                FreeCAD.Vector(*corners[i], 0),
                FreeCAD.Vector(*corners[(i + 1) % 4], 0),
            )
            for i in range(4)
        ]

    def arc(centre, start_deg, end_deg):
        """Build an anticlockwise arc about ``centre`` from start to end."""
        cx, cy = centre
        mid_deg = (start_deg + end_deg) / 2.0
        points = []
        for angle in (start_deg, mid_deg, end_deg):
            radians = math.radians(angle)
            points.append(
                FreeCAD.Vector(
                    cx + r * math.cos(radians),
                    cy + r * math.sin(radians),
                    0,
                )
            )
        return Part.Arc(points[0], points[1], points[2])

    # Corner centres, anticlockwise from bottom-right.
    br = (w - r, -h + r)
    tr = (w - r, h - r)
    tl = (-w + r, h - r)
    bl = (-w + r, -h + r)

    return [
        Part.LineSegment(FreeCAD.Vector(-w + r, -h, 0),
                         FreeCAD.Vector(w - r, -h, 0)),
        arc(br, -90.0, 0.0),
        Part.LineSegment(FreeCAD.Vector(w, -h + r, 0),
                         FreeCAD.Vector(w, h - r, 0)),
        arc(tr, 0.0, 90.0),
        Part.LineSegment(FreeCAD.Vector(w - r, h, 0),
                         FreeCAD.Vector(-w + r, h, 0)),
        arc(tl, 90.0, 180.0),
        Part.LineSegment(FreeCAD.Vector(-w, h - r, 0),
                         FreeCAD.Vector(-w, -h + r, 0)),
        arc(bl, 180.0, 270.0),
    ]


def constrain_rounded_rect(sketch, width, height, radius):
    """Fully constrain the eight-edge rounded rectangle on ``sketch``.

    Solves to zero degrees of freedom while keeping the wire closed.  Note
    that the corner arcs must NOT be centred with a point-on-object
    constraint applied to the arc's centre point: doing so lets the solver
    slide the arc along the lines and opens the wire (observed as a 7-8 mm
    gap).  Symmetric midpoints of the opposing straight edges are stable.
    """
    straight = width - 2.0 * radius      # horizontal edges
    tall = height - 2.0 * radius         # vertical edges

    # Straight edges keep their direction.
    for line in (0, 4):
        sketch.addConstraint(Constraint("Horizontal", line))
    for line in (2, 6):
        sketch.addConstraint(Constraint("Vertical", line))

    # Each arc is tangent to both neighbouring straight edges.
    for arc in (1, 3, 5, 7):
        sketch.addConstraint(Constraint("Tangent", (arc - 1) % 8, arc))
        sketch.addConstraint(Constraint("Tangent", arc, (arc + 1) % 8))

    # Equal corner radii, then one driving radius dimension.
    for arc in (3, 5, 7):
        sketch.addConstraint(Constraint("Equal", 1, arc))
    sketch.addConstraint(Constraint("Radius", 1, radius))

    # Straight-edge lengths: the envelope minus the two corner radii.
    sketch.addConstraint(Constraint("Distance", 2, 1, 2, 2, tall))
    sketch.addConstraint(Constraint("Distance", 4, 1, 4, 2, straight))

    # Centre on the origin via opposing edge midpoints.
    sketch.addConstraint(Constraint("Symmetric", 2, 1, 6, 1, -2, 1))
    sketch.addConstraint(Constraint("Symmetric", 0, 1, 4, 1, -1, 1))


def constrain_slot(sketch, half_points, face_distance, margin=OUTWARD_MARGIN,
                   angle=0, offset=0):
    """Fully constrain one slot cutter produced by :func:`slot_boundary`.

    ``offset`` is the index of this cutter's first edge within the sketch, so
    several cutters can share one sketch (rectangular profiles need four) and
    still be constrained independently.
    """
    points = slot_boundary(half_points, face_distance, margin=margin,
                           angle=angle)
    count = len(points)

    # Join consecutive edges end-to-start, including the closing edge.  Without
    # these the edges are independent and the solver is free to move their
    # endpoints apart, which opens the wire once any dimension is applied.
    for index in range(count):
        sketch.addConstraint(
            Constraint("Coincident", offset + index, 2,
                       offset + (index + 1) % count, 1)
        )

    # Position every vertex absolutely against the sketch axes.  Dimensioning
    # vertices relative to each other instead lets the solver settle on a rigid
    # translation of the whole cutter: it stays exactly as closed and correctly
    # shaped, but lands offset from the intended place, so the slot cuts the
    # wrong region (measured: the whole cutter shifted by -9.16, -20.0 and the
    # removed volume fell from 5358 to 1592).
    for index in range(1, count):
        x, y = points[index]
        sketch.addConstraint(
            Constraint("DistanceX", -1, 1, offset + index, 1, x)
        )
        sketch.addConstraint(
            Constraint("DistanceY", -2, 1, offset + index, 1, y)
        )


def add_centre_hole(body, doc, diameter=M5_TAP_DRILL, name="CentreHole"):
    """Cut an axial hole through the body at the profile centre.

    ``diameter`` defaults to the M5 tap drill: a 5.0 mm nominal thread minus
    its 0.8 mm pitch leaves 4.2 mm of material to be cut by the tap.
    """
    radius = diameter / 2.0

    sketch = body.newObject("Sketcher::SketchObject", name)
    sketch.addGeometry(
        Part.Circle(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), radius),
        False,
    )
    sketch.addConstraint(Constraint("Coincident", 0, 3, -1, 1))
    sketch.addConstraint(Constraint("Diameter", 0, diameter))
    doc.recompute()

    pocket = body.newObject("PartDesign::Pocket", name + "Pocket")
    pocket.Profile = (sketch, [""])
    pocket.Type = "ThroughAll"
    pocket.Reversed = True
    doc.recompute()
    return pocket


def hide_sketches(body):
    """Hide every sketch in ``body`` once it has been consumed.

    A consumed sketch stays visible by default on some builds, which leaves
    construction geometry drawn over the finished solid.
    """
    for feature in body.Group:
        if feature.TypeId == "Sketcher::SketchObject":
            view = getattr(feature, "ViewObject", None)
            if view is not None:
                try:
                    view.Visibility = False
                except Exception:
                    pass


def slot_boundary(half_points, face_distance, margin=OUTWARD_MARGIN,
                  angle=0):
    """Return the closed cutter polygon for one slot, as ``(x, y)`` pairs.

    ``half_points`` is the series half-profile as ``(u, v)`` where ``v`` is
    depth inward from the face.  The polygon is built for a face on the +Y side
    at ``face_distance`` from the centre, then rotated anticlockwise by
    ``angle`` degrees about the origin so it can serve any of the four faces.

    A rectangular profile has its face pairs at different distances, so the
    caller builds one cutter per pair rather than relying on a single 90 degree
    pattern.
    """
    if not half_points:
        raise ValueError("slot profile has no points")

    start_u, start_v = half_points[0]
    points = [(start_u, face_distance - start_v)]
    points += [(u, face_distance - v) for (u, v) in half_points[1:]]
    points += [(-u, face_distance - v) for (u, v) in reversed(half_points)]
    # Close through the outside of the face.
    points.append((points[-1][0], face_distance + margin))
    points.append((points[0][0], face_distance + margin))

    if angle:
        radians = math.radians(angle)
        cos_a = math.cos(radians)
        sin_a = math.sin(radians)
        points = [
            (x * cos_a - y * sin_a, x * sin_a + y * cos_a)
            for (x, y) in points
        ]
    return points


def tube_boundary(tube_points):
    """Return a closed polygon for the tube directly from data.

    The points are used verbatim; nothing is derived.  An empty list raises,
    so callers must check first.
    """
    if len(tube_points) < 3:
        raise ValueError("tube needs at least three points")
    return list(tube_points)


def polygon_area(points):
    """Absolute area of a closed polygon (shoelace)."""
    total = 0.0
    count = len(points)
    for i in range(count):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % count]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def add_polygon_to_sketch(sketch, points):
    """Add a closed polygon to a sketch as line segments."""
    count = len(points)
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        sketch.addGeometry(
            Part.LineSegment(
                FreeCAD.Vector(ax, ay, 0), FreeCAD.Vector(bx, by, 0)
            ),
            False,
        )


# ---------------------------------------------------------------------------
# PartDesign body construction
# ---------------------------------------------------------------------------

def origin_plane(body, role):
    """Return the body's Origin datum plane for ``role``.

    The Origin exposes its features in a fixed order, but looking them up by
    ``Role`` avoids depending on those indices.
    """
    for feature in body.Origin.OriginFeatures:
        if getattr(feature, "Role", "") == role:
            return feature
    raise LookupError("no Origin feature with role %r" % role)



def build_extrusion(doc, size_name, length=None, series=None, sizes=None,
                    label=None):
    """Create a PartDesign body for ``size_name`` and return it.

    The body contains an envelope Pad and the slot cuts, plus (for sizes whose
    ``Tube`` column is ``Yes``) a through Pocket for the central tube.

    A **square** profile needs one slot profile: a 90 degree PolarPattern maps
    it onto all four faces.  A **rectangular** profile has its two face pairs at
    different distances, so two cutters are built (one per pair) and mirrored,
    because no single rotation can carry a slot from the long face to the short
    face.
    """
    sizes = sizes if sizes is not None else load_sizes()
    if size_name not in sizes:
        raise KeyError("unknown size %r; known: %s"
                       % (size_name, ", ".join(sorted(sizes))))

    row = sizes[size_name]
    width = float(row["Width"])
    height = float(row["Height"])
    radius = float(row["CornerRadius"])
    series_name = str(row["SlotSeries"]).strip()
    if length is None:
        length = float(row["DefaultLength"])

    table = series if series is not None else load_series()
    half = series_points(series_name, table)

    body = doc.addObject("PartDesign::Body", "Body")
    body.Label = label or size_name

    # 1) envelope
    sketch = body.newObject("Sketcher::SketchObject", "Envelope")
    for geom in rounded_rect_geometry(width, height, radius):
        sketch.addGeometry(geom, False)
    doc.recompute()
    constrain_rounded_rect(sketch, width, height, radius)
    doc.recompute()

    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = (sketch, [""])
    pad.Length = length
    doc.recompute()

    # 2) slot cuts
    square = abs(width - height) < 1e-9
    if square:
        # One profile, patterned to all four faces.
        slot_sketch = body.newObject("Sketcher::SketchObject", "Slot")
        add_polygon_to_sketch(slot_sketch, slot_boundary(half, height / 2.0))
        doc.recompute()
        constrain_slot(slot_sketch, half, height / 2.0)
        doc.recompute()

        pocket = body.newObject("PartDesign::Pocket", "SlotPocket")
        pocket.Profile = (slot_sketch, [""])
        pocket.Type = "ThroughAll"
        pocket.Reversed = True
        doc.recompute()

        pattern = body.newObject("PartDesign::PolarPattern", "SlotPattern")
        pattern.Originals = [pocket]
        pattern.Occurrences = 4
        pattern.Angle = 360.0
        doc.recompute()
        last_feature = pattern
    else:
        # A rectangular profile has its face pairs at different distances, so a
        # single rotation cannot carry a slot from the tall face to the wide
        # face.  Build all four cut outlines in one sketch and pocket them
        # together, which also keeps the tree to a single slot feature.
        slot_sketch = body.newObject("Sketcher::SketchObject", "Slot")
        cutter_count = len(slot_boundary(half, height / 2.0))
        index = 0
        for face, angle in (
            (height / 2.0, 0.0),     # +Y tall face
            (height / 2.0, 180.0),   # -Y tall face
            (width / 2.0, 90.0),     # +X wide face
            (width / 2.0, 270.0),    # -X wide face
        ):
            add_polygon_to_sketch(
                slot_sketch, slot_boundary(half, face, angle=angle)
            )
            doc.recompute()
            constrain_slot(slot_sketch, half, face, angle=angle, offset=index)
            doc.recompute()
            index += cutter_count

        pocket = body.newObject("PartDesign::Pocket", "SlotPocket")
        pocket.Profile = (slot_sketch, [""])
        pocket.Type = "ThroughAll"
        pocket.Reversed = True
        doc.recompute()
        last_feature = pocket

    # 3) tube, verbatim from data, only for sizes that declare one.
    #
    # The tube must NOT be cut through: on a rectangular section its span
    # (x = +/-8.2 for the 20 series) meets the side slots, and a through cut
    # severs the profile into two disconnected solids.  A blind pocket from the
    # end face keeps the hollow and leaves the section in one piece, matching
    # how the reference document builds it (a depth-limited pocket rather than
    # a through cut).
    wants_tube = str(row.get("Tube", "No")).strip().lower() in ("yes", "true", "1")
    tube = series_tube(series_name, table)
    if wants_tube and tube:
        tube_sketch = body.newObject("Sketcher::SketchObject", "Tube")
        add_polygon_to_sketch(tube_sketch, tube_boundary(tube))
        doc.recompute()
        # The tube outline is an arbitrary closed loop, so it is pinned the
        # same way as a slot cutter: join the edges, then place each vertex.
        tube_points = tube_boundary(tube)
        tube_count = len(tube_points)
        for i in range(tube_count):
            tube_sketch.addConstraint(
                Constraint("Coincident", i, 2, (i + 1) % tube_count, 1)
            )
        for i in range(1, tube_count):
            x, y = tube_points[i]
            tube_sketch.addConstraint(Constraint("DistanceX", -1, 1, i, 1, x))
            tube_sketch.addConstraint(Constraint("DistanceY", -2, 1, i, 1, y))
        doc.recompute()

        # Depth comes from the size row (``TubeDepth``); it is a blind pocket
        # from the end face, not a through cut, because a through cut severs
        # the section into two disconnected solids.
        tube_depth = float(row.get("TubeDepth", 5.0) or 5.0)

        tube_pocket = body.newObject("PartDesign::Pocket", "TubePocket")
        tube_pocket.Profile = (tube_sketch, [""])
        tube_pocket.Type = "Length"
        tube_pocket.Length = tube_depth
        tube_pocket.Reversed = True
        doc.recompute()
        last_feature = tube_pocket

    # Promote the tip *before* adding the hole.  A Pocket added with
    # Body.newObject() binds to the current tip; if the tip is still the Pad
    # when the hole is created, the hole becomes a sibling of the slot pocket
    # rather than its descendant, and selecting it as the tip silently discards
    # the slot pattern (measured: 17045 with the pattern, 33121 after).
    body.Tip = last_feature
    doc.recompute()

    # 4) centre hole, tapped M5, cut after the pattern so it survives
    if str(row.get("CentreHole", "Yes")).strip().lower() in ("yes", "true", "1"):
        last_feature = add_centre_hole(body, doc)

    body.Tip = last_feature
    doc.recompute()

    # Consumed sketches must not be left drawn over the finished solid.
    hide_sketches(body)

    # Guard against a cut that severs the section.  A profile that comes apart
    # is not a usable extrusion, and it is the kind of fault that is easy to
    # miss because the body still reports a valid shape.
    solid_count = len(body.Shape.Solids)
    if solid_count != 1:
        raise RuntimeError(
            "extrusion %r produced %d disconnected solids; the slot and tube "
            "cuts overlap and break the section. Adjust the series geometry."
            % (size_name, solid_count)
        )
    return body
