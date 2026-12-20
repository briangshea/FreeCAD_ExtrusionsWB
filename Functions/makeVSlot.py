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
import exProfile
from FreeCAD import Base
import Part
import math

def makeBaseObject(obj):
    p = Profile.Profile()

    p.startPoint(-obj.Width/2, -obj.Height/2)
    p.addPoint(   obj.Width/2, -obj.Height/2)
    p.addPoint(   obj.Width/2,  obj.Height/2)
    p.addPoint(  -obj.Width/2,  obj.Height/2)

    face = p.getFace()
    return face.extrude(Base.Vector(0.0,0.0,obj.Length))

def makeVSlotCut(obj):
    p = Profile.Profile()

    # sin of 45deg
    sin45 = math.sin(math.radians(45))

    p.startPoint( 0                                        , obj.d1/2)

    p.addPoint(   obj.d1/2 - obj.Thickness/2/sin45         , obj.d1/2 )

    p.addPoint(   obj.Height/2-2*obj.Thickness - obj.Thickness/2/sin45            , obj.Height/2-2*obj.Thickness)

    p.addPoint(   p.at().x                                 , obj.Height/2-obj.Thickness )

    p.addPoint(   obj.w1/2                                 , p.at().y )

    p.addPoint(   obj.w1/2                                 , obj.Height/2)

    p.addPoint(  -obj.w1/2                                 , obj.Height/2)

    p.addPoint(  -obj.w1/2                                 , obj.Height/2 - obj.Thickness)

    p.addPoint(  -obj.Height/2+2*obj.Thickness + obj.Thickness/2/sin45, p.at().y )

    p.addPoint(   p.at().x                                 , obj.Height/2 - 2*obj.Thickness)

    p.addPoint(  -obj.d1/2 + obj.Thickness/2/sin45         , obj.d1/2)

    face = p.getFace()

    solid  = face.extrude(Base.Vector(0.0,0.0,obj.Length))
    return solid

def makeCenterCut(obj):
    circle = Part.Circle()
    circle.Radius = obj.r1
    face=Part.Face(Part.Wire(circle.toShape()))
    return face.extrude(Base.Vector(0.0,0.0,obj.Length))

def makeVSlot(self, obj):
    baseObj = makeBaseObject(obj)
    slot1   = makeVSlotCut(obj)
    slot2   = makeVSlotCut(obj).rotate(Base.Vector(0,0,0), Base.Vector(0,0,1), 90)
    slot3   = makeVSlotCut(obj).rotate(Base.Vector(0,0,0), Base.Vector(0,0,1), 180)
    slot4   = makeVSlotCut(obj).rotate(Base.Vector(0,0,0), Base.Vector(0,0,1), 270)
    slot5   = makeCenterCut(obj)
    baseObj = baseObj.cut((slot1, slot2, slot3, slot4, slot5))
    baseObj = makeCenterCut(obj, baseObj)

    return baseObj