#!/usr/bin/env python3
"""Build preview/index.html (interactive assembly viewer) from out/parts.json.

Run after cad/angelwing.py:   .venv/bin/python tools/build_viewer.py
"""
import json
import os
import sys
from math import sin, cos, pi, sqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "cad"))
import geom as G  # noqa: E402
import massprops as MP  # noqa: E402


class M:
    def __init__(self, name, color, explode=(0, 0, 0)):
        self.d = dict(name=name, material="hardware", color=list(color), explode=list(explode), pos=[], idx=[])

    def v(self, p):
        self.d["pos"].extend(round(c, 2) for c in p)
        return len(self.d["pos"]) // 3 - 1

    def box(self, x0, x1, y0, y1, z0, z1):
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)):
            i = [self.v(c[k]) for k in f]
            self.d["idx"] += [i[0], i[1], i[2], i[0], i[2], i[3]]
        return self

    def cyl(self, p0, p1, r, n=24):
        ax = [p1[i] - p0[i] for i in range(3)]
        ln = sqrt(sum(a * a for a in ax))
        ax = [a / ln for a in ax]
        ref = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
        u = [ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2], ax[0] * ref[1] - ax[1] * ref[0]]
        ul = sqrt(sum(a * a for a in u))
        u = [a / ul for a in u]
        w = [ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0]]

        def ring(p):
            return [self.v([p[i] + r * (cos(2 * pi * k / n) * u[i] + sin(2 * pi * k / n) * w[i]) for i in range(3)]) for k in range(n)]
        a, b = ring(p0), ring(p1)
        for k in range(n):
            self.d["idx"] += [a[k], a[(k + 1) % n], b[(k + 1) % n], a[k], b[(k + 1) % n], b[k]]
        for p in (p0, p1):
            rg, ci = ring(p), self.v(p)
            for k in range(n):
                self.d["idx"] += [ci, rg[k], rg[(k + 1) % n]]
        return self


def hardware(data):
    import angelwing_params as P
    Lz = data["geo"]["layout"]
    out = []
    bz = Lz["bat_bottom"]
    out.append(M("Battery Tattu 3S 750 mAh", (0.95, 0.76, 0.22), (0, 0, 130)).box(P.BAT["x0"], P.BAT["x0"] + P.BAT["l"], -P.BAT["w"] / 2, P.BAT["w"] / 2, bz, bz + P.BAT["h"]))
    zo = Lz["zd"] - 1.0 - P.O4["h"]
    out.append(M("DJI O4 Lite air unit", (0.25, 0.55, 0.98), (0, 0, 80)).box(P.O4["x0"], P.O4["x0"] + P.O4["l"], -15.25, 15.25, zo, zo + P.O4["h"]))
    cz = Lz["cam_z"]
    out.append(M("O4 Lite camera", (0.2, 0.3, 0.6), (-70, 0, 0)).box(0, P.CAM["d"], -P.CAM["w"] / 2, P.CAM["w"] / 2, cz - P.CAM["h"] / 2, cz + P.CAM["h"] / 2)
               .cyl((-2.5, 0, cz), (0, 0, cz), 4.5))
    cx = P.FC["x0"] + P.FC["l"] / 2
    zf = max(G.surf(y, x, -1, 1.6) for x in (cx - 17, cx, cx + 17) for y in (0, 15.6)) + 5.3
    out.append(M("Flight controller", (0.25, 0.80, 0.45), (0, 0, 110)).box(P.FC["x0"], P.FC["x0"] + P.FC["l"], -13, 13, zf, zf + 12))
    sv = M("Servos ES9051", (0.90, 0.35, 0.75), (0, 0, 60))
    for sg in (-1, 1):
        y0, y1 = sorted((sg * (P.SERVO_POCKET["y0"] + 0.5), sg * (P.SERVO_POCKET["y0"] + 20.5)))
        sv.box(P.SERVO_POCKET["x0"] + 4, P.SERVO_POCKET["x0"] + 24, y0, y1, Lz["servo_floor"], Lz["servo_floor"] + 8.3)
    out.append(sv)
    sp = M("Carbon spar", (0.25, 0.27, 0.30), (0, 0, -60))
    sp.cyl((P.SPAR["x"], -P.SPAR["half"], P.SPAR["z"]), (P.SPAR["x"], P.SPAR["half"], P.SPAR["z"]), P.SPAR["d"] / 2)
    out.append(sp)
    x1, zc = P.POD["x1"], P.POD["z"]
    mot = M("Motor 1404 + 4in prop", (0.10, 0.11, 0.13), (95, 0, 0))
    mot.cyl((x1 + 9, 0, zc), (x1 + 23, 0, zc), 9.3).cyl((x1 + 23, 0, zc), (x1 + 30, 0, zc), 2.5, n=12)
    mot.box(x1 + 24.5, x1 + 26, -4.5, 4.5, zc - 51, zc + 51)
    out.append(mot)
    return [m.d for m in out]


def main():
    with open(os.path.join(ROOT, "out", "parts.json")) as f:
        data = json.load(f)
    mass = MP.compute(data)
    payload = dict(geo=data["geo"], mass=mass, parts=data["parts"] + hardware(data))
    with open(os.path.join(ROOT, "tools", "assembly_template.html")) as f:
        html = f.read()
    html = html.replace("/*DATA*/null", json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
    with open(os.path.join(ROOT, "preview", "index.html"), "w") as f:
        f.write(html)
    print("preview/index.html  %.1f MB" % (len(html) / 1e6))


if __name__ == "__main__":
    main()
