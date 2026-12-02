"""Hardware envelopes and layout constants shared by the CAD build, mass model and viewer (mm)."""
import geom as G

CAM = dict(w=12.4, h=16.5, d=13.5)             # O4 Lite camera module (W x H x depth)
O4 = dict(l=30.5, w=30.5, h=6.0, x0=30.0)       # O4 Lite air unit, M2 25.5 x 25.5
BAT = dict(l=58.0, w=31.0, h=21.0, x0=58.0)     # Tattu 3S 750 mAh, 58 x 31 x 21 mm
FC = dict(l=37.0, w=26.0, x0=120.0)             # BetaFPV F405 AIO (26 mm) or SpeedyBee F405 Wing Mini (25.5 mm)
SERVO = dict(l=28.5, w=23.5, t=8.7)             # EMAX ES9051 lying flat, incl. ears
M2_PATTERN = 25.5
FC_PATTERNS = (25.5, 26.0)                      # FC plate holes are short slots that take both
SPAR = dict(x=212.0, z=0.6, d=5.0, half=200.0)  # 5 mm CF tube, 400 mm
PIN = dict(x=142.0, z=1.1, d=3.0, y0=35.0, y1=95.0)   # 3 mm CF rod, 60 mm, one per side
NPIN = dict(y=27.0, d=3.0, x0=55.0, x1=85.0)    # nose alignment pins, 3 mm CF rod, 30 mm
WPIN = dict(d=2.0, half=10.0)                   # winglet pins, 2 mm CF rod, 20 mm
FIT = 0.3                                       # diametral clearance for rods in LW-PLA
POD = dict(x0=222.0, x1=G.XTE, r=14.0, z=2.0)
SKIN = 1.6                                      # bay floor thickness
HATCH_T = 2.0
HEX_H = dict(tf=8.0, x0=28.0, x1=172.0, tr=192.0, w=20.0)    # hatch outline
HEX_U = dict(tf=12.0, x0=30.0, x1=158.0, tr=176.0, w=18.0)   # upper bay (battery level)
HEX_L = dict(tf=14.0, x0=30.0, x1=158.0, tr=174.0, w=16.0)   # lower bay (O4 / FC level)
MAGNETS = [(181.0, 7.0), (181.0, -7.0)]         # 5 x 2 mm
DECK = dict(x0=30.3, x1=120.0, t=1.6)
SERVO_POCKET = dict(x0=179.0, y0=108.0)
HORN_Y = 134.0
Y_SPLIT = 165.0                                 # inner / outer wing panel joint
KEY = dict(w=8.0, l=16.0, t=2.0, fit=0.3)       # printed alignment key, half its length in each part
SPLIT_KEYS_X = (195.0, 250.0)                   # upright keys in the inner / outer wing joint
NOSE_KEYS_Y = (30.0,)                           # flat keys in the nose / centre joint (each side)
SLIT = 0.12                                     # width of the vase-mode slits (ribs, keyholes)
TOP_SKIN = 0.8                                  # skin left above a slit: must stay well above one line width (0.42)
X_MID = 198.0                                   # centre section is printed as a front and a rear piece
MID_KEYS_Y = (-32.0, 0.0, 32.0)
RIB_A = dict(slope=0.9, c0=100, c1=300, step=60)     # ribs running along the sweep:  x = c + slope * (y - 60)
RIB_B = dict(slope=-0.5, c0=150, c1=480, step=65)    # crossing ribs
HINGE_S = (12.0, 48.0, 84.0, 122.0, 155.0, 186.0)   # TPU hinge link positions along the hinge line
HINGE_LINK = dict(l=13.0, w=9.4, t=0.8)
SKID = dict(x0=45.0, x1=225.0, w=9.0, t=1.0)
ROOT_KEYS_X = (125.0, 190.0, 240.0)             # flat joint keys in the glued wing root (each side)
HORN_STEM = dict(u0=8.3, u1=15.7, t=2.0)        # horn stem through the elevon: x from the hinge line, thickness
HORN_BACK = dict(t=1.2, margin=3.0, w=10.0)     # backplate under the elevon that clamps the stem
SERVO_LID = dict(drop=1.2, gap=0.2, edge=0.2, arm_y=23.5, arm_x=8.0, slot=(18.0, 6.0))
# flush PLA lid over each servo pocket: the pocket is 'drop' deeper than the servo needs, the lid's top is the wing
# skin, its bottom is flat. The servo arm comes up through a slot of slot[0] (chordwise swing) x slot[1] mm,
# centred arm_x behind and arm_y outboard of the pocket corner.
END_GAP = 1.5                                   # strip removed at both elevon ends (swept hinge: the end faces move sideways)
