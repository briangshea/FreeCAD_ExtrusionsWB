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

"""Commands for the Extrusions workbench.

One command is registered per profile family.  Each opens a task panel listing
that family's catalogue sizes, then builds a PartDesign body through the shared
builder in ``Functions._body``.

Adding a family means adding a module under ``Functions/`` that exposes
``FAMILY``, ``MENU_TEXT``, ``TOOLTIP``, ``sizes()`` and ``create()``, and
listing it in ``FAMILY_MODULES`` below.  No other file needs to change.
"""

import importlib

import FreeCAD
import FreeCADGui

from FSUtils import iconPath
from Functions import _body

translate = FreeCAD.Qt.translate

# Family modules, in toolbar order.
FAMILY_MODULES = ("Functions.makeVSlot", "Functions.makeTSlot")


def family_modules():
    """Import and return the family modules that exist."""
    modules = []
    for name in FAMILY_MODULES:
        try:
            modules.append(importlib.import_module(name))
        except ImportError:
            FreeCAD.Console.PrintWarning(
                "Extrusions: family module %s unavailable\n" % name
            )
    return modules


def command_name(module):
    """Return the command id for a family module."""
    return "Extrusions_" + module.FAMILY.replace("-", "").replace(" ", "")


# ---------------------------------------------------------------------------
# task panel
# ---------------------------------------------------------------------------

class ExtrusionTaskPanel:
    """Dialog for choosing a size and length for one family.

    Deliberately minimal: the size and length are the only decisions the
    catalogue cannot make for you.  Everything else (envelope, corner radius,
    slot series, tube) comes from the data files and can be edited afterwards
    on the resulting body's features.
    """

    def __init__(self, module):
        from PySide import QtGui

        self.module = module
        self.sizes = module.sizes()
        self.form = QtGui.QWidget()
        self.form.setWindowTitle(module.MENU_TEXT)

        layout = QtGui.QVBoxLayout(self.form)

        heading = QtGui.QLabel("<b>%s</b>" % module.MENU_TEXT)
        layout.addWidget(heading)

        note = QtGui.QLabel(module.TOOLTIP)
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addSpacing(8)

        if not self.sizes:
            empty = QtGui.QLabel(
                translate(
                    "Extrusions",
                    "No sizes are defined for this family yet.\n"
                    "Add a row to Commands/profiles/sizes.profile to create one.",
                )
            )
            empty.setWordWrap(True)
            layout.addWidget(empty)
            self.size_combo = None
            self.length_spin = None
            layout.addStretch(1)
            return

        grid = QtGui.QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QtGui.QLabel(translate("Extrusions", "Size")), 0, 0)
        self.size_combo = QtGui.QComboBox()
        for name in sorted(self.sizes):
            row = self.sizes[name]
            self.size_combo.addItem(
                "%s  (%g x %g)" % (name, row["Width"], row["Height"]), name
            )
        self.size_combo.currentIndexChanged.connect(self._size_changed)
        grid.addWidget(self.size_combo, 0, 1)

        grid.addWidget(QtGui.QLabel(translate("Extrusions", "Length")), 1, 0)
        self.length_spin = QtGui.QDoubleSpinBox()
        self.length_spin.setRange(1.0, 100000.0)
        self.length_spin.setDecimals(2)
        self.length_spin.setSuffix(" mm")
        grid.addWidget(self.length_spin, 1, 1)

        layout.addSpacing(8)
        hint = QtGui.QLabel(
            translate(
                "Extrusions",
                "Profile geometry comes from the catalogue. Bores and "
                "machining are added afterwards as PartDesign features.",
            )
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)

        self._size_changed(0)

    def _size_changed(self, index):
        if self.size_combo is None or self.length_spin is None:
            return
        name = self.size_combo.itemData(index)
        if name is None:
            return
        row = self.sizes[name]
        self.length_spin.setValue(float(row["DefaultLength"]))

    def accept(self):
        if self.size_combo is None:
            return False
        name = self.size_combo.currentData()
        length = self.length_spin.value()
        self.create(name, length)
        return True

    def create(self, size_name, length):
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        doc.openTransaction("Create extrusion")
        try:
            body = self.module.create(doc, size_name, length=length)
            doc.recompute()
        finally:
            doc.commitTransaction()
        if body is not None:
            try:
                FreeCADGui.Selection.clearSelection()
                FreeCADGui.Selection.addSelection(body)
            except Exception:
                pass
        return body


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

class FamilyCommand:
    """One toolbar button, bound to one family module."""

    def __init__(self, module):
        self.module = module

    def GetResources(self):
        return {
            "Pixmap": iconPath + "/Extrusions.svg",
            "MenuText": self.module.MENU_TEXT,
            "ToolTip": self.module.TOOLTIP,
        }

    def Activated(self):
        if FreeCAD.ActiveDocument is None:
            FreeCAD.newDocument()

        panel = ExtrusionTaskPanel(self.module)
        if not panel.sizes:
            FreeCADGui.Control.showDialog(panel)
            return
        FreeCADGui.Control.showDialog(panel)

    def IsActive(self):
        return True


def register():
    """Register one command per available family."""
    registered = []
    for module in family_modules():
        name = command_name(module)
        FreeCADGui.addCommand(name, FamilyCommand(module))
        registered.append(name)
    return registered
