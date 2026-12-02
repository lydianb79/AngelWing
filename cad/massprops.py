"""Mass + centre-of-gravity estimate from out/parts.json and the hardware list.

Print model (estimates, weigh your own parts):
  LW-PLA      : 1 wall 0.4 mm at ~50 % flow (foamed), 4 % gyroid infill (centre section)
  LW-PLA-VASE : spiral vase, 1 wall, no infill; rib slits count as two walls (wing panels, winglets)
  PLA    : nose 2 walls + 8 % infill; small parts ~70 % solid
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geom as G  # noqa: E402
import angelwing_params as P  # noqa: E402

LW_WALL = 0.4 * 0.50 * 1.24 / 10      # g per cm2 of surface
LW_INFILL = 0.04 * 0.50 * 1.24        # g per cm3 of enclosed volume
PLA = 1.24

# name, grams, x position (mm from nose face)
HARDWARE = [
    ("O4 Lite camera", 3.1, 7),
    ("O4 Lite air unit + antenna", 6.0, P.O4["x0"] + 15),
    ("BetaFPV F405 AIO + receiver + wiring", 12.5, P.FC["x0"] + 18),
    ("2 servos ES9051 + extension leads", 13.0, 185),
    ("CF spar tube 5x3x400", 7.8, P.SPAR["x"]),
    ("20 more joint keys, 11 hinge links", 6.5, 200),
    ("Motor 1404 with leads", 11.0, P.POD["x1"] + 16),
    ("Prop 4 in + nut", 2.2, P.POD["x1"] + 25),
    ("Screws, magnets, pushrods", 6.0, 220),
    ("Glue, tape, velcro, strap", 7.0, 170),
]
BATTERY_G = 68.0


# filament weights reported by Bambu Studio for the sliced projects (A1, Bambu PLA Aero / PLA Basic), grams per part
SLICED = {"01_nose": 30.5, "02a_centre_front": 24.6, "02b_centre_rear": 16.8, "03_wing_inner": 17.2, "04_wing_outer": 12.3,
          "05_winglet": 2.85, "06_hatch": 9.4, "13_belly_skid": 3.7, "15_servo_lid": 2.33}
SMALL_PLA_FACTOR = 1.249      # calibrated so the small PLA parts add up to the sliced plate (14.5 g without the skid)


def part_mass(r):
    n = r["name"]
    for k, g in SLICED.items():
        if n.startswith(k):
            return g
    if r["material"] == "LW-PLA-VASE":
        return r["area_cm2"] * LW_WALL
    if r["material"] == "TPU":
        return r["volume_cm3"] * 1.2
    if r["material"] == "LW-PLA" and "hatch" not in n:
        return r["area_cm2"] * LW_WALL + r["volume_cm3"] * LW_INFILL
    if "nose" in n:
        return r["area_cm2"] * 0.09 * PLA + r["volume_cm3"] * 0.08 * PLA
    if "hatch" in n:
        return r["volume_cm3"] * 0.60          # printed in LW-PLA, 4 walls (solid, foamed)
    if "adaptor" in n or "skid" in n:
        return r["volume_cm3"] * 0.95 * PLA * SMALL_PLA_FACTOR     # thin plates print solid
    return r["volume_cm3"] * 0.70 * PLA * SMALL_PLA_FACTOR


def compute(data):
    rows = [(r["name"], part_mass(r) * (2 if r["name"].endswith("_x2") else 1), r["cx"]) for r in data["report"]]
    printed = sum(m for _, m, _ in rows)
    items = rows + HARDWARE
    m0 = sum(m for _, m, _ in items)
    mom0 = sum(m * x for _, m, x in items)
    total = m0 + BATTERY_G
    x_cg = data["geo"]["x_cg"]
    bat_x = (x_cg * total - mom0) / BATTERY_G                 # battery centre needed for the target CG
    bat_now = P.BAT["x0"] + P.BAT["l"] / 2
    cg_now = (mom0 + BATTERY_G * bat_now) / total
    return dict(rows=[[n, round(m, 1), round(x)] for n, m, x in items], printed=round(printed, 1), dry=round(m0, 1),
                total=round(total), battery_g=BATTERY_G, x_cg=x_cg, bat_centre_needed=round(bat_x, 1),
                bat_centre_design=bat_now, cg_design=round(cg_now, 1), wing_loading=round(total / data["geo"]["area_dm2"], 1))


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "out", "parts.json")) as f:
        d = json.load(f)
    r = compute(d)
    for n, m, x in r["rows"]:
        print("%-38s %6.1f g  @ %4d mm" % (n, m, x))
    print({k: v for k, v in r.items() if k != "rows"})
