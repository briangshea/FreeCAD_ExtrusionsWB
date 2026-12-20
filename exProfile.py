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
import FreeCAD
import Part

class Profile:
    def __init__(self):
        self.Reset()

    def Reset(self):
        self.edges = []
        self.firstPoint = None
    
    def startPoint(self, x, y):
        self.Reset()
        self.addPoint(x, y) 

    def addPoint(self, x, y):
        p = FreeCAD.Base.Vector(x, y, 0)
        if self.firstPoint is None:
            self.firstPoint = p
        else:
            self.edges.append(Part.makeLine(self.lastPoint, p))
        self.lastPoint = p
    
    def addPointRelative(self, dx, dy):
        if self.firstPoint is None:
            """Assume first point is 0,0"""
            p = FreeCAD.Base.Vector(dx, dy, 0)
            self.firstPoint = p
            self.lastPoint = p
            return
        else:
            p = self.lastPoint + FreeCAD.Base.Vector(dx, dy, 0)
            self.edges.append(Part.makeLine(self.lastPoint, p))
            self.lastPoint = p
    
    def addArc(self, x1, y1, x2, y2):
        midPoint = FreeCAD.Base.Vector(x1, y1, 0)
        endPoint = FreeCAD.Base.Vector(x2, y2, 0)
        self.edges.append(Part.Arc(self.lastPoint, midPoint, endPoint).toShape())
        self.lastPoint = endPoint

    def getWireFrame(self) -> Part.Wire:
        return Part.Wire(self.edges)

    def getClosedWireFrame(self) -> Part.Wire:
        #if(self.lastPoint != self.firstPoint):
        self.edges.append(Part.makeLine(self.lastPoint, self.firstPoint))
        
        w = Part.Wire(self.edges)
        return w
    
    def getFace(self) -> Part.Face:
        w = self.getClosedWireFrame()
        return Part.Face(w)
    
    def at(self) -> FreeCAD.Base.Vector:
        return self.lastPoint
