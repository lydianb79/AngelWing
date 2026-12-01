#!/usr/bin/env python3
"""Build preview/build.html: the illustrated step-by-step assembly guide.

Each step shows the real CAD parts: what is already built in grey, the parts added in this step in
colour, sliding into place, with labels.   Run after cad/angelwing.py:  .venv/bin/python tools/build_steps.py
"""
import json
import os
import sys
from math import sin, cos, pi, sqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "cad"))
import geom as G  # noqa: E402
import angelwing_params as P  # noqa: E402

GOLD, TEAL, BLUE, RED, DARK = (0.96, 0.62, 0.14), (0.10, 0.75, 0.70), (0.30, 0.55, 1.0), (0.90, 0.15, 0.15), (0.20, 0.21, 0.25)
YEL, GRN, PINK = (0.95, 0.76, 0.22), (0.25, 0.80, 0.45), (0.90, 0.35, 0.75)


class M:
    """tiny mesh builder for the non-printed bits (keys, magnets, electronics ...)"""

    def __init__(self, name, color):
        self.d = dict(name=name, color=list(color), pos=[], idx=[])

    def v(self, p):
        self.d["pos"].extend(round(c, 2) for c in p)
        return len(self.d["pos"]) // 3 - 1

    def box(self, x0, x1, y0, y1, z0, z1):
        x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)):
            i = [self.v(c[k]) for k in f]
            self.d["idx"] += [i[0], i[1], i[2], i[0], i[2], i[3]]
        return self

    def cyl(self, p0, p1, r, n=16):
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


def hinge(sg):
    a0, a1 = G.ELEVON
    p0 = (G.hinge_x(a0), sg * a0, G.surf(a0, G.hinge_x(a0), 1))
    p1 = (G.hinge_x(a1), sg * a1, G.surf(a1, G.hinge_x(a1), 1))
    return p0, p1


def extras(layout):
    out = []
    kw, kl, kt = P.KEY["w"] / 2, P.KEY["l"] / 2, P.KEY["t"] / 2
    k = M("keys_nose", TEAL)
    for sg in (-1, 1):
        for ky in P.NOSE_KEYS_Y:
            z = G.zmid(ky, G.X_NOSE)
            k.box(G.X_NOSE - kl, G.X_NOSE + kl, sg * ky - kw, sg * ky + kw, z - kt, z + kt)
    out.append(k)
    k = M("keys_mid", TEAL)
    for ky in P.MID_KEYS_Y:
        z = G.zmid(abs(ky), P.X_MID)
        k.box(P.X_MID - kl, P.X_MID + kl, ky - kw, ky + kw, z - kt, z + kt)
    out.append(k)
    for sg, tag in ((1, "R"), (-1, "L")):
        k = M("keys_split_" + tag, TEAL)
        for x in P.SPLIT_KEYS_X:
            z = G.zmid(P.Y_SPLIT, x)
            k.box(x - kt, x + kt, sg * (P.Y_SPLIT - kl), sg * (P.Y_SPLIT + kl), z - kw, z + kw)
        xe = G.hinge_x(P.Y_SPLIT) + 12
        z = G.zmid(P.Y_SPLIT, xe)
        k.box(xe - kw, xe + kw, sg * (P.Y_SPLIT - kl), sg * (P.Y_SPLIT + kl), z - kt, z + kt)
        out.append(k)
        k = M("keys_winglet_" + tag, TEAL)
        (py, pz), (ny, nz), ph = G.spine(G.A_SPLIT)
        for xc in (0.30, 0.55):
            xu, zu = G.local(G.A_SPLIT, xc, 1)
            xl, zl = G.local(G.A_SPLIT, xc, -1)
            c = G.world(G.A_SPLIT, (xu + xl) / 2, (zu + zl) / 2 + 1.2, sg)
            t = (0, sg * cos(ph), sin(ph))
            k.cyl([c[i] - t[i] * kl for i in range(3)], [c[i] + t[i] * kl for i in range(3)], 3.0, n=4)
        out.append(k)
        yr, t = G.Y_ROOT, P.ADAPTOR_T
        m = M("pins_" + tag, TEAL)
        for x in P.ROOT_PEGS_X:
            z = G.zmid(yr + t, x)
            m.cyl((x, sg * (yr + t - 5.6), z), (x, sg * (yr + 2 * t + 1.5), z), 1.95, n=12)
        out.append(m)
        mb, mw = M("magnets_body_" + tag, BLUE), M("magnets_wing_" + tag, BLUE)
        for x in P.ROOT_MAGNETS_X:
            z = G.zmid(yr + t, x)
            mb.cyl((x, sg * (yr - 1.6), z), (x, sg * (yr + t), z), 3.0, n=16)
            mw.cyl((x, sg * (yr + t), z), (x, sg * (yr + 2 * t + 1.6), z), 3.0, n=16)
        out += [mb, mw]
        p0, p1 = hinge(sg)
        d = [p1[i] - p0[i] for i in range(3)]
        ln = sqrt(sum(a * a for a in d))
        h = [a / ln for a in d]
        hl = M("hinge_line_" + tag, RED)
        hl.cyl([p0[i] + (0, 0, 0.6)[i] for i in range(3)], [p1[i] + (0, 0, 0.6)[i] for i in range(3)], 0.9, n=8)
        a1 = G.ELEVON[1]
        hl.cyl((p1[0], p1[1], p1[2] + 0.6), (G.te(a1), sg * a1, G.surf(a1, G.te(a1) - 1, 1) + 0.6), 0.9, n=8)
        out.append(hl)
        lk = M("hinge_links_" + tag, TEAL)
        for s0 in P.HINGE_S:
            s = s0 + 7 + P.HINGE_LINK["w"] / 2
            c = [p0[i] + h[i] * s for i in range(3)]
            lk.box(c[0] - 6.5, c[0] + 6.5, c[1] - 4.7, c[1] + 4.7, c[2] - 1.6, c[2] - 0.8)
        out.append(lk)
        sp = P.SERVO_POCKET
        sv = M("servo_" + tag, PINK)
        sv.box(sp["x0"] + 4, sp["x0"] + 24, sg * (sp["y0"] + 0.5), sg * (sp["y0"] + 20.5), layout["servo_floor"], layout["servo_floor"] + 8.3)
        ya = sg * (sp["y0"] + 23.5)
        zs = G.surf(P.HORN_Y, sp["x0"] + 8, 1)
        sv.box(sp["x0"] + 6, sp["x0"] + 10, ya - 1, ya + 1, layout["servo_floor"] + 4, zs + 9)       # servo arm
        out.append(sv)
        pr = M("pushrod_" + tag, DARK)
        hx = G.hinge_x(P.HORN_Y)
        pr.cyl((sp["x0"] + 8, ya, zs + 8), (hx, sg * P.HORN_Y, G.surf(P.HORN_Y, hx, 1) + 12.5), 0.8, n=8)
        out.append(pr)
    bz = layout["bat_bottom"]
    out.append(M("battery", YEL).box(P.BAT["x0"], P.BAT["x0"] + P.BAT["l"], -P.BAT["w"] / 2, P.BAT["w"] / 2, bz, bz + P.BAT["h"]))
    zo = layout["zd"] - 1.0 - P.O4["h"]
    out.append(M("o4", BLUE).box(P.O4["x0"], P.O4["x0"] + P.O4["l"], -15.25, 15.25, zo, zo + P.O4["h"]))
    cz = layout["cam_z"]
    out.append(M("camera", BLUE).box(3, 3 + P.CAM["d"], -P.CAM["w"] / 2, P.CAM["w"] / 2, cz - P.CAM["h"] / 2, cz + P.CAM["h"] / 2)
               .cyl((0.5, 0, cz), (3, 0, cz), 4.5))
    cx = P.FC["x0"] + P.FC["l"] / 2
    zf = max(G.surf(y, x, -1, 1.6) for x in (cx - 17, cx, cx + 17) for y in (0, 15.6)) + 5.3
    out.append(M("fc", GRN).box(P.FC["x0"], P.FC["x0"] + P.FC["l"], -13, 13, zf, zf + 12))
    out.append(M("spar", DARK).cyl((P.SPAR["x"], -P.SPAR["half"], P.SPAR["z"]), (P.SPAR["x"], P.SPAR["half"], P.SPAR["z"]), P.SPAR["d"] / 2))
    x1, zc = P.POD["x1"], P.POD["z"]
    mot = M("motor", DARK)
    mot.cyl((x1 + 9, 0, zc), (x1 + 23, 0, zc), 9.3).cyl((x1 + 23, 0, zc), (x1 + 30, 0, zc), 2.5, n=12)
    mot.box(x1 + 24.5, x1 + 26, -4.5, 4.5, zc - 51, zc + 51)
    out.append(mot)
    cg = M("cg_marks", RED)
    for sg in (-1, 1):
        z = G.surf(50, G.X_CG, -1)
        cg.cyl((G.X_CG, sg * 50, z - 5), (G.X_CG, sg * 50, z + 0.5), 4.0, n=20)
    out.append(cg)
    return [m.d for m in out]


def wing(tag):
    return ["03_wing_inner_" + tag, "04_wing_outer_" + tag, "05_winglet_" + tag, "14_wing_adaptor_" + tag, "11_horn_" + tag,
            "keys_split_" + tag, "keys_winglet_" + tag, "pins_" + tag, "magnets_wing_" + tag, "hinge_links_" + tag, "servo_" + tag, "pushrod_" + tag]


BODY = ["01_nose", "02a_centre_front", "02b_centre_rear", "keys_nose", "keys_mid", "spar", "13_body_adaptor_R", "13_body_adaptor_L",
        "magnets_body_R", "magnets_body_L", "16_belly_skid", "09_motor_cap", "10_motor_plate", "motor"]
BAY = ["camera", "07_battery_deck", "o4", "battery", "08_fc_plate", "fc"]

# step: title, text, parts list for the "you need" line, base = already built, new = {part: vector it arrives from},
# cam = (azimuth, elevation, distance, target), labels = [(part, text)]
STEPS = [
    dict(title="Join the two centre body pieces",
         text="Glue three joint keys into the front piece, put glue on the face and push the rear piece on.",
         need=["Centre body FRONT + REAR (Body project, plates 1–2)", "3 joint keys", "CA glue"],
         base=["02a_centre_front"], new={"02b_centre_rear": (70, 0, 0), "keys_mid": (30, 0, 0)},
         cam=(248, 30, 560, (185, 0, 0)),
         labels=[("02a_centre_front", "Centre body front"), ("02b_centre_rear", "Centre body rear"), ("keys_mid", "3 joint keys")]),
    dict(title="Add the nose",
         text="Two joint keys, glue on the face, push the PLA nose on.",
         need=["Nose (Hard-parts project, plate 1)", "2 joint keys", "CA glue"],
         base=["02a_centre_front", "02b_centre_rear", "keys_mid"], new={"01_nose": (-70, 0, 0), "keys_nose": (-30, 0, 0)},
         cam=(212, 28, 560, (110, 0, 0)),
         labels=[("01_nose", "Nose (PLA)"), ("keys_nose", "2 joint keys")]),
    dict(title="Slide the carbon spar through",
         text="Push the 400 mm tube through until 140 mm sticks out on each side. Glue it in the centre body only: the wings must slide on and off it.",
         need=["Carbon tube Ø5 × 400 mm", "CA glue"],
         base=["01_nose", "02a_centre_front", "02b_centre_rear"], new={"spar": (0, -260, 0)},
         cam=(222, 30, 980, (200, 0, 0)),
         labels=[("spar", "Carbon spar – 140 mm out each side")]),
    dict(title="Glue on the body adaptors",
         text="Press two Ø6 × 3 magnets into each body adaptor. Slide the adaptor over the spar and glue it to the side of the centre body; the two bosses drop into the round pockets.",
         need=["Body adaptor RIGHT + LEFT (Hard-parts project, plate 2)", "4 magnets Ø6 × 3", "CA glue"],
         base=["01_nose", "02a_centre_front", "02b_centre_rear", "spar"],
         new={"13_body_adaptor_R": (0, 80, 0), "magnets_body_R": (0, 45, 0), "13_body_adaptor_L": (0, -80, 0), "magnets_body_L": (0, -45, 0)},
         cam=(240, 24, 820, (190, 0, 0)),
         labels=[("13_body_adaptor_R", "Body adaptor"), ("magnets_body_R", "2 magnets"), ("13_body_adaptor_L", "Body adaptor")]),
    dict(title="Skid and motor",
         text="Glue the skid under the belly with UHU Por so it can be replaced. Epoxy the motor cap into the square socket, notch up. Screw the motor to the motor plate from behind (4 × M2 × 4), then the plate to the cap (2 × M2 × 8).",
         need=["Belly skid (plate 3)", "Motor cap + motor plate (plate 2)", "1404 motor, 4 in prop", "Epoxy, UHU Por, screws"],
         base=["01_nose", "02a_centre_front", "02b_centre_rear", "spar", "13_body_adaptor_R", "13_body_adaptor_L"],
         new={"16_belly_skid": (0, 0, -60), "09_motor_cap": (45, 0, 0), "10_motor_plate": (80, 0, 0), "motor": (125, 0, 0)},
         cam=(52, -22, 760, (215, 0, 0)),
         labels=[("16_belly_skid", "Belly skid"), ("09_motor_cap", "Motor cap (glued)"), ("10_motor_plate", "Motor plate (screwed)"), ("motor", "Motor + prop")]),
    dict(title="Build each wing: panels and winglet",
         text="Glue two upright keys and one flat elevon key into the inner panel and push the outer panel on. Then the winglet with two keys. The elevon is still attached by its top skin, so everything lines up by itself. Do the same for the left wing.",
         need=["Inner + outer wing, winglet (Wings project)", "5 joint keys per wing", "CA glue"],
         base=["03_wing_inner_R"],
         new={"04_wing_outer_R": (0, 70, 0), "keys_split_R": (0, 32, 0), "05_winglet_R": (0, 125, 30), "keys_winglet_R": (0, 96, 18)},
         cam=(255, 38, 800, (270, 175, 5)),
         labels=[("03_wing_inner_R", "Inner wing"), ("04_wing_outer_R", "Outer wing"), ("keys_split_R", "3 keys"), ("05_winglet_R", "Winglet"), ("keys_winglet_R", "2 keys")]),
    dict(title="Wing adaptor, pins and magnets",
         text="Glue two root pins and two magnets into the wing adaptor (check that the magnets attract the body adaptor). Glue the adaptor onto the wing root; its four bosses drop into the four round pockets.",
         need=["Wing adaptor (plate 2)", "2 root pins", "2 magnets Ø6 × 3", "CA glue"],
         base=["03_wing_inner_R", "04_wing_outer_R", "05_winglet_R"],
         new={"14_wing_adaptor_R": (0, -35, 0), "magnets_wing_R": (0, -60, 0), "pins_R": (0, -85, 0)},
         cam=(200, 26, 430, (185, 45, 0)),
         labels=[("14_wing_adaptor_R", "Wing adaptor"), ("magnets_wing_R", "2 magnets"), ("pins_R", "2 root pins")]),
    dict(title="Cut the elevon free and hinge it",
         text="Cut through the top skin along the red line with a sharp knife: along the hinge (the groove underneath guides the blade), then across to the notch in the trailing edge. Sand a 1 mm gap. Glue six TPU links into the elevon slots, then into the wing. Glue the horn into its pocket.",
         need=["Sharp knife", "6 TPU hinge links per wing", "Control horn", "CA glue"],
         base=["03_wing_inner_R", "04_wing_outer_R", "05_winglet_R", "14_wing_adaptor_R"],
         new={"hinge_line_R": (0, 0, 0), "hinge_links_R": (0, 0, 28), "11_horn_R": (0, 0, 40)},
         cam=(300, 42, 700, (300, 160, 5)),
         labels=[("hinge_line_R", "Cut here"), ("hinge_links_R", "6 TPU links under the skin"), ("11_horn_R", "Horn")]),
    dict(title="Servo and pushrod",
         text="Centre the servo first. Lay it flat in the pocket, output shaft towards the wing tip, arm pointing up. Push the lead through the slot to the wing root. Fix with a few drops of hot glue, then fit the pushrod.",
         need=["Servo ES9051 + extension lead", "Pushrod Ø1.2–1.5 mm", "Hot glue"],
         base=["03_wing_inner_R", "04_wing_outer_R", "05_winglet_R", "14_wing_adaptor_R", "11_horn_R"],
         new={"servo_R": (0, 0, 45), "pushrod_R": (0, 0, 28)},
         cam=(250, 48, 560, (235, 130, 5)),
         labels=[("servo_R", "Servo"), ("pushrod_R", "Pushrod"), ("11_horn_R", "Horn")]),
    dict(title="Electronics bay",
         text="Camera into the nose, 3 mm behind the face. Screw the O4 Lite under the battery deck and drop the deck onto the ledges. Battery on the deck, front edge 57–62 mm from the nose. Flight controller on its plate behind the battery.",
         need=["O4 Lite + camera", "Battery deck, FC plate (plate 2)", "Flight controller, ESC, receiver", "Tattu 3S 750"],
         base=BODY,
         new={"camera": (-55, 0, 0), "o4": (0, 0, 55), "07_battery_deck": (0, 0, 85), "battery": (0, 0, 130), "08_fc_plate": (0, 0, 60), "fc": (0, 0, 95)},
         cam=(214, 42, 600, (95, 0, 15)),
         labels=[("camera", "Camera"), ("o4", "O4 Lite (under the deck)"), ("07_battery_deck", "Battery deck"), ("battery", "Battery"), ("08_fc_plate", "FC plate"), ("fc", "Flight controller")]),
    dict(title="Hatch",
         text="Glue two Ø5 × 2 magnets behind the bay and two into the hatch. The hatch hooks in at the front with its two tongues and snaps down at the rear.",
         need=["Hatch (Body project, plate 3)", "4 magnets Ø5 × 2"],
         base=BODY + BAY, new={"06_hatch": (0, 0, 70)},
         cam=(222, 34, 640, (110, 0, 15)),
         labels=[("06_hatch", "Hatch – front first, then down")]),
    dict(title="Fit the wings",
         text="Feed each servo lead through the slot in the adaptors into the bay, then slide the wing onto the spar until the pins engage and the magnets snap. For the first flights add a strip of tape under each root joint.",
         need=["Both finished wings", "Tape for the first flights"],
         base=BODY + BAY + ["06_hatch"],
         new=dict([(n, (0, 110, 0)) for n in wing("R")] + [(n, (0, -110, 0)) for n in wing("L")]),
         cam=(222, 26, 1250, (185, 0, 10)),
         labels=[("03_wing_inner_R", "Slide on sideways"), ("03_wing_inner_L", "Slide on sideways")]),
    dict(title="Balance it",
         text="Battery in, hatch on. Balance the model on two fingertips on the two bumps under the body, 161 mm behind the nose face. Slide the battery to balance; never fly it tail-heavy.",
         need=["Finished model"],
         base=BODY + BAY + ["06_hatch"] + wing("R") + wing("L"), new={"cg_marks": (0, 0, -30)},
         cam=(214, -34, 1050, (175, 0, 0)),
         labels=[("cg_marks", "CG bumps – 161 mm from the nose face")]),
]


def main():
    with open(os.path.join(ROOT, "out", "parts.json")) as f:
        data = json.load(f)
    parts = {}
    for p in data["parts"]:
        parts[p["name"]] = dict(color=[0.96, 0.62, 0.14], pos=p["pos"], idx=p["idx"])
    for d in extras(data["geo"]["layout"]):
        parts[d["name"]] = dict(color=d["color"], pos=d["pos"], idx=d["idx"])
    used = set()
    for s in STEPS:
        for n in list(s["base"]) + list(s["new"]):
            assert n in parts, n
            used.add(n)
    out = []
    for n in sorted(used):
        p = parts[n]
        xs, ys, zs = p["pos"][0::3], p["pos"][1::3], p["pos"][2::3]
        out.append(dict(name=n, color=p["color"], pos=p["pos"], idx=p["idx"],
                        c=[round((min(a) + max(a)) / 2, 1) for a in (xs, ys, zs)], top=round(max(zs), 1)))
    steps = [dict(title=s["title"], text=s["text"], need=s["need"], base=s["base"], new={k: list(v) for k, v in s["new"].items()},
                  cam=[s["cam"][0], s["cam"][1], s["cam"][2], list(s["cam"][3])], labels=[list(l) for l in s["labels"]]) for s in STEPS]
    with open(os.path.join(ROOT, "tools", "steps_template.html")) as f:
        html = f.read()
    html = html.replace("/*DATA*/null", json.dumps(dict(parts=out, steps=steps), separators=(",", ":"), ensure_ascii=False))
    with open(os.path.join(ROOT, "preview", "build.html"), "w") as f:
        f.write(html)
    print("preview/build.html  %.1f MB, %d steps, %d parts" % (len(html) / 1e6, len(steps), len(out)))


if __name__ == "__main__":
    main()
