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

"""V-slot profile family.

A V-slot has a T-slot style throat and cavity ending in a 45 degree V flank that
meets a narrow floor.  The cross-section itself is data (``series.json``); this
module only declares the family and forwards to the shared builder.
"""

import FreeCAD

from Functions import _body

FAMILY = "V-Slot"
MENU_TEXT = "V-Slot Extrusion"
TOOLTIP = "Create a V-slot extruded aluminium profile"


def sizes(size_table=None):
    """Return the catalogue rows belonging to this family."""
    table = size_table if size_table is not None else _body.load_sizes()
    return {k: v for k, v in table.items()
            if str(v.get("Family", "")).strip() == FAMILY}


def create(doc, size_name, length=None):
    """Create a V-slot extrusion body in ``doc`` and return it."""
    return _body.build_extrusion(doc, size_name, length=length)


def makeVSlot(self, obj):
    """Legacy entry point retained for existing documents.

    Older files stored a ``Part::FeaturePython`` with a proxy that called this
    method to compute ``obj.Shape``.  The proxy properties no longer exist, so
    the shape is rebuilt from the catalogue defaults for the requested size.
    """
    doc = obj.Document
    size_name = getattr(obj, "Size", None) or "2020"
    length = getattr(obj, "Length", None)
    if length is not None:
        try:
            length = float(getattr(length, "Value", length))
        except (TypeError, ValueError):
            length = None

    body = _body.build_extrusion(doc, size_name, length=length)
    return body.Shape
