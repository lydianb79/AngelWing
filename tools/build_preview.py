#!/usr/bin/env python3
"""AngelWing - parametric concept variants + 3D preview generator.

Coordinates (mm): x = aft from nose, y = right, z = up.
'a' is the arc length along the wing spine from the centreline (so curved
winglets / gull panels are handled by the same loft).
Run:  python3 tools/build_preview.py   ->  preview/index.html
"""
import json
import math
import os
from math import sin, cos, exp, hypot, pi, radians, sqrt

SPAN = 600.0
PROP_D = 102.0          # 4 inch prop for a 1404 motor
DA = 0.25               # spine integration step

WHITE = [0.94, 0.95, 0.96]
DARK = [0.10, 0.11, 0.13]
C_BAT = [0.95, 0.76, 0.22]
C_O4 = [0.25, 0.55, 0.98]
C_FC = [0.25, 0.80, 0.45]
C_SERVO = [0.90, 0.35, 0.75]
C_WIRE = [0.98, 0.90, 0.35]
C_SPAR = [0.62, 0.72, 0.76]

# hardware envelopes (L x W x H)
BATTERY = (60, 26, 20)      # 3S 750 mAh
O4LITE = (30, 30, 8)        # DJI O4 Air Unit (lite)
FCBOX = (37, 26, 14)        # SpeedyBee F405 Wing Mini stack
SERVO = (20, 21, 8.5)       # 3.7-4.3 g servo lying flat
GEAR_MASS = 130             # g, everything that is not printed


def g(a, w):
    return exp(-(a / w) ** 2)


def lerp(a, b, t):
    return a + (b - a) * t


def yt(x, t):
    return 5 * t * (0.2969 * sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)


def yc(x):  # reflexed camber line (placeholder for the final airfoil)
    return 0.14 * x * (1 - x) * (0.78 - x)


# ---------------------------------------------------------------- mesh helpers
class Mesh:
    def __init__(self, name, group, color, alpha=1.0):
        self.name, self.group, self.color, self.alpha = name, group, color, alpha
        self.pos, self.idx = [], []

    def v(self, p):
        self.pos.extend(p)
        return len(self.pos) // 3 - 1

    def quad(self, a, b, c, d):
        self.idx.extend([a, b, c, a, c, d])

    def box(self, c, size):
        cx, cy, cz = c
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        faces = [
            [(-1, -1, -1), (-1, 1, -1), (-1, 1, 1), (-1, -1, 1)], [(1, -1, -1), (1, -1, 1), (1, 1, 1), (1, 1, -1)],
            [(-1, -1, -1), (-1, -1, 1), (1, -1, 1), (1, -1, -1)], [(-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)],
            [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1)], [(-1, -1, 1), (-1, 1, 1), (1, 1, 1), (1, -1, 1)],
        ]
        for f in faces:
            self.quad(*[self.v((cx + s[0] * hx, cy + s[1] * hy, cz + s[2] * hz)) for s in f])
        return self

    def cyl(self, p0, p1, r0, r1=None, n=24, caps=True):
        r1 = r0 if r1 is None else r1
        ax = [p1[i] - p0[i] for i in range(3)]
        ln = sqrt(sum(a * a for a in ax))
        ax = [a / ln for a in ax]
        ref = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
        u = [ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2], ax[0] * ref[1] - ax[1] * ref[0]]
        ul = sqrt(sum(a * a for a in u))
        u = [a / ul for a in u]
        w = [ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0]]

        def ring(p, r):
            return [self.v([p[i] + r * (cos(2 * pi * k / n) * u[i] + sin(2 * pi * k / n) * w[i]) for i in range(3)])
                    for k in range(n)]
        a, b = ring(p0, r0), ring(p1, r1)
        for k in range(n):
            self.quad(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])
        if caps:
            for p, r in ((p0, r0), (p1, r1)):
                rg = ring(p, r)
                ci = self.v(p)
                for k in range(n):
                    self.idx.extend([ci, rg[k], rg[(k + 1) % n]])
        return self

    def revolve_x(self, prof, zc, n=32):
        """prof: list of (x, ry, rz) - elliptical sections along x."""
        rings = [[self.v((x, ry * cos(2 * pi * k / n), zc + rz * sin(2 * pi * k / n))) for k in range(n)]
                 for x, ry, rz in prof]
        for a, b in zip(rings, rings[1:]):
            for k in range(n):
                self.quad(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])
        return self

    def fin(self, y, zb, xr0, xr1, xt0, xt1, h, thick=3.0, n=6):
        """thin vertical fin; h < 0 points down."""
        prof = [0, .03, .1, .25, .45, .7, .9, 1]
        rings = []
        for k in range(n + 1):
            u = k / n
            x0, x1, t = lerp(xr0, xt0, u), lerp(xr1, xt1, u), thick * (1 - 0.5 * u) / 2
            up = [(x0 + p * (x1 - x0), y + t * 2 * sqrt(p * (1 - p)), zb + h * u) for p in prof]
            lo = [(x0 + p * (x1 - x0), y - t * 2 * sqrt(p * (1 - p)), zb + h * u) for p in reversed(prof[1:-1])]
            rings.append([self.v(p) for p in up + lo])
        m = len(rings[0])
        for a, b in zip(rings, rings[1:]):
            for k in range(m):
                self.quad(a[k], a[(k + 1) % m], b[(k + 1) % m], b[k])
        ci = self.v((lerp(xt0, xt1, .5), y, zb + h))
        for k in range(m):
            self.idx.extend([ci, rings[-1][k], rings[-1][(k + 1) % m]])
        return self

    def out(self):
        return {"name": self.name, "group": self.group, "color": self.color, "alpha": self.alpha,
                "pos": [round(p, 2) for p in self.pos], "idx": self.idx}


# ---------------------------------------------------------------- variant base
NF, NR = 24, 5      # chordwise points ahead of / behind the hinge line


class Variant:
    name = tagline = character = assembly = ""
    accent = [0.96, 0.62, 0.14]
    ratings = {}
    sm = 0.08                   # static margin
    washout = 2.5               # deg
    elevon = (75.0, 255.0)      # spanwise extent (a)
    hinge = (0.76, 0.76)        # hinge chord fraction at the two elevon ends (hinge line is straight)
    hatch = True
    winglet_from = None
    round_tip = 0.0
    motor = (277.0, 3.0)        # firewall x, z
    pod_len = 72.0
    cg_a = 60.0
    spars = []                  # (a0, frac0, a1, frac1, radius)
    cross = None                # (x, half length, radius) straight tube through the centre
    extra_stations = []

    def __init__(self):
        self.F = 300.0
        if abs(self._yend(300.0) - SPAN / 2) > 0.05:
            lo, hi = 60.0, 300.0
            for _ in range(50):
                mid = (lo + hi) / 2
                if self._yend(mid) > SPAN / 2:
                    hi = mid
                else:
                    lo = mid
            self.F = (lo + hi) / 2
        self.pts = self.cant_pts(self.F)
        self.SMAX = self.pts[-1][0]
        self.tab = self._integrate(self.pts)
        self.setup()
        self.area, self.mac, self.x_np = self.aero()
        self.x_cg = self.x_np - self.sm * self.mac

    # -- to override
    def cant_pts(self, F):
        return [(0, 0), (300.0, 0)]

    def setup(self):
        pass

    def le0(self, a):
        raise NotImplementedError

    def te0(self, a):
        raise NotImplementedError

    def tc(self, a):
        return 0.09

    def twist(self, a):
        return radians(self.washout) * a / self.SMAX

    def bay_z(self, x):
        return self.at(0, x, 0.5)[2]

    def bay(self):
        return []

    def extras(self):
        return []

    # -- spine
    @staticmethod
    def _phi(pts, a):
        for (a0, p0), (a1, p1) in zip(pts, pts[1:]):
            if a <= a1:
                return radians(lerp(p0, p1, (a - a0) / (a1 - a0)))
        return radians(pts[-1][1])

    def _integrate(self, pts):
        n = int(round(pts[-1][0] / DA))
        tab, y, z = [(0.0, 0.0, self._phi(pts, 0))], 0.0, 0.0
        for k in range(n):
            ph = self._phi(pts, (k + 0.5) * DA)
            y += cos(ph) * DA
            z += sin(ph) * DA
            tab.append((y, z, self._phi(pts, (k + 1) * DA)))
        return tab

    def _yend(self, F):
        return self._integrate(self.cant_pts(F))[-1][0]

    def spine(self, a):
        f = min(max(a / DA, 0), len(self.tab) - 1.000001)
        i = int(f)
        t = f - i
        (y0, z0, p0), (y1, z1, p1) = self.tab[i], self.tab[i + 1]
        ph = lerp(p0, p1, t)
        return (lerp(y0, y1, t), lerp(z0, z1, t)), (-sin(ph), cos(ph)), ph

    # -- planform
    def _tipk(self, a):
        if self.round_tip and a > self.SMAX - self.round_tip:
            u = (a - (self.SMAX - self.round_tip)) / self.round_tip
            return sqrt(1 - (0.97 * u) ** 2)
        return 1.0

    def le(self, a):
        l, t, k = self.le0(a), self.te0(a), self._tipk(a)
        return l + 0.5 * (t - l) * (1 - k)

    def te(self, a):
        l, t, k = self.le0(a), self.te0(a), self._tipk(a)
        return t - 0.5 * (t - l) * (1 - k)

    def chord(self, a):
        return self.te(a) - self.le(a)

    def hinge_x(self, a):
        a0, a1 = self.elevon
        x0 = self.le(a0) + self.hinge[0] * self.chord(a0)
        x1 = self.le(a1) + self.hinge[1] * self.chord(a1)
        return lerp(x0, x1, (a - a0) / (a1 - a0))

    def hinge_frac(self, a):
        a = min(max(a, self.elevon[0]), self.elevon[1])
        return (self.hinge_x(a) - self.le(a)) / self.chord(a)

    def fracs(self, a):
        h = self.hinge_frac(a)
        return [h * (1 - cos(pi * k / (2 * NF))) for k in range(NF + 1)] + [h + (1 - h) * k / NR for k in range(1, NR + 1)]

    def local(self, a, xc, side):
        """section point (x, z_local) incl. twist"""
        c, w = self.chord(a), self.twist(a)
        z = (yc(xc) + side * yt(xc, self.tc(a))) * c
        dx = xc * c - 0.25 * c
        return self.le(a) + 0.25 * c + dx * cos(w) - z * sin(w), z * cos(w) + dx * sin(w)

    def at(self, a, x, f=0.5, off=0.0, side=1):
        """world point at station a, absolute x; f = 0 lower skin .. 1 upper skin; off = along section normal."""
        xc = min(max((x - self.le(a)) / self.chord(a), 0.0), 1.0)
        zl = lerp(self.local(a, xc, -1)[1], self.local(a, xc, 1)[1], f) + off
        (py, pz), (ny, nz), _ = self.spine(a)
        return (x, side * (py + zl * ny), pz + zl * nz)

    def stations(self):
        s, a = set(), 0.0
        while a < self.SMAX:
            s.add(round(a, 3))
            curved = abs(self._phi(self.pts, a + 5) - self._phi(self.pts, a)) > 1e-4
            a += 2.5 if curved or (self.round_tip and a >= self.SMAX - self.round_tip) else 5.0
        s.update([round(self.SMAX, 3), 25.0] + [round(v, 3) for v in self.elevon] + [round(p[0], 3) for p in self.pts])
        s.update(round(v, 3) for v in self.extra_stations)
        if self.winglet_from:
            s.add(round(self.winglet_from, 3))
        s = sorted(v for v in s if 0 <= v <= self.SMAX)
        return [-v for v in reversed(s[1:])] + s

    def section(self, s):
        a, sg = abs(s), (1 if s >= 0 else -1)
        fr = self.fracs(a)
        (py, pz), (ny, nz), _ = self.spine(a)
        loop = [(x, 1) for x in reversed(fr)] + [(x, -1) for x in fr[1:]]
        pts = []
        for xc, side in loop:
            x, z = self.local(a, xc, side)
            pts.append((x, sg * (py + z * ny), pz + z * nz))
        return pts, fr

    def aero(self):
        n = 800
        S = c2 = cx = 0.0
        for k in range(n):
            a = (k + 0.5) * self.SMAX / n
            ph = self.spine(a)[2]
            if abs(ph) > radians(45):
                continue
            c, dy = self.chord(a), cos(ph)
            S += c * dy
            c2 += c * c * dy
            cx += c * (self.le(a) + 0.25 * c) * dy
        return 2 * S * self.SMAX / n, c2 / S, cx / S


# ---------------------------------------------------------------- skin + parts
def build_skin(v):
    st = v.stations()
    secs = [v.section(s) for s in st]
    grid = [p for p, _ in secs]
    nloop = len(grid[0])
    meshes = {
        "wing": Mesh("Wing (LW-PLA)", "skin", WHITE),
        "elevon": Mesh("Elevons", "skin", v.accent),
        "winglet": Mesh("Winglets", "skin", v.accent),
        "hatch": Mesh("Hatch", "skin", [0.78, 0.81, 0.85]),
        "vent": Mesh("Cooling vents", "skin", [0.05, 0.06, 0.07]),
    }
    maps = {k: {} for k in meshes}

    def vid(key, i, j):
        m = maps[key]
        if (i, j) not in m:
            m[(i, j)] = meshes[key].v(grid[i][j])
        return m[(i, j)]

    nu = NF + NR
    for i in range(len(st) - 1):
        sm = abs((st[i] + st[i + 1]) / 2)
        fr = secs[i][1]
        for j in range(nloop - 1):
            upper = j < nu
            k = (nu - 1 - j) if upper else (j - nu)          # chordwise cell index from the LE
            xc = (fr[k] + fr[k + 1]) / 2
            if v.winglet_from and sm > v.winglet_from:
                key = "winglet"
            elif v.elevon[0] < sm < v.elevon[1] and k >= NF:
                key = "elevon"
            elif v.hatch and upper and sm < 25 and 0.12 < xc < 0.60:
                key = "hatch"
            elif v.hatch and upper and 5 < sm < 15 and 0.05 < xc < 0.10:
                key = "vent"
            elif v.hatch and upper and 15 < sm < 25 and 0.66 < xc < 0.74:
                key = "vent"
            else:
                key = "wing"
            meshes[key].quad(vid(key, i, j), vid(key, i + 1, j), vid(key, i + 1, j + 1), vid(key, i, j + 1))
    capm = meshes["winglet" if v.winglet_from else "wing"]
    for i in (0, len(st) - 1):
        loop = grid[i]
        ci = capm.v([sum(p[k] for p in loop) / len(loop) for k in range(3)])
        ids = [capm.v(p) for p in loop]
        for j in range(len(ids) - 1):
            capm.idx.extend([ci, ids[j], ids[j + 1]])
    return [m for m in meshes.values() if m.idx]


def build_parts(v):
    out = []
    mx, mz = v.motor
    if v.pod_len:
        pod = Mesh("Motor pod", "skin", WHITE)
        n = 14
        prof = [(mx - v.pod_len, 0.01, 0.01)]
        for u in range(1, n + 1):
            r = 11.5 * sin(pi / 2 * u / n) ** 0.7
            prof.append((mx - v.pod_len + 0.75 * v.pod_len * u / n, r, r))
        prof.append((mx, 11.5, 11.5))
        out.append(pod.revolve_x(prof, mz))
    out.append(Mesh("Motor mount (PLA)", "ext", v.accent).cyl((mx, 0, mz), (mx + 3, 0, mz), 11.5))
    mot = Mesh("Motor 1404", "ext", DARK)
    mot.cyl((mx + 3, 0, mz), (mx + 17, 0, mz), 9.3)
    mot.cyl((mx + 17, 0, mz), (mx + 24, 0, mz), 3.2, 2.0)
    out.append(mot)
    out.append(Mesh("Prop 4in", "ext", [0.25, 0.27, 0.30]).box((mx + 19.5, 0, mz), (1.4, 9, PROP_D)))
    out.append(Mesh("Prop disc", "prop", [0.75, 0.85, 1.0], 0.13).cyl((mx + 19.2, 0, mz), (mx + 19.8, 0, mz), PROP_D / 2, n=64))
    cam = Mesh("O4 camera", "ext", DARK)
    zn = v.bay_z(8) + 1
    cam.cyl((-3, 0, zn), (9, 0, zn), 5.6)
    cam.cyl((-4.2, 0, zn), (-3, 0, zn), 4.0)
    out.append(cam)
    cg = Mesh("CG mark", "ext", [0.92, 0.12, 0.14])
    for sg in (-1, 1):
        cg.cyl(v.at(v.cg_a, v.x_cg, 0, -0.7, sg), v.at(v.cg_a, v.x_cg, 1, 0.7, sg), 3.4)
    out.append(cg)
    # servos, horns, pushrods, wires
    a0, a1 = v.elevon
    a_s = a0 + 0.35 * (a1 - a0)
    xs, xh = v.hinge_x(a_s) - 31, v.hinge_x(a_s) + 8
    link = Mesh("Horns + pushrods", "ext", [0.16, 0.17, 0.20])
    sv = Mesh("Servos (4 g class)", "int", C_SERVO)
    wires = Mesh("Wire channels", "int", C_WIRE)
    fcx = [b for b in v.bay() if b[0].startswith("Flight")][0][2][0]
    for sg in (-1, 1):
        link.box(v.at(a_s, xh, 1, 4, sg), (8, 1.6, 9))
        link.box(v.at(a_s, xs, 1, 3, sg), (4, 1.6, 7))
        link.cyl(v.at(a_s, xs, 1, 6, sg), v.at(a_s, xh, 1, 7.5, sg), 0.7, n=8)
        sv.box(v.at(a_s, xs, 0.5, 0, sg), SERVO)
        wires.cyl(v.at(a_s - 11, xs, 0.5, 0, sg), (fcx, sg * 15, v.bay_z(fcx)), 1.5, n=8)
    out += [link, sv, wires]
    for name, col, (x, y, dz), size in v.bay():
        out.append(Mesh(name, "int", col).box((x, y, v.bay_z(x) + dz), size))
    sp = Mesh("Carbon spars", "int", C_SPAR)
    for sa0, f0, sa1, f1, r in v.spars:
        for sg in (-1, 1):
            sp.cyl(v.at(sa0, v.le(sa0) + f0 * v.chord(sa0), 0.5, 0, sg), v.at(sa1, v.le(sa1) + f1 * v.chord(sa1), 0.5, 0, sg), r, n=12)
    if v.cross:
        x, half, r = v.cross
        z = v.at(half, x, 0.5)[2]
        sp.cyl((x, -half, z), (x, half, z), r, n=14)
    out.append(sp)
    return out + v.extras()


def std_bay(xb, xo, xf, o4_dz=4, o4_y=0):
    return [("Battery 3S 750 mAh", C_BAT, (xb, 0, -1), BATTERY),
            ("DJI O4 Lite air unit", C_O4, (xo, o4_y, o4_dz), O4LITE),
            ("Flight controller (F405 Wing Mini)", C_FC, (xf, 0, -1), FCBOX)]


# ---------------------------------------------------------------- the five concepts
class Seraph(Variant):
    name = "Seraph"
    tagline = "Blended crescent wing, raked winglets"
    accent = [0.96, 0.62, 0.14]
    character = "The all-rounder. Curved leading edge and raked winglets keep the tips flying at high angle of attack, so it carves tight and still cruises efficiently."
    assembly = "Centre body + 2 wing panels (printed standing on the root rib) + 2 plug-in winglets. Panels slide onto one swept Ø4 carbon rod each and lock with a single M3 screw."
    ratings = {"Speed": 4, "Agility": 4, "Efficiency": 4, "Crash tolerance": 3, "Print & build ease": 3}
    R, CANT, L = 28.0, 78.0, 50.0
    motor, pod_len = (277.0, 3.0), 75.0

    def cant_pts(self, F):
        arc = self.R * radians(self.CANT)
        return [(0, 0), (F, 0), (F + arc, self.CANT), (F + arc + self.L, self.CANT)]

    def setup(self):
        F = self.F
        self.elevon = (75.0, F - 6)
        self.winglet_from = F + self.R * radians(self.CANT) / 2
        self.spars = [(30, .30, F - 8, .30, 2.0), (20, .62, 70, .62, 1.5)]

    def le0(self, a):
        F = self.F
        if a <= F:
            return 62 + 0.5 * (hypot(a, 20) - 20) + 50 * (a / F) ** 3 - 62 * g(a, 45)
        return self.le0(F) + (0.5 * F / hypot(F, 20) + 150 / F) * (a - F)

    def te0(self, a):
        return 277 + 0.3 * (hypot(a, 30) - 30)

    def tc(self, a):
        if a <= self.F:
            return 0.085 + 0.04 * g(a, 38)
        return 0.085 - 0.015 * (a - self.F) / (self.SMAX - self.F)

    def twist(self, a):
        return radians(self.washout) * min(a, self.F) / self.F

    def bay(self):
        return std_bay(64, 113, 152)


class Arrow(Variant):
    name = "Arrow"
    tagline = "Straight-taper speed wing, pod fuselage, tip fins"
    accent = [0.90, 0.20, 0.18]
    character = "The racer. Thin straight-tapered wing with full-span elevons gives the highest roll rate and top speed; the pod keeps all electronics in one easy-to-reach tube."
    assembly = "Simplest build: fuselage pod + 2 straight wing panels + 2 PLA tip fins. Everything is straight, so both spars are plain Ø4 rods and the tip fins double as spar end-caps."
    ratings = {"Speed": 5, "Agility": 5, "Efficiency": 3, "Crash tolerance": 3, "Print & build ease": 5}
    washout = 3.0
    elevon, hinge = (55.0, 285.0), (0.76, 0.72)
    hatch = False
    motor, pod_len = (258.0, 5.0), 0
    cg_a = 55.0
    spars = [(22, .30, 285, .32, 2.0), (22, .62, 80, .62, 1.5)]

    def le0(self, a):
        return 45 + 0.70 * (hypot(a, 15) - 15)

    def te0(self, a):
        return 255 + 0.27 * (hypot(a, 25) - 25)

    def tc(self, a):
        return 0.09 + 0.01 * g(a, 40)

    def bay_z(self, x):
        return 5.0

    def bay(self):
        return std_bay(68, 116, 157, o4_dz=3)

    def extras(self):
        pod = Mesh("Fuselage pod", "skin", WHITE)
        prof = []
        for k in range(41):
            x = 258.0 * k / 40
            if x < 70:
                s = max(1 - ((70 - x) / 70) ** 2, 0.0004) ** 0.5
                ry, rz = 19 * s, 17 * s
            elif x < 165:
                ry, rz = 19, 17
            else:
                t = 0.5 - 0.5 * cos(pi * (x - 165) / 93)
                ry, rz = lerp(19, 11.5, t), lerp(17, 11.5, t)
            prof.append((x, ry, rz))
        pod.revolve_x(prof, 5.0)
        fins = Mesh("Tip fins (PLA)", "skin", self.accent)
        for sg in (-1, 1):
            fins.fin(sg * 300, 0, 238, 334, 288, 338, 42)
            fins.fin(sg * 300, 0, 238, 334, 262, 326, -14)
        hatch = Mesh("Pod hatch", "skin", [0.78, 0.81, 0.85])
        hatch.revolve_x([(x, ry * 0.62, rz * 1.02) for x, ry, rz in prof if 40 <= x <= 175], 5.0)
        return [pod, hatch, fins]


class Swift(Variant):
    name = "Swift"
    tagline = "High-aspect crescent, drooped pointed tips, dorsal fin"
    accent = [0.10, 0.72, 0.68]
    character = "The cruiser. Slender swift-style wing with the lowest drag and longest flight time; smooth and locked-in rather than twitchy. Narrow tips need care at low speed."
    assembly = "Centre body + 2 long wing panels + slot-in dorsal fin. Fin tab drops through the hatch frame and is clamped by the motor mount screws."
    ratings = {"Speed": 3, "Agility": 3, "Efficiency": 5, "Crash tolerance": 2, "Print & build ease": 3}
    sm, washout = 0.07, 4.0
    hinge = (0.76, 0.70)
    motor, pod_len = (228.0, 3.0), 70.0

    def cant_pts(self, F):
        return [(0, 0), (F, 0), (F + 70, -24)]

    def setup(self):
        self.elevon = (60.0, self.F - 6)
        self.spars = [(28, .30, self.F - 6, .33, 2.0), (20, .62, 70, .62, 1.5)]

    def le0(self, a):
        return 50 + 0.25 * (hypot(a, 20) - 20) + 150 * (a / self.SMAX) ** 3.2 - 50 * g(a, 38)

    def te0(self, a):
        return 228 - 13 * (1 - g(a, 50)) + 0.10 * a + 60 * (a / self.SMAX) ** 3

    def tc(self, a):
        return 0.085 + 0.07 * g(a, 36)

    def bay(self):
        return std_bay(62, 110, 150)

    def extras(self):
        z = self.at(0, 190, 1)[2] - 3
        return [Mesh("Dorsal fin (PLA)", "skin", self.accent).fin(0, z, 150, 228, 203, 236, 52)]


class Gull(Variant):
    name = "Gull"
    tagline = "Gull-wing with drooped tip skids"
    accent = [0.58, 0.36, 0.95]
    character = "The showpiece. Inner panels rise, outer panels fall - the angel-wing silhouette. Pendulum-like stability in turns and the drooped tips act as landing skids."
    assembly = "Centre body + 2 inner + 2 outer panels. A keyed PLA gull-joiner sets the angle and links two short carbon rods per side; tip skids print in PLA/TPU and are replaceable. Most parts of the five."
    ratings = {"Speed": 3, "Agility": 4, "Efficiency": 3, "Crash tolerance": 3, "Print & build ease": 2}
    hinge = (0.75, 0.75)
    motor, pod_len = (262.0, 3.0), 72.0
    TIP_R, TIP_L = 22.0, 30.0

    def cant_pts(self, F):
        arc = self.TIP_R * radians(64)
        return [(0, 0), (30, 9), (105, 9), (140, -6), (F, -6), (F + arc, -70), (F + arc + self.TIP_L, -70)]

    def setup(self):
        F = self.F
        self.elevon = (146.0, F - 8)
        self.winglet_from = F + 3
        self.spars = [(25, .30, 112, .30, 2.0), (130, .30, F - 10, .31, 2.0), (20, .62, 70, .62, 1.5)]

    def le0(self, a):
        F = self.F
        if a <= F:
            return 58 + 0.45 * (hypot(a, 20) - 20) + 25 * (a / F) ** 3 - 58 * g(a, 42)
        return self.le0(F) + 1.3 * (a - F)

    def te0(self, a):
        return 262 + 0.2 * (hypot(a, 30) - 30)

    def tc(self, a):
        if a <= self.F:
            return 0.085 + 0.05 * g(a, 38)
        return 0.085 - 0.015 * (a - self.F) / (self.SMAX - self.F)

    def bay(self):
        return std_bay(66, 115, 155)

    def extras(self):
        j = Mesh("Gull joiner (PLA)", "int", self.accent)
        for sg in (-1, 1):
            j.box(self.at(121, self.le(121) + 0.30 * self.chord(121), 0.5, 0, sg), (14, 30, 7))
        return [j]


class Manta(Variant):
    name = "Manta"
    tagline = "Wide blended body, protected prop slot, twin fins"
    accent = [0.16, 0.50, 0.95]
    character = "The basher. Big area and low wing loading for slow, floaty acro; the prop spins inside a slot between the fins, so hand launches and rough landings are safe."
    assembly = "Whole airframe threads onto ONE straight Ø5 carbon tube: centre body + 2 outer panels. The two fins are the locking keys - their tabs pin panel to body, no glue on the joint."
    ratings = {"Speed": 3, "Agility": 4, "Efficiency": 3, "Crash tolerance": 5, "Print & build ease": 4}
    elevon, hinge = (62.0, 250.0), (0.78, 0.74)
    round_tip = 28.0
    motor, pod_len = (205.0, 2.0), 60.0
    cg_a = 80.0
    cross = (100.0, 205.0, 2.5)
    spars = [(62, .62, 98, .62, 1.5)]
    extra_stations = [55.0, 58.0]

    def le0(self, a):
        return 200 * (1 - sqrt(1 - (a / 330) ** 2)) + 0.2 * a

    def te0(self, a):
        base = 260 - 15 * (a / 300) ** 2
        if a <= 55:
            return 205.0
        return lerp(205.0, base, min((a - 55) / 3, 1.0))

    def tc(self, a):
        return 0.09 + 0.06 * g(a, 48)

    def bay(self):
        b = std_bay(50, 60, 123, o4_dz=0, o4_y=33)
        return b

    def extras(self):
        fins = Mesh("Fins (PLA)", "skin", self.accent)
        for sg in (-1, 1):
            fins.fin(sg * 60, self.at(60, 225, 1)[2] - 2, 186, 262, 228, 270, 46)
        return [fins]


def export(v, idx):
    meshes = [m.out() for m in build_skin(v) + build_parts(v)]
    area = v.area / 1e4
    auw = GEAR_MASS + 22 + 8.5 * area
    xs = [p for m in meshes for p in m["pos"][0::3]]
    specs = [
        ["Wingspan", "%.0f mm" % SPAN], ["Length", "%.0f mm" % (max(xs) - min(xs))],
        ["Wing area", "%.1f dm²" % area], ["Aspect ratio", "%.1f" % (SPAN ** 2 / v.area)],
        ["MAC", "%.0f mm" % v.mac], ["Est. flying weight", "≈ %.0f g" % (round(auw / 5) * 5)],
        ["Est. wing loading", "≈ %.0f g/dm²" % (auw / area)],
    ]
    print("%d %-7s F=%.1f area=%.2f mac=%.1f np=%.1f cg=%.1f centre t=%.1f tris=%d" % (
        idx, v.name, v.F, area, v.mac, v.x_np, v.x_cg, 2 * yt(0.3, v.tc(0)) * v.chord(0), sum(len(m["idx"]) for m in meshes) // 3))
    return {"name": v.name, "tagline": v.tagline, "accent": v.accent, "character": v.character, "assembly": v.assembly,
            "ratings": v.ratings, "specs": specs, "cg": "%.0f mm" % v.x_cg, "meshes": meshes}


def main():
    variants = [export(cls(), i + 1) for i, cls in enumerate([Seraph, Arrow, Swift, Gull, Manta])]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "viewer_template.html")) as f:
        html = f.read()
    html = html.replace("/*DATA*/null", json.dumps({"variants": variants}, separators=(",", ":"), ensure_ascii=False))
    os.makedirs(os.path.join(here, "..", "preview"), exist_ok=True)
    with open(os.path.join(here, "..", "preview", "concepts.html"), "w") as f:
        f.write(html)
    print("bytes=%d" % len(html))


if __name__ == "__main__":
    main()
