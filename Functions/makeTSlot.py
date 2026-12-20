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

"""T-slot profile family.

A T-slot shares the throat-and-cavity section of a V-slot but ends in a flat
floor instead of the V flank.  Because the cross-section is data, this family
reuses the shared builder unchanged; the difference lives entirely in the
``points`` of the relevant series entry.

No T-slot reference geometry exists in the contributor's documents yet, so no
T-slot rows are present in ``sizes.profile`` and this family currently offers
no sizes.  Adding a series entry plus a catalogue row is all that is required
to activate it; no code change is needed.
"""

import FreeCAD

from Functions import _body

FAMILY = "T-Slot"
MENU_TEXT = "T-Slot Extrusion"
TOOLTIP = "Create a T-slot extruded aluminium profile"


def sizes(size_table=None):
    """Return the catalogue rows belonging to this family."""
    table = size_table if size_table is not None else _body.load_sizes()
    return {k: v for k, v in table.items()
            if str(v.get("Family", "")).strip() == FAMILY}


def create(doc, size_name, length=None):
    """Create a T-slot extrusion body in ``doc`` and return it."""
    return _body.build_extrusion(doc, size_name, length=length)
