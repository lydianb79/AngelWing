# AngelWing Seraph 600 – print & build guide

Blended crescent FPV flying wing, 600 mm span, pusher, for DJI O4 Lite, 3S 750 mAh and a 1404 motor.
Sized for the Bambu Lab A1 (256 × 256 × 256 mm).

> **Status: untested design.** The CAD is complete and every part has been sliced with Bambu Studio for
> the A1 (the vase-mode wings print as one unbroken line with the full outline on every layer). Nothing
> has been printed or flown yet. Weights come from the slicer; the CG is calculated. Print the test
> piece in section 3 first and treat the first flights as test flights.

| | |
|---|---|
| Wingspan | 600 mm |
| Length (nose face to motor plate) | 308 mm |
| Wing area | 10.5 dm² |
| Estimated flying weight | ≈ 313 g (printed parts ≈ 170 g) |
| Estimated wing loading | ≈ 30 g/dm² |
| **Centre of gravity** | **161 mm behind the nose face** (two bumps on the underside) |

**Visual build steps:** open `preview/build.html` for the 11 assembly steps as 3D views – each step
shows the parts being added, sliding into place, with labels. This document is the reference text.

## 1. Files

| Folder | Content |
|---|---|
| `projects/` | **Four Bambu Studio projects for the A1 with plates and settings ready** – start here |
| `out/stl/<material>/` | The same parts as single STLs, sorted by material and print mode, **already in print orientation** |
| `out/step/` | All parts in flying position + `AngelWing_assembly.step` |
| `preview/build.html` | **Step-by-step visual assembly guide** (11 steps) |
| `preview/index.html` | 3D assembly viewer (explode, X-ray, hide parts) |
| `cad/` | Parametric source. Change a number in `cad/angelwing_params.py`, then run `.venv/bin/python cad/angelwing.py` |
| `tools/make_bambu_projects.py` | Rebuilds and re-slices the four projects and checks every vase layer |

## 2. Parts to print

### Bambu Studio projects (`projects/`)

Open a project, pick a plate, print. Settings are baked in for the A1 with a 0.4 mm nozzle; every
plate has already been sliced once by Bambu Studio. Times and weights are the slicer's.

| Project | Plate | Content | Time | Filament |
|---|---|---|---|---|
| `AngelWing_1_Wings_LW-PLA_spiral-vase` | 1, 2 | Inner wing right / left | 1 h 54 each | 17.3 g each |
| | 3, 4 | Outer wing right / left | 1 h 25 each | 12.3 g each |
| | 5, 6 | Winglet right / left | 31 min each | 2.9 g each |
| `AngelWing_2_Body_LW-PLA_normal` | 1 | Centre front | 2 h 35 | 24.6 g |
| | 2 | Centre rear | 1 h 47 | 16.8 g |
| | 3 | Hatch | 53 min | 9.4 g |
| `AngelWing_3_Hard-parts_PLA` | 1 | Nose (21 % infill – it is the nose weight) | 1 h 16 | 30.5 g |
| | 2 | Skid, deck, FC plate, horns + backplates, servo lids, motor cap + plate | 56 min | 23.6 g |
| | 3 | 24 joint keys | 18 min | 7.4 g |
| `AngelWing_4_Hinge-links_TPU` | 1 | 14 hinge links | 8 min | 1.8 g |

About 15 hours of printing in total. The filament presets are **Bambu PLA Aero** for the wings and body,
**eSUN PLA+** for the hard parts (the only PLA+ preset Bambu Studio has for the A1; other PLA+ brands print
at very similar settings) and **Bambu TPU 95A** for the hinge links. With a different LW-PLA, change only
the filament preset (temperature and flow) and keep everything else.

All tall parts are turned with their long, stiff side along Y, because the A1 moves its bed along Y.
Do not re-arrange or auto-orient them.

### LW-PLA, spiral vase mode – `out/stl/LW-PLA-VASE/` (6 prints)

These are the wings. Do not scale, cut or modify them: the internal ribs, the spar tube and the key
slots only work because every layer is one closed line. Print **one part per plate**.

| File | Size on bed (mm) | Height | Notes |
|---|---|---|---|
| `03_wing_inner_R`, `03_wing_inner_L` | 248 × 22 | 104 | Stands on the root, turned 25° off the Y axis so the brim fits. Elevon is printed in place |
| `04_wing_outer_R`, `04_wing_outer_L` | 210 × 21 | 121 | Stands on the split face. Elevon is printed in place |
| `05_winglet_R`, `05_winglet_L` | 120 × 43 | 58 | Stands on the joint face |

### LW-PLA, normal mode – `out/stl/LW-PLA/` (3 prints)

| File | Size on bed (mm) | Height | Notes |
|---|---|---|---|
| `02a_centre_front` | 42 × 122 | 128 | Stands on the front joint face |
| `02b_centre_rear` | 32 × 124 | 112 | Stands on the joint face |
| `06_hatch` | 183 × 18 | 40 | Stands on its long edge, 2 walls |

### PLA+ – `out/stl/PLA/`

| File | Print | Notes |
|---|---|---|
| `01_nose` | 1 | Stands on the nose face. Crash bumper and nose weight: 2 walls, **21 % infill** |
| `07_battery_deck` | 1 | Flat |
| `08_fc_plate` | 1 | Flat, posts up. Slotted holes take 26 mm (BetaFPV AIO) and 25.5 mm (Wing Mini) |
| `09_motor_cap`, `10_motor_plate` | 1 + 1 | PETG is safer next to the motor |
| `11_horn_R`, `11_horn_L` | 1 + 1 | Through-the-surface horn: arm with 4 holes, foot pad, stem. Flat, pad up |
| `11_horn_backplate_x2` | **2** | Clamps the horn stem under the elevon. Flat side down |
| `15_servo_lid_R`, `15_servo_lid_L` | 1 + 1 | Flush lid over the servo pocket, with a slot for the servo arm. Flat side down, 15 % infill |
| `12_joint_key_x21` | **24** | 8 × 16 × 2 mm, flat. 21 needed |
| `13_belly_skid` | 1 | 1 mm shell. Stands on its long edge. PLA, or TPU for more grip and less noise |

### TPU – `out/stl/TPU/`

| File | Print | Notes |
|---|---|---|
| `14_hinge_link_x12` | **14** | 9.4 × 13 × 0.8 mm, flat. 12 needed. Strips cut from thin fibre-reinforced tape also work |

## 3. Print settings

### LW-PLA spiral vase (wings and winglets)

| Setting (Bambu Studio) | Value |
|---|---|
| Spiral vase | **On** |
| Slice gap closing radius (Quality → Precision) | **0.001 mm** – the rib slits are only 0.12 mm wide and the default of 0.049 closes them |
| Bottom shell layers | 3 |
| Layer height / line width | 0.24 mm / 0.42 mm |
| Filament preset (baked in) | Bambu PLA Aero: 220 °C, flow 0.6, fan 60–80 % – Bambu's own tuning for PLA Aero |
| Other LW-PLA (e.g. colorFabb) | Change the filament preset: about 240–250 °C, flow 0.50–0.55, fan 0–20 % (calibrate) |
| Bed | Textured PEI plate (baked in), 65 °C from the filament preset, glue stick for the tall parts |
| Speed | 40 mm/s outer wall, acceleration 2000–3000 mm/s² |
| Brim | 5 mm outer brim |

How it works: each rib is a 0.12 mm slit running from the underside up to 0.8 mm below the top skin.
The nozzle follows the skin, turns in along one side of the slit and back out along the other, which
leaves a double-wall rib. The spar tube, the key slots and the wire channel are connected to the
outside in the same way. You will see the rib lines on the underside. The top skin is unbroken except
for two hairlines: one from the servo pocket to the root (the wire channel) and one over each winglet key.

**Test piece first.** Slice `03_wing_inner_R` and print only the first 25 mm. Check that the ribs are
there, that the spar tube is round and takes the carbon tube, and that the two beads of each rib have
fused. If ribs are missing, the gap closing radius is still at its default.

Calibration (only needed with a different LW-PLA than Bambu PLA Aero): print a single-wall cube at
250 °C and lower the flow ratio until the wall measures 0.45–0.50 mm. Use that flow for all LW-PLA parts.

### LW-PLA normal mode (centre section, hatch)

1 wall, 2 top / 2 bottom layers, 3 % gyroid infill, 8 mm brim, outer wall 40 mm/s, acceleration limited
to 3000 mm/s², "avoid crossing walls" on, seam at the back. Hatch: 2 walls. The centre section is printed
as two pieces of 128 and 112 mm so that no tall, thin foam part has to survive the moving bed. This part will string more than the
wings; that is the price of the electronics bay and is cleaned up with a knife.

### PLA+ and TPU

| Part | Walls | Top/bottom | Infill |
|---|---|---|---|
| Nose | 2 | 3 | 21 % gyroid (nose weight) |
| Servo lids | 2 | 3 top / 2 bottom | 15 % gyroid |
| Skid, deck, FC plate, horns, backplates, keys | 3 | 4 | 100 % (all thin) |
| Motor cap, motor plate | 3 | 4 | 35 % gyroid |
| TPU hinge links | 2 | 5 top / 3 bottom | 100 % (Bambu TPU 95A preset; feed TPU from the external spool holder, not the AMS lite) |

## 4. Parts list

### Electronics

| Item | Spec | Notes |
|---|---|---|
| Video | DJI O4 Air Unit Lite | 30.5 × 30.5 mm board, M2 25.5 × 25.5 mm holes, 50 mm camera cable |
| Flight controller | **BetaFPV F405 AIO 2–4S 20 A** with your INAV servo target | ESC on board. 26 × 26 mm M2 holes. Check its 5 V BEC can supply two servos and the receiver |
| Alternative | SpeedyBee F405 Wing Mini + 20–30 A ESC | About 13 g heavier overall; the FC plate takes its 25.5 mm pattern too |
| Motor | 1404, 3800–4600 KV | Mount takes M2 on 9 × 9 up to 12 × 12 mm |
| Prop | 4 inch, e.g. 4 × 2.4 or 4 × 2.5 | Pusher: mount it so it blows backwards |
| Battery | Tattu 3S 750 mAh, 58 × 31 × 21 mm | Front edge 57–62 mm behind the nose face (see section 7) |
| Servos | 2 × EMAX ES9051 (19.7 × 8.3 × 23.2 mm, 4.1 g) | Any 4 g servo of this size; 2 × 150 mm extension leads |
| Receiver | ELRS nano or similar | |

### Hardware

| Item | Qty |
|---|---|
| Carbon tube Ø5 × 3 mm, **400 mm** (main spar – the only carbon part) | 1 |
| Magnets Ø5 × 2 mm (hatch) | 4 |
| M2 × 4 mm screws (motor to plate) | 4 |
| M2 × 8 mm self-tapping screws (plate to cap) | 2 |
| M2 × 5 mm self-tapping screws (FC to plate) | 4 |
| M2 × 8 mm screws + nuts, 1 mm spacers (O4 under the deck) | 4 |
| Steel pushrod Ø1.2–1.5 mm, ≈ 110 mm with Z-bends | 2 |
| Clear tape, 19–25 mm (leading edges; optional top hinge) | ≈ 1.5 m |
| Velcro strap 12 × 150 mm, adhesive velcro, foam tape | 1 set |
| Glue: medium CA (foam safe) and UHU Por; 5-min epoxy for the motor cap | |

## 5. Assembly

Dry-fit every step before gluing.

### Wings (do both sides)

1. **Join the panels.** Glue two joint keys upright into the top of the inner panel and one flat key
   into its elevon. Add glue to the face and push the outer panel on. The elevon is still attached to
   the wing by its top skin at this point, so everything lines up by itself.
2. **Winglet.** Two flat keys, glue the joint face.
3. **Cut the elevon free.** On the top surface, cut through the skin along the hinge line with a
   sharp knife – the V-groove underneath guides the blade. At each end of the elevon there is a 1.5 mm
   wide notch in the trailing edge: make two cuts across the chord, one along each edge of the notch,
   from the hinge to the trailing edge and through both skins, and remove the 1.5 mm strip. The hinge
   is swept, so the end faces move sideways as the elevon deflects; this gap keeps them from rubbing
   up to about ±30°. Sand the two top edges along the hinge until there is a gap of about 1 mm.
   Check that the elevon swings freely to ±20° before fitting the hinge links.
4. **Hinge.** Glue six TPU links into the slots in the elevon (three per panel, directly under the top
   skin), then into the matching slots in the wing. The bevel under the hinge gives the down-travel.
   A strip of tape along the top works instead of, or as well as, the links.
5. **Horn.** The slot in the top of the elevon has a thin floor (the bottom skin – vase mode cannot print
   a hole straight through). Push a knife through the floor to open it. Push the horn stem through from
   the top, pad on the skin and holes forward over the hinge line. Slide the backplate onto the stem
   from below, glue horn, stem and backplate with CA and trim the stem flush. The horn now clamps both
   skins instead of hanging on the top skin alone. Use the second hole from the top to start.
6. **Servo.** Centre it with a servo tester. Lay it flat in the pocket with the output shaft towards
   the wing tip and the arm pointing up. Push the lead through the channel until it comes out of the
   root – it is an 8.6 × 3.6 mm slot, so a standard servo plug passes. Fix the servo with a few drops
   of hot glue.
7. **Servo lid.** Put the arm on the servo first, then lower the lid straight down over it: the arm
   comes up through the 18 × 6 mm slot, which leaves room for about ±40° of travel. The lid sits flush
   in the pocket opening on top of the servo. Hold it with two strips of clear tape so the servo stays
   accessible. Then hook the pushrod into the arm.
8. **Leading edge.** Run a strip of clear tape along the leading edge of both panels. The skin is a
   single foamed wall and this is what stops dents.

### Centre section

9. **Centre section.** Glue three flat keys into the front piece and push the rear piece on with glue on
   the face. Then glue two flat keys into the front face and push the nose on.
10. **Spar.** Slide the 400 mm tube through until 140 mm sticks out each side and glue it in the centre
   section.
11. **Skid.** Glue the belly skid under the centre line with UHU Por so it can be replaced.
12. **Motor.** Epoxy the motor cap into the square socket at the tail, notch up. Screw the motor to
    the motor plate from behind (4 × M2 × 4), then the plate to the cap (2 × M2 × 8). Lay the motor
    wires in the open trough on top of the pod and cover it with tape.
13. **Hatch.** Glue two magnets into the pockets behind the bay and two into the hatch (check polarity).

### Gluing on the wings

14. Glue three flat keys into each side of the centre section.
15. Feed the servo lead through the slot in the side of the body into the bay.
16. Put medium CA on the root face and on the spar, then slide the wing onto the spar and keys until the
    root sits flat against the body. Keep glue off the last 1.5 mm behind the hinge so the elevon stays
    free. Hold it for a minute and check that both wings sit at the same angle seen from the front.

The spar is glued through the body and into both wings, and each root has three keys, so no tape is
needed at the root.

## 6. Electronics installation

Order in the bay from the nose: camera → O4 Lite (under the deck) → battery (on the deck) → flight
controller.

1. **Camera.** Push the O4 Lite camera into the nose pocket until its front sits about 3 mm **behind**
   the nose face, and fix it with hot glue or foam tape. The PLA lip then takes a nose-first landing
   instead of the lens. The pocket is 12.8 × 16.9 mm; sources disagree on the exact camera size, so
   measure yours first (`CAM` in `cad/angelwing_params.py`).
2. **O4 Lite.** Screw the air unit to the **underside** of the battery deck (25.5 mm pattern, 1 mm
   spacers). Drop the deck onto the two ledges in the bay and tack it with two dots of UHU Por.
3. **Flight controller.** Screw the AIO to the FC plate (the slotted holes take 26 and 25.5 mm) and
   stick the plate to the bay floor with foam tape. The receiver goes beside or behind it.
4. **Battery.** Velcro on the deck plus the strap through the two slots.
5. **Antennas.** Stand the O4 antenna upright against a bay wall; tape the receiver antenna flat under
   one wing, away from the carbon spar.

**Cooling.** Air enters through the two slots beside the camera, is forced through the tunnel between
bay floor and battery deck directly over the O4 Lite, then rises past the flight controller and leaves
through the three slots in the hatch. Keep the tunnel and the slots free of wires. On the ground there
is no airflow: do not leave the air unit powered for more than a minute or two without a fan.

## 7. Centre of gravity and setup

- **CG: 161 mm behind the flat nose face**, marked by the two bumps on the underside 50 mm either side
  of the centreline. Balance on two fingertips on the bumps, battery in, hatch on.
- Usable range for first flights: 157–163 mm. Never further back than 165 mm.
- The Tattu pack is 21 mm high and only fits under the hatch with its front edge 57–62 mm behind the nose
  face. With the AIO and the nose at 21 % infill, the calculated CG is 161 mm with the battery at 58 mm.
  If your model comes out tail-heavy with the battery at 57 mm, add weight in the nose; do not fly it
  tail-heavy. With the Wing Mini + ESC instead, print the nose at about 15 % infill.
- Elevons: **start neutral, no up-reflex.** The airfoil is reflexed and the wing has 2.5° washout.
- INAV mixer: start with pitch 60 %, roll 30 %. The elevons are large and roll is sensitive.
- Check that the elevons move the right way in MANUAL and that stabilisation corrects the right way in
  ANGLE before the first launch.
- Launch: level or slightly nose-up throw at ≈ 70 % throttle, or INAV auto-launch.

## 8. Estimated weights

| Group | g |
|---|---|
| Nose (PLA, 21 % infill – includes about 6 g of nose weight) | 31 |
| Centre front + rear, hatch | 51 |
| Wing panels (4) and winglets (2), vase mode | 65 |
| Skid | 4 |
| Other small PLA / TPU parts, servo lids, joint keys | 21 |
| **Printed total** | **≈ 170** |
| Electronics (BetaFPV F405 AIO), motor, prop, servos | 48 |
| Carbon, hatch magnets, screws, glue, tape | 27 |
| Battery (Tattu 3S 750) | 68 |
| **Flying weight** | **≈ 313** |

Printed weights are Bambu Studio's filament figures with the Bambu PLA Aero preset. Because the nose
carries ballast to reach the CG, weight saved behind the CG counts double and weight saved ahead of it
is mostly put back as nose weight.

Run `.venv/bin/python cad/massprops.py` for the full table and the battery position it implies.
Weigh your printed wings: an inner panel should be about 17 g, an outer panel about 12 g. Much more
means the LW-PLA is not foaming enough.

## 9. What to check on your own parts

- Vase-mode test piece (section 3) before printing all six wing parts.
- Camera pocket size against your O4 Lite camera.
- Mounting pattern of your exact flight controller (plate takes M2 at 25.5 and 26 mm).
- Your battery's height: the bay is laid out for the 21 mm Tattu pack at 57–62 mm from the nose face.
- Motor bolt pattern (slots cover 9 × 9 to 12 × 12 mm, M2).
- The airfoil is a custom reflexed section, not a published one, and the neutral point is a planform
  estimate. Keep the CG at 161 mm or slightly forward until it has flown.
