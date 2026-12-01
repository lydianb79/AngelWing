#!/usr/bin/env python3
"""Test-slice one STL in spiral vase mode with Bambu Studio's CLI (A1, 0.4 nozzle, PLA Aero) and report
how many layers print as one continuous line.   python3 tools/slice_test.py out/stl/LW-PLA-VASE/<file>.stl
"""
import json, os, re, subprocess, sys, zipfile, glob

APP = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
PROF = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "out", "slice_test")


def resolve(kind, name):
    with open(os.path.join(PROF, kind, name + ".json")) as f:
        d = json.load(f)
    if d.get("inherits"):
        base = resolve(kind, d["inherits"])
        base.update(d)
        d = base
    d.pop("inherits", None)
    return d


def main():
    stl = os.path.abspath(sys.argv[1])
    os.makedirs(WORK, exist_ok=True)
    machine = resolve("machine", "Bambu Lab A1 0.4 nozzle")
    process = resolve("process", "0.24mm Draft @BBL A1")
    filament = resolve("filament", "Bambu PLA Aero @BBL A1")
    process.update({"spiral_mode": "1", "slice_closing_radius": "0.001", "bottom_shell_layers": "3", "top_shell_layers": "0",
                    "sparse_infill_density": "0%", "wall_loops": "1", "brim_type": "outer_only", "brim_width": "5", "compatible_printers": ["Bambu Lab A1 0.4 nozzle"],
                    "enable_support": "0", "resolution": "0.008"})
    for d, nm in ((machine, "machine"), (process, "process"), (filament, "filament")):
        d["from"] = "system"
        with open(os.path.join(WORK, nm + ".json"), "w") as f:
            json.dump(d, f)
    out3mf = os.path.join(WORK, "result.3mf")
    cmd = [APP, "--slice", "0", "--debug", "2", "--arrange", "1", "--orient", "0",
           "--load-settings", os.path.join(WORK, "machine.json") + ";" + os.path.join(WORK, "process.json"),
           "--load-filaments", os.path.join(WORK, "filament.json"),
           "--outputdir", WORK, "--export-3mf", "result.3mf", stl]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    print("exit", r.returncode)
    tail = (r.stdout + r.stderr).strip().splitlines()[-12:]
    print("\n".join(tail))
    if not os.path.exists(out3mf):
        return
    with zipfile.ZipFile(out3mf) as z:
        names = [n for n in z.namelist() if n.endswith(".gcode")]
        print("gcode files:", names)
        if not names:
            print(z.namelist())
            return
        g = z.read(names[0]).decode(errors="ignore")
    with open(os.path.join(WORK, "plate.gcode"), "w") as f:
        f.write(g)
    analyse(g)


def analyse(g):
    layers, cur, e_on = [], None, False
    for line in g.splitlines():
        if line.startswith("; CHANGE_LAYER") or line.startswith(";LAYER_CHANGE"):
            cur = {"travel_gaps": 0, "ext": 0}
            layers.append(cur)
            e_on = False
            continue
        if cur is None or not line.startswith("G1"):
            continue
        has_xy = bool(re.search(r"[XY]-?\d", line))
        m = re.search(r"E(-?[\d.]+)", line)
        ext = bool(m and float(m.group(1)) > 0 and has_xy)
        if ext:
            cur["ext"] += 1
            e_on = True
        elif has_xy and e_on:
            cur["travel_gaps"] += 1          # a travel after extrusion started in this layer = the line was interrupted
            e_on = False
    spiral = [l for l in layers[4:] if l["ext"] > 0]
    broken = [i + 4 for i, l in enumerate(layers[4:]) if l["travel_gaps"] > 0 and l["ext"] > 0]
    print("layers: %d total, %d above the solid bottom, %d of those with an interrupted line" % (len(layers), len(spiral), len(broken)))
    if broken:
        print("first interrupted layers:", broken[:15])
    m = re.search(r"total filament used \[g\]\s*[:=]\s*([\d.]+)", g) or re.search(r"filament used \[g\]\s*[:=]\s*([\d.]+)", g)
    t = re.search(r"total estimated time[:=]\s*(.+)", g)
    print("filament [g]:", m.group(1) if m else "?", "| time:", t.group(1).strip() if t else "?")


if __name__ == "__main__":
    main()
