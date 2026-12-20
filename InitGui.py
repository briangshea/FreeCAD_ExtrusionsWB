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
# ***************************************************************************/
import os
import FreeCADGui
from FSUtils import languagePath, iconPath

class ExtrusionsWorkbench (FreeCADGui.Workbench):

    MenuText = "Extrusions"
    ToolTip = "A set of Extruded Profiles."
    Icon = os.path.join(iconPath, "Extrusions.svg")

    def Initialize(self):
        """Register one command per profile family and build the toolbar.

        The command list comes from ``Commands.CreateExtrusion.register()``,
        which walks the family modules.  Adding a family therefore adds a
        toolbar button without touching this file.
        """
        import Commands.CreateExtrusion as create_extrusion

        self.list = create_extrusion.register()
        if self.list:
            self.appendToolbar("Extrusions", self.list)
            self.appendMenu("Extrusions", self.list)
        else:
            FreeCAD.Console.PrintWarning(
                "Extrusions: no profile families were registered\n"
            )

    def Activated(self):
        """This function is executed whenever the workbench is activated"""
        return

    def Deactivated(self):
        """This function is executed whenever the workbench is deactivated"""
        return

    def ContextMenu(self, recipient):
        """This function is executed whenever the user right-clicks on screen"""
        # "recipient" will be either "view" or "tree"
        self.appendContextMenu("Extrusions", self.list) # add commands to the context menu

    def GetClassName(self):
        # This function is mandatory if this is a full Python workbench
        # This is not a template, the returned string should be exactly "Gui::PythonWorkbench"
        return "Gui::PythonWorkbench"

FreeCADGui.addWorkbench(ExtrusionsWorkbench())
