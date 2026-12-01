"""AngelWing Seraph - master geometry (pure python, no CAD kernel).

Coordinates (mm): x aft from the nose face, y right, z up.
'a' = arc length along the wing spine from the centreline.
"""
from math import sin, cos, exp, hypot, pi, radians, sqrt

SPAN = 600.0
WL_R, WL_CANT, WL_L = 28.0, radians(78.0), 50.0          # winglet blend radius / cant / straight length
F = SPAN / 2 - WL_R * sin(WL_CANT) - WL_L * cos(WL_CANT)   # end of the flat wing
ARC = WL_R * WL_CANT
SMAX = F + ARC + WL_L
A_SPLIT = F + ARC / 2            # panel / winglet joint (mid arc)
Y_ROOT = 60.0                    # centre / panel joint
X_NOSE = 70.0                    # nose / centre joint

NOSE, BLEND, XTE = 84.0, 94.0, 299.0
WASHOUT = radians(2.5)
TE_HALF = 0.45                   # half trailing-edge thickness (mm)
Y_WING = Y_ROOT + 3.2            # wing root face: two 1.6 mm PLA adaptor ribs sit between body and wing
HINGE = 0.76
ELEVON = (Y_WING, F - 6.0)       # elevon runs from the wing root to just before the winglet blend
STATIC_MARGIN = 0.08


def g(a, w):
    return exp(-(a / w) ** 2)


def le(a):
    a = abs(a)
    if a <= F:
        return NOSE + 0.5 * (hypot(a, 20) - 20) + 50 * (a / F) ** 3 - BLEND * g(a, 45)
    return le(F) + (0.5 * F / hypot(F, 20) + 150 / F) * (a - F)


def te(a):
    return XTE + 0.3 * (hypot(abs(a), 30) - 30)


def chord(a):
    return te(a) - le(a)


def tc(a):
    a = abs(a)
    if a <= F:
        return 0.085 + 0.055 * g(a, 38)
    return 0.085 - 0.015 * (a - F) / (SMAX - F)


def twist(a):
    return WASHOUT * min(abs(a), F) / F


def spine(a):
    """((y, z) origin, (ny, nz) section up-vector, cant angle) at arc length a >= 0."""
    if a <= F:
        return (a, 0.0), (0.0, 1.0), 0.0
    ph = min((a - F) / WL_R, WL_CANT)
    y, z = F + WL_R * sin(ph), WL_R * (1 - cos(ph))
    d = max(a - F - ARC, 0.0)
    return (y + d * cos(ph), z + d * sin(ph)), (-sin(ph), cos(ph)), ph


def yt(x, t, c):
    return 5 * t * (0.2969 * sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4) + TE_HALF / c * x


def yc(x):
    return 0.14 * x * (1 - x) * (0.78 - x)


def local(a, xc, side, off=0.0):
    """section point (x, z_local) at chord fraction xc; side +1 upper / -1 lower; off moves the surface inward."""
    a = abs(a)
    c, w = chord(a), twist(a)
    z = (yc(xc) + side * yt(xc, tc(a), c)) * c - side * off
    dx = xc * c - 0.25 * c
    return le(a) + 0.25 * c + dx * cos(w) - z * sin(w), z * cos(w) + dx * sin(w)


def world(a, xl, zl, sign=1):
    (py, pz), (ny, nz), _ = spine(abs(a))
    return (xl, sign * (py + zl * ny), pz + zl * nz)


def surf(a, x, side, off=0.0):
    """z of the upper(+1)/lower(-1) skin at spanwise y=a (flat wing) and absolute x; off = inward offset."""
    a = abs(a)
    xc = min(max((x - le(a)) / chord(a), 0.0), 1.0)
    for _ in range(3):                      # correct for twist
        xx, zz = local(a, xc, side, off)
        xc = min(max(xc + (x - xx) / chord(a), 0.0), 1.0)
    return local(a, xc, side, off)[1]


def zmid(a, x):
    return 0.5 * (surf(a, x, 1) + surf(a, x, -1))


def cosfr(n):
    return [(1 - cos(pi * k / n)) / 2 for k in range(n + 1)]


def section_pts(a, sign=1, n=28):
    """closed loop start: upper TE -> LE -> lower TE (3D points)."""
    fr = cosfr(n)
    loop = [(x, 1) for x in reversed(fr)] + [(x, -1) for x in fr[1:]]
    return [world(a, *local(a, xc, s), sign) for xc, s in loop]


def hinge_x(a):
    a0, a1 = ELEVON
    x0, x1 = le(a0) + HINGE * chord(a0), le(a1) + HINGE * chord(a1)
    return x0 + (x1 - x0) * (a - a0) / (a1 - a0)


def aero():
    n = 1000
    S = c2 = cx = 0.0
    for k in range(n):
        a = (k + 0.5) * SMAX / n
        ph = spine(a)[2]
        if ph > radians(45):
            continue
        c, dy = chord(a), cos(ph)
        S += c * dy
        c2 += c * c * dy
        cx += c * (le(a) + 0.25 * c) * dy
    return 2 * S * SMAX / n, c2 / S, cx / S


AREA, MAC, X_NP = aero()
X_CG = X_NP - STATIC_MARGIN * MAC

if __name__ == "__main__":
    print("F=%.2f ARC=%.2f SMAX=%.2f split=%.2f" % (F, ARC, SMAX, A_SPLIT))
    print("area=%.2f dm2 MAC=%.1f NP=%.1f CG=%.1f" % (AREA / 1e4, MAC, X_NP, X_CG))
    print("centre thickness %.1f, chord %.1f" % (surf(0, 80, 1) - surf(0, 80, -1), chord(0)))
    for y in (0, 60, 100, 150, 200):
        print("spar x=212 y=%3d: zl=%.2f zu=%.2f mid=%.2f" % (y, surf(y, 212, -1), surf(y, 212, 1), zmid(y, 212)))
    for y in (35, 60, 95):
        print("pin x=142 y=%3d: zl=%.2f zu=%.2f" % (y, surf(y, 142, -1), surf(y, 142, 1)))
