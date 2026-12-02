#!/usr/bin/env python3
"""AngelWing Seraph 600 - CAD build (CadQuery).

Run from the project root:   .venv/bin/python cad/angelwing.py
Outputs:  out/step/*.step        parts in assembly position + AngelWing_assembly.step
          out/stl/<material>/    parts in PRINT orientation (bed face on z = 0)
          out/parts.json         tessellated assembly for the 3D preview + report data

Wing panels and winglets are designed for SPIRAL VASE MODE: every internal feature (ribs, spar tube,
key slots, wire channel) is connected to the outside by a thin slit, so each layer is one closed line.
"""
import json
import math
import os
import sys
from math import sin, cos, radians, pi

import cadquery as cq
from cadquery import Vector, Edge, Wire, Solid, Face

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geom as G  # noqa: E402
from angelwing_params import *  # noqa: E402,F401,F403  (hardware envelopes + layout constants)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
WHITE, GOLD, GREY, BLACK = (0.94, 0.95, 0.96), (0.96, 0.62, 0.14), (0.62, 0.66, 0.72), (0.12, 0.13, 0.15)
RED = (0.85, 0.2, 0.18)
Y_W = G.Y_WING
VASE = "LW-PLA-VASE"


# ---------------------------------------------------------------- helpers
def V(p):
    return p if isinstance(p, Vector) else Vector(*p)


def box(x0, x1, y0, y1, z0, z1):
    return Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def cyl(p0, p1, r):
    d = V(p1) - V(p0)
    return Solid.makeCylinder(r, d.Length, V(p0), d)


def prism(pts, z0=-60.0, z1=80.0):
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).translate((0, 0, z0)).val()


def plate(pts, thick):
    """thin solid: planar 3D polygon extruded +-thick/2 along its normal."""
    v = [V(p) for p in pts]
    n = (v[1] - v[0]).cross(v[2] - v[1]).normalized()
    w = Wire.makePolygon([p - n * (thick / 2) for p in v], close=True)
    return Solid.extrudeLinear(w, [], n * thick)


def hexprism(tf, x0, x1, tr, w, inset=0.0):
    k = inset * 1.414
    return prism([(tf + k, 0), (x0 + inset * 0.414, w - inset), (x1 - inset * 0.414, w - inset), (tr - k, 0),
                  (x1 - inset * 0.414, -(w - inset)), (x0 + inset * 0.414, -(w - inset))])


def sec_wire(a, sign=1):
    pts = [V(p) for p in G.section_pts(a, sign)]
    return Wire.assembleEdges([Edge.makeSpline(pts), Edge.makeLine(pts[-1], pts[0])])


def loft(stations):
    """stations: list of signed arc lengths"""
    s = Solid.makeLoft([sec_wire(abs(a), 1 if a >= 0 else -1) for a in stations])
    assert s.isValid() and s.Volume() > 0
    return s


def clip_loft(stations, off_u, off_l, xc0=0.02, n=24):
    """wing-shaped tool: upper skin moved inward by off_u, lower skin inward by off_l (negative = outward)."""
    fr = [xc0 + (1 - xc0) * (1 - cos(pi * k / n)) / 2 for k in range(n + 1)]
    wires = []
    for a in stations:
        sg = 1 if a >= 0 else -1
        up = [V(G.world(a, *G.local(a, xc, 1, off_u), sg)) for xc in reversed(fr)]
        lo = [V(G.world(a, *G.local(a, xc, -1, off_l), sg)) for xc in fr]
        wires.append(Wire.assembleEdges([Edge.makeSpline(up), Edge.makeLine(up[-1], lo[0]), Edge.makeSpline(lo), Edge.makeLine(lo[-1], up[0])]))
    s = Solid.makeLoft(wires)
    assert s.isValid()
    return s


def slab(off, side_, ymax=24.0, step=4.0, ztop=80.0):
    """solid 'everything above' the upper (side_=+1) or lower (side_=-1) skin moved inward by off."""
    fr = [0.012 + (0.80 - 0.012) * k / 35 for k in range(36)]
    wires, y = [], -ymax
    while y <= ymax + 1e-6:
        pts = [V((x, y, z)) for x, z in (G.local(abs(y), xc, side_, off) for xc in fr)]
        a, b = Vector(pts[-1].x, y, ztop), Vector(pts[0].x, y, ztop)
        wires.append(Wire.assembleEdges([Edge.makeSpline(pts), Edge.makeLine(pts[-1], a), Edge.makeLine(a, b),
                                         Edge.makeLine(b, pts[0])]))
        y += step
    s = Solid.makeLoft(wires)
    assert s.isValid()
    return s


def cut_all(body, cutters):
    for c in cutters:
        body = body.cut(c)
    return body


def fuse_all(shapes):
    s = shapes[0]
    for o in shapes[1:]:
        s = s.fuse(o)
    return s.clean()


def mirror_y(s):
    return s.mirror("XZ")


def side(v, sign):
    return (v[0], sign * v[1], v[2])


# ---------------------------------------------------------------- derived layout numbers
def layout():
    L = {}
    o4y = O4["w"] / 2
    floor_o4 = max(G.surf(o4y, x, -1, SKIN) for x in (O4["x0"], O4["x0"] + O4["l"]))
    L["zd"] = floor_o4 + 0.8 + O4["h"] + 1.0                 # deck underside: floor + gap + O4 + spacer
    L["bat_bottom"] = L["zd"] + DECK["t"]
    def room(x0):
        xs = [x0 + BAT["l"] * k / 6 for k in range(7)]
        return min(G.surf(y, x, 1, HATCH_T) for x in xs for y in (0, BAT["w"] / 2)) - L["bat_bottom"] - 0.5
    L["bat_max_h"] = room(BAT["x0"])
    fits = [x0 for x0 in range(40, 75) if room(x0) >= BAT["h"]]
    L["bat_x0_min"], L["bat_x0_max"] = (min(fits), min(max(fits), int(DECK["x1"] - BAT["l"]))) if fits else (0, 0)
    L["cam_z"] = G.zmid(0, 7.0)
    sp = SERVO_POCKET
    xs, ys = (sp["x0"], sp["x0"] + SERVO["l"]), (sp["y0"], sp["y0"] + SERVO["w"])
    L["servo_floor"] = min(G.surf(y, x, 1) for x in xs for y in ys) - SERVO["t"] - SERVO_LID["drop"]   # room for the flush lid
    L["servo_skin"] = min(L["servo_floor"] - G.surf(y, x, -1) for x in xs for y in ys)
    L["spar_wall"] = min(min(SPAR["z"] - SPAR["d"] / 2 - G.surf(y, SPAR["x"], -1), G.surf(y, SPAR["x"], 1) - SPAR["z"] - SPAR["d"] / 2)
                         for y in range(0, int(SPAR["half"]) + 1, 10))
    return L


def channel_wall(p0, p1, r):
    m = 99.0
    for k in range(61):
        t = k / 60
        x, y, z = (p0[i] + (p1[i] - p0[i]) * t for i in range(3))
        if 16.5 < y < SERVO_POCKET["y0"]:
            m = min(m, z - r - G.surf(y, x, -1), G.surf(y, x, 1) - z - r)
    return m


L = layout()
SERVO_P0 = (SERVO_POCKET["x0"] + 7.0, SERVO_POCKET["y0"] + 1.0, L["servo_floor"] + 2.6)   # wire channel, servo end
BAY_P1 = (150.0, 15.0, L["zd"] - 2.9)                                                    # wire channel, bay end
L["wire_wall"] = channel_wall(SERVO_P0, BAY_P1, 1.8)
for _k in ("servo_skin", "spar_wall", "wire_wall"):
    assert L[_k] > 1.2, (_k, L[_k])
assert L["bat_max_h"] >= BAT["h"], ("battery does not fit under the hatch at x0", L["bat_max_h"])


# ---------------------------------------------------------------- shared features
def channel(sign):
    """flat 8.6 x 3.6 mm servo wire slot from the servo pocket to the bay: a servo plug passes through."""
    a, b = V(side(SERVO_P0, sign)), V(side(BAY_P1, sign))
    d = b - a
    sd = Vector(d.y, -d.x, 0).normalized()
    return cq.Workplane(cq.Plane(origin=a, xDir=sd, normal=d)).rect(8.6, 3.6).extrude(d.Length).val()


def spar_hole():
    h = SPAR["half"] + 0.6
    return cyl((SPAR["x"], -h, SPAR["z"]), (SPAR["x"], h, SPAR["z"]), (SPAR["d"] + FIT) / 2)


def key_slot(c, d, wide, thin, anchor, slit=True, dn=None):
    """Slot for a joint key centred on joint point c.  d = insertion (and print-up) direction.
    The slot grows at 45 deg from where its slit meets it, so in vase mode every new layer is supported.
    anchor 'end': slit joins the -wide end (upright key).  anchor 'mid': slit joins the middle (flat key).
    Returns [slot, slit] (slit = thin plate from the slot out through the -wide / -thin side)."""
    c, d, wide, thin = V(c), V(d).normalized(), V(wide).normalized(), V(thin).normalized()
    half, W, T = KEY["l"] / 2 + 0.4, KEY["w"] + KEY["fit"], KEY["t"] + KEY["fit"]
    if anchor == "end":
        prof = [(-half - W, -W / 2), (-half, W / 2), (half, W / 2), (half, -W / 2)]
        s0, dn, lead = c + wide * (-W / 2), wide * -1, W
    else:
        prof = [(-half - W / 2, 0), (-half, W / 2), (half, W / 2), (half, -W / 2), (-half, -W / 2)]
        s0, dn, lead = c, (V(dn) if dn is not None else thin * -1), W / 2
    out = [plate([c + d * a + wide * b for a, b in prof], T)]
    if slit:
        pa, pb = s0 - d * (half + lead + 2.0), s0 + d * half      # the slit starts before the slot does
        out.append(plate([pa, pb, pb + dn * 25, pa + dn * 25], SLIT))
    return out


def pod_solid():
    x0, x1, r, zc = POD["x0"], POD["x1"], POD["r"], POD["z"]
    n = 18
    pts = [V((x0, 0, zc))] + [V((x0 + 0.72 * (x1 - x0) * u / n, 0, zc + r * sin(pi / 2 * u / n) ** 0.7)) for u in range(1, n + 1)]
    top, axis = Vector(x1, 0, zc + r), Vector(x1, 0, zc)
    w = Wire.assembleEdges([Edge.makeSpline(pts), Edge.makeLine(pts[-1], top), Edge.makeLine(top, axis), Edge.makeLine(axis, pts[0])])
    return Solid.revolve(w, [], 360.0, Vector(0, 0, zc), Vector(1, 0, zc))


def pod_r(x):
    x0, x1, r = POD["x0"], POD["x1"], POD["r"]
    if x <= x0:
        return 0.0
    u = min((x - x0) / (0.72 * (x1 - x0)), 1.0)
    return r * sin(pi / 2 * u) ** 0.7


def groove():
    """open wire trough for the motor leads along the top of the body / pod."""
    xs = [168 + (301 - 168) * k / 60 for k in range(61)]
    top = [max(G.surf(0, min(x, G.XTE - 0.5), 1), POD["z"] + pod_r(x) if x > POD["x0"] else -99) for x in xs]
    pts = [(x, t - 4.0) for x, t in zip(xs, top)] + [(301, 80), (168, 80)]
    return cq.Workplane("XZ").polyline(pts).close().extrude(3.5, both=True).val()




# ---------------------------------------------------------------- centre body (nose + centre + hatch + skid)
def build_core():
    st = [0, 4, 8, 12, 16, 20, 25, 30, 36, 42, 48, 54, 60]
    loft_c = loft([-a for a in reversed(st[1:])] + st)
    raw = loft_c.fuse(pod_solid()).intersect(box(0, 330, -70, 70, -70, 70)).clean()

    top_h = slab(HATCH_T, 1)
    floor = slab(SKIN, -1)
    hexH, hexU, hexL = hexprism(**HEX_H), hexprism(**HEX_U), hexprism(**HEX_L)
    recess = hexH.intersect(top_h)
    bay_l = hexL.intersect(floor)
    bay_u = hexU.intersect(box(-20, 220, -40, 40, L["zd"], 80))

    # hatch: skin patch + two front tongues
    hatch = raw.intersect(hexprism(inset=0.25, **HEX_H)).intersect(top_h)
    layer = slab(HATCH_T + 1.6, 1).cut(slab(HATCH_T - 0.01, 1))
    tongues, tongue_pockets = [], []
    pocket_layer = slab(HATCH_T + 1.9, 1).cut(slab(HATCH_T - 0.2, 1))
    for sg in (-1, 1):
        y0, y1 = sorted((sg * 7.2, sg * 11.3))
        tongues.append(box(9.5, 24, y0, y1, -60, 80).intersect(layer).intersect(raw))
        tongue_pockets.append(box(9.0, 24.5, y0 - 0.3, y1 + 0.3, -60, 80).intersect(pocket_layer))
    hatch = fuse_all([hatch] + tongues)
    for mx, my in MAGNETS:
        hatch = hatch.cut(cyl((mx, my, -60), (mx, my, 80), 2.58))
    for xc in (134.0, 142.0, 150.0):
        hatch = hatch.cut(box(xc - 1.25, xc + 1.25, -11, 11, -60, 80))

    cz = L["cam_z"]
    cutters = [recess, bay_l, bay_u] + tongue_pockets
    # camera pocket: 3.5 mm longer than the camera so it sits recessed behind the PLA nose lip
    cutters.append(box(-1, CAM["d"] + 3.5, -CAM["w"] / 2 - 0.2, CAM["w"] / 2 + 0.2, cz - CAM["h"] / 2 - 0.2, cz + CAM["h"] / 2 + 0.2))
    for sg in (-1, 1):                                  # cooling air intakes beside the camera
        y0, y1 = sorted((sg * 7.7, sg * 10.9))
        cutters.append(box(-1, 26, y0, y1, cz - 4.5, cz + 4.5))
    mag_layer = slab(HATCH_T + 2.2, 1)
    for mx, my in MAGNETS:
        cutters.append(cyl((mx, my, -60), (mx, my, 80), 2.6).intersect(mag_layer))
    cutters += [groove(), spar_hole()]
    yr = G.Y_ROOT
    for sg in (-1, 1):
        cutters.append(channel(sg))
        for ky in NOSE_KEYS_Y:
            cutters += key_slot((G.X_NOSE, sg * ky, G.zmid(ky, G.X_NOSE)), (1, 0, 0), (0, 1, 0), (0, 0, 1), "mid", slit=False)
        for x in ROOT_KEYS_X:                           # keys of the glued wing root
            cutters += key_slot((x, sg * yr, G.zmid(yr, x)), (0, sg, 0), (1, 0, 0), (0, 0, 1), "mid", slit=False)
    for ky in MID_KEYS_Y:                               # keys between the front and rear centre pieces
        cutters += key_slot((X_MID, ky, G.zmid(abs(ky), X_MID)), (1, 0, 0), (0, 1, 0), (0, 0, 1), "mid", slit=False)
    cutters.append(box(POD["x1"] - 13.5, POD["x1"] + 1, -5.65, 5.65, POD["z"] - 5.65, POD["z"] + 5.65))   # motor mount socket
    core = cut_all(raw, cutters)
    for sg in (-1, 1):                                  # CG bumps on the underside
        core = core.fuse(Solid.makeSphere(2.0, Vector(G.X_CG, sg * 50, G.surf(50, G.X_CG, -1))))
    core = core.clean()
    nose = core.intersect(box(-5, G.X_NOSE, -80, 80, -80, 80))
    centre = (core.intersect(box(G.X_NOSE, X_MID, -80, 80, -80, 80)), core.intersect(box(X_MID, 340, -80, 80, -80, 80)))

    return nose, centre, hatch


def build_skid():
    """belly skid: 1.6 mm shell under the centre line (the body's own underside moved down), glued on, replaceable."""
    st = [0, 4, 8, 12, 16]
    body = loft([-a for a in reversed(st[1:])] + st)
    sk = SKID
    outline = prism([(sk["x0"], 0), (sk["x0"] + sk["w"], sk["w"]), (sk["x1"] - sk["w"], sk["w"]), (sk["x1"], 0),
                     (sk["x1"] - sk["w"], -sk["w"]), (sk["x0"] + sk["w"], -sk["w"])])
    return body.translate(Vector(0, 0, -sk["t"])).intersect(outline).cut(body).cut(pod_solid()).clean()


# ---------------------------------------------------------------- wing (right side), vase mode
def hinge_frame():
    a0, a1 = G.ELEVON
    p0 = Vector(G.hinge_x(a0), a0, G.surf(a0, G.hinge_x(a0), 1))
    p1 = Vector(G.hinge_x(a1), a1, G.surf(a1, G.hinge_x(a1), 1))
    h = (p1 - p0).normalized()
    nv = Vector(h.y, -h.x, 0).normalized()          # horizontal, pointing aft
    w = h.cross(nv).normalized()
    if w.z < 0:
        w = w * -1
    return p0, p1, h, nv, w


def halfspace(origin, h, n, length):
    """big block on the +n side of the plane through origin containing h."""
    pl = cq.Plane(origin=origin, xDir=h, normal=n)
    return cq.Workplane(pl).center(length / 2, 0).rect(length + 160, 300).extrude(260).val()


def servo_pocket_pts(grow=0.0):
    """hexagon: both ends pointed, so the pocket walls start and finish at 45 deg in the print."""
    sp = SERVO_POCKET
    x0, x1, y0, y1 = sp["x0"] - grow, sp["x0"] + SERVO["l"] + grow, sp["y0"] - grow, sp["y0"] + SERVO["w"] + grow
    hw = (x1 - x0) / 2
    return [(x0, y0), ((x0 + x1) / 2, y0 - hw), (x1, y0), (x1, y1), ((x0 + x1) / 2, y1 + hw), (x0, y1)]


def horn_pocket_pts(grow=0.0):
    """slot for the horn stem, open at the top, floor = the bottom skin (cut through by hand: vase mode cannot
    print a hole straight through the elevon). Pointed towards the root so every vase layer is supported."""
    hx, st = G.hinge_x(HORN_Y), HORN_STEM
    x0, x1 = hx + st["u0"] - 0.2 - grow, hx + st["u1"] + 0.2 + grow
    y0, y1 = HORN_Y - st["t"] / 2 - 0.15 - grow, HORN_Y + st["t"] / 2 + 0.15 + grow
    return [(x0, y0), ((x0 + x1) / 2, y0 - (x1 - x0) / 2), (x1, y0), (x1, y1), (x0, y1)]


def winglet_keys(panel=False):
    """panel=True: slits for the outer wing panel, which prints with y up while this joint is tilted.
    There the slit must lie in the layer plane (straight down) and stop where the slot opens into the joint face."""
    a = G.A_SPLIT
    (_, _), (ny, nz), ph = G.spine(a)
    t, n = Vector(0, cos(ph), sin(ph)), Vector(0, ny, nz)
    out = []
    for xc in (0.30, 0.55):
        xu, zu = G.local(a, xc, 1)
        xl, zl = G.local(a, xc, -1)
        assert zu - zl > KEY["t"] + 4.5
        # The joint sits in the curved blend (R 28): a straight slot drifts towards the outside of the bend,
        # so it is set 1.2 mm towards the inside to stay within the skin over its whole length.
        c = V(G.world(a, (xu + xl) / 2, (zu + zl) / 2 + 1.2))
        if panel:
            # slit upward: near the joint the slot opens into the tilted end face, which in a layer is the TOP edge;
            # a slit to the underside would cut the layer in two at the hand-over.
            out += key_slot(c, t, (1, 0, 0), n, "mid", dn=(0, 0, 1))
        else:
            out += key_slot(c, t, (1, 0, 0), n, "mid")
    return out


def channel_touch_y():
    """spanwise position where the wire channel first runs into the servo pocket (its slit must stop there)."""
    a, b, poly = SERVO_P0, BAY_P1, servo_pocket_pts()
    ex = 4.3 * math.hypot(b[0] - a[0], b[1] - a[1]) / abs(b[1] - a[1])
    y = Y_W
    while y < a[1]:
        xc = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])
        xs = [p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]) for p, q in zip(poly, poly[1:] + poly[:1])
              if (p[1] - y) * (q[1] - y) < 0]
        if xs and xc + ex > min(xs) and xc - ex < max(xs):
            return y
        y += 0.05
    return a[1]


def build_servo_lid():
    """flush lid for the right servo pocket: top = the wing skin, bottom = flat (prints flat side down),
    with a slot for the servo arm. Held by clear tape so the servo stays accessible."""
    sl = SERVO_LID
    z_lid = L["servo_floor"] + SERVO["t"] - 0.4 + sl["gap"]       # servo is SERVO["t"] - 0.4 high
    skin = loft([88, 94, 100, 106, 112, 118, 124, 130, 136, 142, 148, 154])
    lid = prism(servo_pocket_pts(-sl["edge"]), z_lid, 80).intersect(skin)
    t_min = min(G.surf(y, x, 1) - z_lid for x, y in servo_pocket_pts(-sl["edge"]))
    assert t_min >= 0.8, ("servo lid too thin", t_min)
    ax, ay = SERVO_POCKET["x0"] + sl["arm_x"], SERVO_POCKET["y0"] + sl["arm_y"]
    lid = lid.cut(box(ax - sl["slot"][0] / 2, ax + sl["slot"][0] / 2, ay - sl["slot"][1] / 2, ay + sl["slot"][1] / 2, -80, 80))
    print("servo lid: %.1f..%.1f mm thick" % (t_min, max(G.surf(y, x, 1) - z_lid for x, y in servo_pocket_pts())))
    return lid.clean()


def build_wing():
    flat = [Y_W, 66, 72, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 210, 220, 230, 240, 250, 256, G.F]
    raw = loft(flat + [G.F + G.ARC / 2 * k / 4 for k in range(1, 5)])
    # Tools are copies of the wing itself moved down, never a separately lofted surface: two lofts of the "same"
    # shape differ by a few tenths of a millimetre, which is the whole skin thickness.
    def sunk(dz):
        return raw.translate(Vector(0, 0, -dz))
    under = sunk(TOP_SKIN)                                # everything below the top skin (and out through the bottom)
    p0, p1, h, nv, w = hinge_frame()
    a0, a1 = G.ELEVON
    span = (p1 - p0).Length
    cut = []

    # 1. ribs: slits from the underside up to the top skin, clipped to the planform and kept clear of the open pockets
    yr0, yr1 = Y_W - 1, 250.0
    ys = [yr0 + (yr1 - yr0) * k / 30 for k in range(31)]
    # ribs stay ahead of the hinge (the elevon is a closed box) and clear of every feature that has its own slit:
    # two slits meeting the same hole would cut the material between them loose.
    planform = prism([(G.le(y) + 7, y) for y in ys] + [(G.hinge_x(y) - 9, y) for y in reversed(ys)])
    ca, cb = V(SERVO_P0), V(BAY_P1)
    cn = Vector(cb.y - ca.y, ca.x - cb.x, 0).normalized() * 6.5
    clear = [prism(servo_pocket_pts(2.5)),
             box(SPAR["x"] - 4.6, SPAR["x"] + 4.6, 0, SPAR["half"] + 3, -80, 80),
             prism([(ca.x + cn.x, ca.y + cn.y), (cb.x + cn.x, cb.y + cn.y), (cb.x - cn.x, cb.y - cn.y), (ca.x - cn.x, ca.y - cn.y)])]
    clear += [box(x - 3.2, x + 3.2, Y_SPLIT - 19, Y_SPLIT + 11, -80, 80) for x in SPLIT_KEYS_X]
    clear += [box(x - 6.5, x + 6.5, 0, Y_W + 11, -80, 80) for x in ROOT_KEYS_X]
    rib_zone = cut_all(under.intersect(planform), clear)
    n_ribs = 0
    for fam in (RIB_A, RIB_B):
        c = fam["c0"]
        while c <= fam["c1"]:
            xa, xb = c + fam["slope"] * (yr0 - 60), c + fam["slope"] * (yr1 - 60)
            s = plate([(xa, yr0, -60), (xb, yr1, -60), (xb, yr1, 80), (xa, yr0, 80)], SLIT).intersect(rib_zone)
            if s.Volume() > 0.5:
                cut.append(s)
                n_ribs += 1
            c += fam["step"]

    # 2. spar tube + keyhole slit
    cut.append(spar_hole())
    cut.append(plate([(SPAR["x"], Y_W - 1, SPAR["z"]), (SPAR["x"], SPAR["half"] + 0.6, SPAR["z"]),
                      (SPAR["x"], SPAR["half"] + 0.6, -40), (SPAR["x"], Y_W - 1, -40)], SLIT))

    # 3. servo pocket (open to the top) + wire channel with its slit (the slit stops at the pocket)
    cut.append(prism(servo_pocket_pts(), L["servo_floor"], 80))
    cut.append(channel(1))
    a, b = V(SERVO_P0), V(BAY_P1)
    # the channel's slit goes UP through the top skin, like the pocket it runs into: a slit to the underside would
    # cut the layer in two where the channel meets the open pocket.
    cut.append(plate([a, b, b + Vector(0, 0, 30), a + Vector(0, 0, 30)], SLIT).intersect(box(-50, 500, Y_W - 1, channel_touch_y() + 0.3, -80, 80)))

    # 4. hinge: V-groove from below; the top skin stays as the cut line. TPU link slots just under the skin.
    beta = radians(32)
    nt = (nv * cos(beta) + w * sin(beta)).normalized()
    apex = p0 + w * 0.6                               # the skin bulges up to 0.43 mm above the straight hinge line
    wedge = halfspace(apex, h, nv, span).cut(halfspace(apex, h, nt, span))
    cut.append(wedge.intersect(under).intersect(box(-50, 500, Y_W - 3, a1, -80, 80)))
    for ae in (a0, a1):                                # END_GAP wide notches in the trailing edge: cut both edges, remove the strip
        cut.append(box(G.te(ae) - 1.5, G.te(ae) + 6, ae - END_GAP / 2, ae + END_GAP / 2, -80, 80))
    link_top, link_bot = sunk(TOP_SKIN - 0.05), sunk(TOP_SKIN + HINGE_LINK["t"] + 0.3)
    for s0 in HINGE_S:
        s1 = s0 + 7 + HINGE_LINK["w"] + 0.6
        prof = [(s0, 0), (s0 + 7, 7), (s1 - 14 * nv.y / h.y, 7), (s1, -7), (s0 + 7, -7)]   # far edge at constant y: every layer meets the groove
        cut.append(prism([(p0.x + s * h.x + u * nv.x, p0.y + s * h.y + u * nv.y) for s, u in prof]).intersect(link_top).cut(link_bot))

    # 5. horn pocket in the elevon, from the top, closed at the bottom
    cut.append(prism(horn_pocket_pts()).intersect(sunk(-0.9)))

    # 6. joint keys: two upright keys + one flat elevon key at the panel split, two flat keys at the winglet
    for x in SPLIT_KEYS_X:
        assert G.surf(Y_SPLIT, x, 1) - G.surf(Y_SPLIT, x, -1) > KEY["w"] + 2.0, x
        cut += key_slot((x, Y_SPLIT, G.zmid(Y_SPLIT, x)), (0, 1, 0), (0, 0, 1), (1, 0, 0), "end")
    xe = G.hinge_x(Y_SPLIT) + 12.0
    cut += key_slot((xe, Y_SPLIT, G.zmid(Y_SPLIT, xe)), (0, 1, 0), (1, 0, 0), (0, 0, 1), "mid")
    cut += winglet_keys(panel=True)

    # 7. glued wing root: three flat keys, slits to the underside
    for x in ROOT_KEYS_X:
        assert G.surf(Y_W, x, 1) - G.surf(Y_W, x, -1) > KEY["t"] + 6.0, x
        cut += key_slot((x, Y_W, G.zmid(Y_W, x)), (0, 1, 0), (1, 0, 0), (0, 0, 1), "mid")

    body = cut_all(raw, cut).clean()
    inner = body.intersect(box(-50, 500, 0, Y_SPLIT, -80, 80))
    outer = body.intersect(box(-50, 500, Y_SPLIT, 400, -80, 120))
    stw = [G.A_SPLIT + G.ARC / 2 * k / 4 for k in range(5)] + [G.F + G.ARC + G.WL_L * k / 5 for k in range(1, 6)]
    winglet = cut_all(loft(stw), winglet_keys()).clean()
    print("ribs: %d" % n_ribs)
    return inner, outer, winglet


# ---------------------------------------------------------------- PLA / TPU hardware
def build_deck():
    d = box(DECK["x0"], DECK["x1"], -17.7, 17.7, L["zd"], L["zd"] + DECK["t"])
    cx = O4["x0"] + O4["l"] / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = d.cut(cyl((cx + sx * M2_PATTERN / 2, sy * M2_PATTERN / 2, -60), (cx + sx * M2_PATTERN / 2, sy * M2_PATTERN / 2, 60), 1.1))
    d = d.cut(box(cx - 7, cx + 7, -7, 7, -60, 60))                 # cable / heat window above the O4
    for sy in (-1, 1):                                               # battery strap slots
        y0, y1 = sorted((sy * 13.0, sy * 15.6))
        d = d.cut(box(80, 96, y0, y1, -60, 60))
    return d


def build_fc_plate():
    cx = FC["x0"] + FC["l"] / 2
    z0 = max(G.surf(y, x, -1, SKIN) for x in (cx - 17, cx, cx + 17) for y in (0, 15.6)) + 0.3   # flat plate on a curved floor
    top = z0 + 5.0 + 14.0
    ceil = min(G.surf(y, x, 1, HATCH_T) for x in (FC["x0"], FC["x0"] + FC["l"]) for y in (0, FC["w"] / 2))
    assert top < ceil - 0.5
    p = box(cx - 17, cx + 17, -15.6, 15.6, z0, z0 + 1.2)
    p = p.cut(box(cx - 8, cx + 8, -8, 8, -60, 60))
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (cx + sx * sum(FC_PATTERNS) / 4, sy * sum(FC_PATTERNS) / 4)
            p = p.fuse(cyl((c[0], c[1], z0), (c[0], c[1], z0 + 5.0), 2.8))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for pat in FC_PATTERNS:                    # short slot: 25.5 mm (Wing Mini) to 26 mm (BetaFPV AIO)
                c = (cx + sx * pat / 2, sy * pat / 2)
                p = p.cut(cyl((c[0], c[1], z0 - 1), (c[0], c[1], z0 + 6), 0.85))
    return p.clean()


def build_motor_mount():
    x1, r, zc = POD["x1"], POD["r"], POD["z"]
    notch = box(x1 - 20, x1 + 20, -3.6, 3.6, zc + r - 4.0, zc + r + 5)
    cap = cyl((x1, 0, zc), (x1 + 5, 0, zc), r).fuse(box(x1 - 13, x1, -5.5, 5.5, zc - 5.5, zc + 5.5)).cut(notch)
    plate_ = cyl((x1 + 5, 0, zc), (x1 + 9, 0, zc), r).cut(notch)
    plate_ = plate_.cut(cyl((x1 + 4, 0, zc), (x1 + 10, 0, zc), 3.2))
    for sy in (-1, 1):
        cap = cap.cut(cyl((x1 - 1, sy * 11.4, zc), (x1 + 6, sy * 11.4, zc), 0.8))
        plate_ = plate_.cut(cyl((x1 + 4, sy * 11.4, zc), (x1 + 10, sy * 11.4, zc), 1.15))
    for sy in (-1, 1):
        for sz in (-1, 1):                       # motor bolt slots covering 9x9 .. 12x12 mm (M2)
            a, b = (sy * 4.5, zc + sz * 4.5), (sy * 6.0, zc + sz * 6.0)
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            slot = fuse_all([cyl((x1 + 4, q[0], q[1]), (x1 + 10, q[0], q[1]), 1.1) for q in (a, b, m)])
            head = fuse_all([cyl((x1 + 4, q[0], q[1]), (x1 + 6.8, q[0], q[1]), 2.1) for q in (a, b, m)])
            plate_ = plate_.cut(slot).cut(head)
    return cap.clean(), plate_.clean()


def horn_back_extent():
    hx, st, b = G.hinge_x(HORN_Y), HORN_STEM, HORN_BACK
    x0, x1 = hx + st["u0"] - b["margin"], hx + st["u1"] + b["margin"]
    zflat = min(G.surf(HORN_Y, x0 + (x1 - x0) * i / 8, -1) for i in range(9)) - b["t"]
    return x0, x1, zflat


def build_horn():
    """through-the-surface control horn (right elevon): 2 mm arm in the x-z plane with four pushrod holes
    above the hinge line, a foot that follows the top skin, a one-sided pad (printable flat, no supports)
    and a stem that goes through the elevon into the backplate."""
    hx, y, st = G.hinge_x(HORN_Y), HORN_Y, HORN_STEM

    def top(u):
        return G.surf(y, hx + u, 1)
    zr = top(10.0)
    zb = horn_back_extent()[2] - 1.0                  # stem sticks out 1 mm below the backplate: trim flush
    front = [(hx + u, top(u)) for u in (2.0, 4.0, 6.0, st["u0"])]
    back = [(hx + u, top(u)) for u in (st["u1"], 17.0)]
    pts = front + [(hx + st["u0"], zb), (hx + st["u1"], zb)] + back + \
        [(hx + 17.0, zr + 3.0), (hx + 4.0, zr + 19.0), (hx - 3.5, zr + 19.0), (hx - 3.5, zr + 5.0), (hx + 2.0, top(2.0) + 1.5)]
    arm = cq.Workplane("XZ").polyline(pts).close().extrude(st["t"] / 2, both=True).val().translate(Vector(0, y, 0))
    foot = [(hx + u, top(u)) for u in (2.0, 5.0, 8.0, 11.0, 14.0, 17.0)]
    pad = cq.Workplane("XZ").polyline(foot + [(x, z + 1.2) for x, z in reversed(foot)]).close().extrude(-4.0).val()
    horn = arm.fuse(pad.translate(Vector(0, y + st["t"] / 2, 0)))
    for hz in (7.0, 10.0, 13.0, 16.0):
        horn = horn.cut(cyl((hx, y - 5, zr + hz), (hx, y + 5, zr + hz), 0.8))
    return horn.clean()


def build_horn_backplate():
    """flat-bottomed backplate under the elevon; its top follows the bottom skin, the stem passes the slot."""
    hx, y, st, b = G.hinge_x(HORN_Y), HORN_Y, HORN_STEM, HORN_BACK
    x0, x1, zflat = horn_back_extent()
    xs = [x0 + (x1 - x0) * i / 8 for i in range(9)]
    prof = [(x0, zflat), (x1, zflat)] + [(x, G.surf(y, x, -1)) for x in reversed(xs)]
    plate_ = cq.Workplane("XZ").polyline(prof).close().extrude(b["w"] / 2, both=True).val().translate(Vector(0, y, 0))
    slot = box(hx + st["u0"] - 0.15, hx + st["u1"] + 0.15, y - st["t"] / 2 - 0.1, y + st["t"] / 2 + 0.1, zflat - 1, zflat + 10)
    return plate_.cut(slot).clean()


def build_key():
    k = cq.Workplane("XY").box(KEY["t"], KEY["l"], KEY["w"]).edges("|X").chamfer(1.2).val()
    x = SPLIT_KEYS_X[0]
    return k.translate(Vector(x, Y_SPLIT, G.zmid(Y_SPLIT, x)))


def build_hinge_link():
    """TPU hinge link in place at the first hinge position, plus a flat copy for printing."""
    p0, p1, h, nv, w = hinge_frame()
    s = HINGE_S[0] + 7 + (HINGE_LINK["w"] + 0.6) / 2
    c = p0 + h * s - w * (TOP_SKIN + 0.15 + HINGE_LINK["t"] / 2)
    placed = cq.Workplane(cq.Plane(origin=c, xDir=h, normal=w)).rect(HINGE_LINK["w"], HINGE_LINK["l"]).extrude(HINGE_LINK["t"] / 2, both=True).val()
    return placed, box(0, HINGE_LINK["w"], 0, HINGE_LINK["l"], 0, HINGE_LINK["t"])


# ---------------------------------------------------------------- checks + export
def vase_check(ps, name, step=2.0):
    """slice the print-oriented part and count closed loops per layer: vase mode needs exactly one."""
    bb = ps.BoundingBox()
    bad, n, z = [], 0, 0.85
    while z < bb.zmax - 0.3:
        sec = Face.makePlane(900, 900, Vector(0, 0, z), Vector(0, 0, 1)).intersect(ps)
        loops = sum(1 + len(f.innerWires()) for f in sec.Faces())
        n += 1
        if loops != 1:
            bad.append((round(z, 1), loops))
        z += step
    print("vase check %-18s %3d layers sampled, %d not single-loop %s" % (name, n, len(bad), bad[:10]))
    return bad


def export_stl(shape, path, lin=0.015, ang=0.1):
    """binary STL with an ABSOLUTE chord tolerance. (CadQuery's own STL export meshes with a tolerance relative to
    the face size, which on a 200 mm wing skin is several tenths of a millimetre - more than the skin over a rib.)"""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.StlAPI import StlAPI_Writer
    BRepTools.Clean_s(shape.wrapped)
    BRepMesh_IncrementalMesh(shape.wrapped, lin, False, ang, True)
    w = StlAPI_Writer()
    w.ASCIIMode = False
    assert w.Write(shape.wrapped, path)


def to_print(shape, rot=None):
    s = shape
    for axis, deg in rot or []:
        s = s.rotate(Vector(0, 0, 0), Vector(*axis), deg)
    bb = s.BoundingBox()
    return s.translate(Vector(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def footprint_fits(s):
    best = None
    for deg in range(0, 91, 5):
        bb = s.rotate(Vector(0, 0, 0), Vector(0, 0, 1), deg).BoundingBox()
        m = max(bb.xlen, bb.ylen)
        if best is None or m < best[0]:
            best = (m, deg)
    return best


def main():
    os.makedirs(os.path.join(OUT, "step"), exist_ok=True)
    print("layout:", {k: round(v, 2) for k, v in L.items()})
    if os.environ.get("AW_ONLY") == "wing":             # quick loop: build the wing only and run the vase check
        inner, outer, winglet = build_wing()
        for nm, sh in (("inner", inner), ("outer", outer)):
            cq.exporters.export(cq.Workplane(obj=sh), os.path.join(OUT, "wing_%s_test.step" % nm))
            vase_check(to_print(sh, [((1, 0, 0), 90)]), nm, step=1.0)
        return
    reuse = os.environ.get("AW_REUSE", "")              # "core": reuse the centre body; "all": only re-export

    def old(n):
        return cq.importers.importStep(os.path.join(OUT, "step", n + ".step")).val()
    if reuse in ("core", "all"):
        nose, centre, hatch = old("01_nose_PLA"), (old("02a_centre_front_LW-PLA"), old("02b_centre_rear_LW-PLA")), old("06_hatch_LW-PLA")
    else:
        nose, centre, hatch = build_core()
    if reuse == "all":
        inner, outer, winglet = (old(n + "_R_" + VASE) for n in ("03_wing_inner", "04_wing_outer", "05_winglet"))
    else:
        inner, outer, winglet = build_wing()
    skid = build_skid()
    deck, fcp = build_deck(), build_fc_plate()
    cap, mplate = build_motor_mount()
    horn, key, back, lid = build_horn(), build_key(), build_horn_backplate(), build_servo_lid()
    link, link_flat = build_hinge_link()
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    ph = math.degrees(G.spine(G.A_SPLIT)[2])
    # The A1 moves its bed along Y, so tall thin parts are turned with their long, stiff direction along Y.
    # name: (shape, material, colour, print rotation [or a ready print-oriented solid], explode vector)
    parts = {
        "01_nose": (nose, "PLA", GREY, [(Y, -90)], (-45, 0, 0)),
        "02a_centre_front": (centre[0], "LW-PLA", WHITE, [(Y, -90)], (0, 0, 0)),
        "02b_centre_rear": (centre[1], "LW-PLA", WHITE, [(Y, -90)], (30, 0, 0)),
        "03_wing_inner_R": (inner, VASE, WHITE, [(X, 90), (Z, 65)], (0, 60, 0)),
        "03_wing_inner_L": (mirror_y(inner), VASE, WHITE, [(X, -90), (Z, 65)], (0, -60, 0)),
        "04_wing_outer_R": (outer, VASE, WHITE, [(X, 90), (Z, 90)], (0, 110, 0)),
        "04_wing_outer_L": (mirror_y(outer), VASE, WHITE, [(X, -90), (Z, 90)], (0, -110, 0)),
        "05_winglet_R": (winglet, VASE, GOLD, [(X, 90 - ph), (Z, 90)], (0, 155, 25)),
        "05_winglet_L": (mirror_y(winglet), VASE, GOLD, [(X, -(90 - ph)), (Z, 90)], (0, -155, 25)),
        "06_hatch": (hatch, "LW-PLA", GREY, [(X, 90), (Z, 90)], (0, 0, 55)),
        "07_battery_deck": (deck, "PLA", GOLD, [], (0, 0, 95)),
        "08_fc_plate": (fcp, "PLA", GOLD, [], (0, 0, 75)),
        "09_motor_cap": (cap, "PLA", GOLD, [(Y, 90)], (60, 0, 0)),
        "10_motor_plate": (mplate, "PLA", GREY, [(Y, 90)], (85, 0, 0)),
        "11_horn_R": (horn, "PLA", BLACK, [(X, 90)], (20, 60, 35)),
        "11_horn_L": (mirror_y(horn), "PLA", BLACK, [(X, -90)], (20, -60, 35)),
        "11_horn_backplate_x2": (back, "PLA", BLACK, [], (20, 60, -35)),
        "11_horn_backplate_L": (mirror_y(back), "PLA", BLACK, [], (20, -60, -35), "display"),
        "15_servo_lid_R": (lid, "PLA", GREY, [], (0, 0, 40)),
        "15_servo_lid_L": (mirror_y(lid), "PLA", GREY, [], (0, 0, 40)),
        "12_joint_key_x21": (key, "PLA", BLACK, [(Y, 90)], (0, 85, 0)),
        "13_belly_skid": (skid, "PLA", RED, [(X, 90), (Z, 90)], (0, 0, -45)),
        "14_hinge_link_x12": (link, "TPU", BLACK, link_flat, (0, 60, 30)),
    }
    asm = cq.Assembly(name="AngelWing_Seraph_600")
    report, tess = [], []
    for name, spec in parts.items():
        shape, mat, col, rot, ex = spec[:5]
        assert shape.isValid(), name
        if len(spec) > 5:                               # display-only copy (mirror of a symmetric part): viewer only
            vs, tris = shape.tessellate(0.12, 0.25)
            tess.append(dict(name=name, material=mat, color=list(col), explode=list(ex),
                             pos=[round(v, 2) for p in vs for v in (p.x, p.y, p.z)], idx=[i for t in tris for i in t]))
            continue
        fname = "%s_%s" % (name, mat)
        os.makedirs(os.path.join(OUT, "stl", mat), exist_ok=True)
        cq.exporters.export(cq.Workplane(obj=shape), os.path.join(OUT, "step", fname + ".step"))
        ps = to_print(shape, rot) if isinstance(rot, list) else rot
        export_stl(ps, os.path.join(OUT, "stl", mat, fname + ".stl"))
        asm.add(shape, name=name, color=cq.Color(*col))
        bb, c = ps.BoundingBox(), shape.Center()
        fit = footprint_fits(ps)
        vase_bad = len(vase_check(ps, name)) if mat == VASE and not name.endswith("_L") and reuse != "all" else None
        report.append(dict(name=name, material=mat, volume_cm3=round(shape.Volume() / 1000, 2), area_cm2=round(shape.Area() / 100, 1),
                           cx=round(c.x, 1), cy=round(c.y, 1), cz=round(c.z, 1), print_h=round(bb.zlen, 1),
                           print_x=round(bb.xlen, 1), print_y=round(bb.ylen, 1), bed_square=round(fit[0], 1), bed_rot=fit[1], vase_bad=vase_bad))
        vs, tris = shape.tessellate(0.12, 0.25)
        tess.append(dict(name=name, material=mat, color=list(col), explode=list(ex),
                         pos=[round(v, 2) for p in vs for v in (p.x, p.y, p.z)], idx=[i for t in tris for i in t]))
        print("%-18s %-11s vol %7.2f cm3  area %7.1f cm2  print %5.1f x %5.1f x %5.1f  bed %5.1f @%d" % (
            name, mat, shape.Volume() / 1000, shape.Area() / 100, bb.xlen, bb.ylen, bb.zlen, fit[0], fit[1]))
    asm.save(os.path.join(OUT, "step", "AngelWing_assembly.step"))
    geo = dict(span=G.SPAN, area_dm2=round(G.AREA / 1e4, 2), mac=round(G.MAC, 1), x_np=round(G.X_NP, 1), x_cg=round(G.X_CG, 1),
               layout={k: round(v, 2) for k, v in L.items()})
    with open(os.path.join(OUT, "parts.json"), "w") as f:
        json.dump(dict(geo=geo, report=report, parts=tess), f, separators=(",", ":"))
    print("geo:", geo)


if __name__ == "__main__":
    main()
