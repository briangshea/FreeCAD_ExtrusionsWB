# ***************************************************************************
# *   Copyright (c) 2025 Brian G. Shea bgshea@gmail.com                     *
# *                                                                         *
# *   This file is part of the FreeCAD CAx development system.              *
# *                                                                         *
# *   This library is free software; you can redistribute it and/or         *
# *   modify it under the terms of the GNU Lesser General Public            *
# *   License as published by the Free Software Foundation; either          *
# *   version 2.1 of the License, or (at your option) any later version.    *
# *                                                                         *
# *   This library is distributed in the hope that it will be useful,       *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU Lesser General Public License for more details.                   *
# ***************************************************************************

"""Geometry builder functions for the Extrusions workbench.

Each module in this package implements one profile family.  A family owns the
cross-section construction for its slot; size and slot-series parameters are
supplied from the data files in ``Commands/profiles``.
"""
