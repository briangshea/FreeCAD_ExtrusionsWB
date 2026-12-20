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

import Functions

from FreeCAD import Gui
from FreeCAD import Base
import FreeCAD
import FreeCADGui
import Part
from pathlib import Path
from FSUtils import profilepath
from FSUtils import csv2dict
import importlib

translate = FreeCAD.Qt.translate

# function to open a csv file and convert it to a dictionary
ProfileData = {}
ProfileTitles = {}
filelist = Path(profilepath).glob('*.profile')
for fileitem in filelist:
    FreeCAD.Console.PrintLog("reading " + str(item) + "\n")
    tables = csv2dict(str(fileitem), fileitem.stem, fieldsnamed=True)
    for tablename in tables.keys():
        if tablename == 'titles':
            ProfileTitles.update(tables[tablename])
        else:
            ProfileData[tablename] = tables[tablename]


class ExtrusionBaseObject:
    """A Base Class for all extrusion type parts"""
    
    def __init__(self, obj, attachTo):
        self.addBasicProperties(obj, attachTo)

    def addBasicProperties(self, obj, attachTo):
        if not hasattr(obj, "Length"):
            obj.addProperty("App::PropertyDistance", "Length", "Parameters", translate(
                "Extrusions", "Length of Extrusion")).Length = 50.0
        if not hasattr(obj, "Height"):
            obj.addProperty("App::PropertyDistance", "Height", "Parameters", translate(
                "Extrusions", "Height of Extrusion"), 1).Height = 20.0
        if not hasattr(obj, "Width"):
            obj.addProperty("App::PropertyDistance", "Width", "Parameters", translate(
                "Extrusions", "Width of Extrusion")).Width = 20.0
        if not hasattr(obj, "r1"):
            obj.addProperty("App::PropertyDistance", "r1", "Parameters", translate(
                "Extrusions", "Center Radius"), 1).r1 = 2
        if not hasattr(obj, "BaseObject"):
            obj.addProperty(
                "App::PropertyXLinkSub", "BaseObject", "Parameters", translate("Extrusions", "Base Object")
            ).BaseObject = attachTo
        if not hasattr(obj, "w1"):
            obj.addProperty("App::PropertyDistance", "w1", "Parameters", translate(
                "Extrusions", "Slot Width 1"), 1).w1 = 5.26
        if not hasattr(obj, "w2"):
            obj.addProperty("App::PropertyDistance", "w2", "Parameters", translate(
                "Extrusions", "Slot Width 2"), 1).w2 = 11.99
        if not hasattr(obj, "SlotHeight"):
            obj.addProperty("App::PropertyDistance", "SlotDepth", "Parameters", translate(
                "Extrusions", "Slot Depth"), 1).SlotDepth = 4.0
        if not hasattr(obj, "Thickness"):
            obj.addProperty("App::PropertyDistance", "Thickness", "Parameters", translate(
                "Extrusions", "Thickness"), 1).Thickness = 1.5
        if not hasattr(obj, "d1"):
            obj.addProperty("App::PropertyDistance", "d1", "Parameters", translate(
                "Extrusions", "d1"), 1).d1 = 7.32

class ExtrusionObject(ExtrusionBaseObject):
    def __init__(self, obj, type, attachTo):
        super().__init__(obj, attachTo)
        self.VerifyMissingAttrs(obj, type)
        obj.Proxy = self
    
    def VerifyMissingAttrs(self, obj, type=None):
        """Verify any missing attributes and add if necessary"""
        return
    
    def execute(self, obj):
        try:
            baseObj = obj.BaseObject[0]
            shape = baseObj.getSubObject(obj.BaseObject[1][0])
        except:
            baseObj = None
            shape = None

        function = "makeVSlot"
        if not hasattr(self, function):
            module = "Functions." + function
            setattr(ExtrusionObject, function, getattr(
                importlib.import_module(module), function))

        obj.Shape = self.makeVSlot(obj)

class ExtrusionViewProviderTree:
    """A View provider for custom icon."""

    def __init__(self, obj):
        obj.Proxy = self
        self.Object = obj.Object

    def attach(self, obj):
        self.Object = obj.Object
        return

    def updateData(self, fp, prop):
        return

    def getDisplayModes(self, obj):
        modes = []
        return modes

    def setDisplayMode(self, mode):
        return mode

    def onChanged(self, vp, prop):
        return

    def dumps(self):
        # return {'ObjectName' : self.Object.Name}
        return None

    def loads(self, state):
        if state is not None:
            import FreeCAD
            doc = FreeCAD.ActiveDocument  # crap
            self.Object = doc.getObject(state['ObjectName'])

    def getIcon(self):
        return None

class CreateExtrusion():
    """Create Extruded Profile Part"""

    def GetResources(self):
        return {"Pixmap"   : "",
                "Accel"    : "",
                "MenuText" : "Create Extrusion",
                "ToolTip"  : "Creates a V-Slot Extruded Profile" }
    
    def Activated(self):
        """Do Something nifty here."""
        type = "V_Slot20x20"
        
        a = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", type)
        ExtrusionObject(a, type, None)
        
        ExtrusionViewProviderTree(a.ViewObject)
        FreeCAD.ActiveDocument.recompute()
        return
    
    def IsActive(self):
        """Here you can define if the command must be active or not (greyed) if certain conditions
        are met or not. This function is optional."""
        return Gui.ActiveDocument is not None
    
Gui.addCommand("CreateExtrusion", CreateExtrusion())