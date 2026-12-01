"""Diagnose vase-mode layers: python cad/vasediag.py <step file> [y values...]  (sections at y = const, assembly coords)"""
import sys
import cadquery as cq
from cadquery import Face, Vector
s = cq.importers.importStep(sys.argv[1]).val()
bb = s.BoundingBox()
ys = [float(v) for v in sys.argv[2:]] or [bb.ymin + 0.85 + k for k in range(int(bb.ylen))]
for y in ys:
    sec = Face.makePlane(900, 900, Vector(0, y, 0), Vector(0, 1, 0)).intersect(s)
    fs = sec.Faces()
    loops = sum(1 + len(f.innerWires()) for f in fs)
    if loops != 1 or len(sys.argv) > 2:
        desc = []
        for f in fs:
            b = f.BoundingBox()
            desc.append("F[x %.1f..%.1f z %.1f..%.1f area %.1f]" % (b.xmin, b.xmax, b.zmin, b.zmax, f.Area()))
            for w in f.innerWires():
                wb = w.BoundingBox()
                desc.append("  hole[x %.1f..%.1f z %.1f..%.1f]" % (wb.xmin, wb.xmax, wb.zmin, wb.zmax))
        print("y=%.2f loops=%d  %s" % (y, loops, " ".join(desc)))
