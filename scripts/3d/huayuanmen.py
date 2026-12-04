"""Parametric 3D reconstruction of the Garden Gate (花园门), Huanghuazhen garden,
Xiyang Lou, Changchun Yuan.

Basis: 《西洋楼二十景》 plate 4 "花園門北面" (1786, public domain), measured on the
Palace Museum album scan (Commons "圆明园铜版画册-2.jpg", 4949x2922 px).
Every elevation dimension below is an engraving pixel reading (PX_*) times one scale
factor K. K is NOT documented anywhere: it comes from the horizon-line estimate
(painter's eye at 1.55 m on the gate's ground plane), giving a 4.0 m gate width with a
plausible range of 3.5-4.7 m. Depths (projection, wall thickness) cannot be read from a
perspective engraving and are estimates (EST_*). The south face is not depicted and is
mirrored from the north face (inference). Materials are flat colours made here; the
engraving is monochrome, so all colours are inferred.

Coordinates: metres, Blender Z-up, +Y = north, +X = east, origin at the centre of the gate
threshold. The documented north face looks toward +Y.

Run (Blender 4.5 LTS):
  blender -b --factory-startup --python scripts/3d/huayuanmen.py -- --out <dir> [--samples 96] [--no-render]
Outputs in <dir>: huayuanmen.glb, huayuanmen-{hero,front,side,oblique}.webp, huayuanmen-thumb.webp
"""

import argparse
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Measurements (album_2.jpg pixels; gate axis x=2475, threshold centre line y=2064)
# ---------------------------------------------------------------------------
K = 0.00471  # m per px at the gate plane; horizon-line estimate, see module docstring
AXIS_X, BASE_Y = 2475, 2064
FAIR_TOL_PX = 1.0     # smooth_line keeps a faired curve within this many album px of every measured point
FAIR_PIN = 1e8        # weight pinning a faired curve's ends to the measured ends
PRISM_CREASE = math.radians(20)   # prism walls turning more than this between samples stay a crisp edge
FLAT_FACES = "flat_faces"   # object property: a smooth-shaded part whose faces are all still flat (a prism)


def hx(px_x, axis=AXIS_X):
    """Horizontal engraving pixel -> metres from the gate axis (absolute)."""
    return abs(px_x - axis) * K


def vz(px_y):
    """Vertical engraving pixel -> metres above the threshold line."""
    return (BASE_Y - px_y) * K


# Horizontal stations, measured (left half, mirrored; symmetry check passed within 6.2 %).
X_OPEN = hx(2294)        # door opening half width (frame inner line)
X_FRAME = hx(2232)       # door-frame pilaster outer edge (sunk panel 2248-2281, see FRAME_PANEL)
X_COL = hx(2129)         # column centre
R_COL = 50 * K / 2       # column shaft radius
X_BODY = hx(2056)        # gate body outer edge (side walls start here)
X_LION = hx(2105)        # lion pedestal centre
X_BLOCK = hx(2290)       # small stone block centre at the door jamb

# Vertical stations, measured.
Z_THRESHOLD = vz(2058)
Z_LEAF_TOP = vz(1640)
# Transom over the leaves, top down: (y top px, y bottom px, half-depth m). Fillet, a hatched
# (shaded, so set back) band, a bright projecting torus, a fascia, a vertically hatched frieze,
# a fillet and a plain band. Lines read off the engraving; depths are estimates.
TRANSOM = [(1598, 1601, 0.11), (1601, 1609, 0.09), (1609, 1615, 0.12), (1615, 1620, 0.10),
           (1620, 1628, 0.085), (1628, 1631, 0.10), (1631, 1640, 0.095)]
# Moulded frame round the tympanum carving, between the engraved lines at r 157 and 165 px.
R_TYMPANUM_FRAME = (157 * K, 165 * K)
Z_TRANSOM_TOP = vz(1598)
Z_COL_CAP = (vz(1535), vz(1487))
Z_CORNICE = (vz(1380), vz(1337))
# Crowning cartouche (traced in huayuanmen_crown.json): ball centre row and radius (fitted to its
# outline, x 2464-2502, y 950-988) and the neck under it as (row, half-width px) from the top.
CROWN_BALL = (969, 19)
CROWN_NECK = [(986, 6), (990, 5), (994, 7)]
EST_CROWN_HALF_THICK = 0.10   # the slab's depth is not drawn; about the ball's radius
Z_WALL_TOP = vz(1556)
Z_COPING_BOTTOM = vz(1597)
# The lions stand in front of the gate, so their base sits lower in the picture than the
# threshold line; heights are taken from their own base line (y 2115).
H_LION_PEDESTAL = (2115 - 1985) * K
H_LION = (1985 - 1862) * K
Z_BLOCK_TOP = vz(1948)
WALL_PANEL_PITCH = 425 * K   # right-wall panel spacing (3112/3537/3962 px on the moulding)
X_FIRST_PANEL = hx(3125)  # first panel's frame centre (x 2964-3285 px)

# Arch zone. The engraved archivolt lines were fitted as circles on both flanks at once: centre
# x 2477.2, y 1587.3. Half-widths below are taken about that centre, so the 2 px offset from
# AXIS_X drops out of the symmetric model.
ARCH_C_PX = 2477.2
Z_ARCH_C = vz(1587.3)
Z_ARCHIVOLT_FOOT = vz(1631)   # the legs stand on the impost cap
# Archivolt profile, inside to outside: (radius px, projection m). The radii are the engraved
# lines: inner fillet from the opening edge (X_OPEN) to 194, fascia 196-224, a torus between
# quirks at 225 and 240, outer fillet to 251, edge at 253. Projections are estimates.
ARCHIVOLT = [(X_OPEN / K, 0.035), (194, 0.035), (195.5, 0.05), (224, 0.05), (225, 0.044),
             (226.5, 0.05), (229, 0.062), (232, 0.067), (235, 0.062), (237.5, 0.052), (239.5, 0.044),
             (241.5, 0.055), (251, 0.055), (253, 0.042)]
# Impost under each leg, top down: (y top, y bottom, inner and outer half-width at the top, the
# same at the bottom, projection m); cap, two fasciae, a bell narrowing downward, the door-frame
# cap and a fillet. Half-widths in px about the arch centre; projections are estimates.
IMPOST = [(1631, 1640, 180, 253, 180, 253, 0.09), (1640, 1650, 185, 245, 185, 245, 0.07),
          (1650, 1660, 182, 247, 182, 247, 0.075), (1660, 1680, 181, 247, 194, 239, 0.05),
          (1680, 1690, 175, 251, 175, 251, 0.085), (1690, 1700, 181, 245, 181, 245, 0.06)]
Z_FRAME_TOP = vz(1700)
# Door-frame pilaster below the impost: a sunk panel x 2248-2281, y 1703-2005, standing on a
# plinth from the threshold up to y 2012 that is 6 px wider outward. The pier between the
# pilaster and the column is plain wall on the engraving.
FRAME_PANEL = ((2248, 2281), (2005, 1703))
Z_FRAME_PLINTH = vz(2012)
X_FRAME_PLINTH = hx(2226)
# Raised centre of the main cornice: flat out to 177 px from the axis, then a straight rake
# (slope 0.58, from both flanks) into an arc of radius 205 px over the crown. The bent part
# keeps a normal thickness of 37 px, i.e. about the flat cornice's 43 px measured vertically.
CORNICE_BREAK = 177 * K
CORNICE_RAKE = 0.58
CORNICE_R = 205 * K
CORNICE_T = 37 * K
# Spandrel panels: straight outer side 264.7 px from the arch centre (left 2211-2218, right
# 2742 mirrored), top y 1404, bottom y 1568, inner side on a 255.5 px arc just clear of the
# archivolt. Double rim: outer band 3 px, groove 1.5 px, inner band 2 px.
SPANDREL_X = 264.7 * K
Z_SPANDREL = (vz(1568), vz(1404))
R_SPANDREL = 255.5 * K
# The sprig carved in the field (huayuanmen_relief.py "spandrel", top-left corner of its box);
# moved by the arch centre's offset from AXIS_X, as the panel itself is placed about the arch centre.
SPANDREL_RELIEF_PX = (2209 - (ARCH_C_PX - AXIS_X), 1400)

# Attic. Its left and right edges were measured together (finial balls 2326/2640, eave ends
# 2274/2694, eave arch), which puts the upper part's axis at about x 2482, 7 px right of AXIS_X
# (the scan is slightly tilted); lines read on the left only are taken about ATTIC_AXIS_PX.
ATTIC_AXIS_PX = 2482
# Eave: the top line is flat at y 1134.5 and rises over the centre in a segmental arc to y 1085.
# Every lower line also runs flat and then arches, with its own crown; the break moves inward
# with depth (top line 105 px from the axis, underside 92 px). Profile lines top down as (px
# below the top line where flat, px below it at the crown, end half-width px): fluted band, cyma
# flaring out to the corona, corona, its soffit, cove, bottom fillet. The ends return the
# profile, so each line's front projection is taken equal to its measured overhang at the ends.
EAVE_TOP_PX, EAVE_CROWN_PX = 1134.5, 1085
EAVE_BREAK_PX = (105, 92)
EAVE_PROFILE = [(0, 0, 209), (8.5, 7.5, 209), (17.5, 13, 217), (21.5, 16, 217), (21.5, 16, 201),
                (35.5, 27, 193), (42.5, 36, 193)]
# Attic body: a field framed by a raised band about 19.5 px wide. The band's outer edge (the
# attic's outline against the sky) and its inner edge, left side, top down. At the foot the
# band sweeps out under the outline and curls up into a volute. Measured row by row on the left
# volute (user review 2026-11-28: it read as a blob with a ring): its outer edge runs on from the
# band's inner (lower) edge, round the left, over the top and down the right of the eye into the
# outline's foot. A raised strip about 5 px wide runs along the band's lower edge into the volute
# and winds in to the eye: its outer line follows the volute's edge to 270, then spirals on past
# a full turn to the centre, and its inner line spirals in to the centre by 315 (darkness peaks
# sampled every 15 degrees round the eye; the eye is where the two lines meet, with no ring).
# Radii in px at angles from straight down, turning outward and up (90 left, 180 up, 270 right).
# At the top the band stops 97 px from the axis, where the field rises under the arched eave.
ATTIC_FACE_HALF_W_PX = ATTIC_AXIS_PX - 2292.7
# The outline was first read too far out low down (2280 at row 1275, then a flat run along row
# 1304 into the volute: a hard corner, user review 2026-11-28). Re-measured as the darkness peak
# of its thin line, row by row on the left side and on the mirrored right side (6 rows lower by
# the scan's tilt), averaged: it bends ever faster and runs into the volute at a point, where the
# volute's edge leaves it up and back round the eye (the shadowed channel between the turns).
ATTIC_OUTLINE = [(2292.7, 1177), (2292, 1192), (2290, 1204), (2287, 1220), (2283, 1236), (2279, 1252),
                 (2272, 1268), (2261.5, 1284), (2252.5, 1296), (2246, 1300.8), (2238.9, 1303.3)]
ATTIC_BAND_INNER = [(2310, 1197), (2311, 1223), (2307, 1250), (2299, 1275), (2287, 1295),
                    (2270, 1312), (2252, 1322), (2240, 1323)]
ATTIC_BAND_END_PX = 2385
ATTIC_VOLUTE = (2216.5, 1296)
ATTIC_VOLUTE_OUTER = [(0, 25), (45, 22.5), (90, 19.5), (135, 17), (180, 15), (225, 13.6), (270, 12.8),
                      (279, 14.5), (288, 23.5)]
ATTIC_VOLUTE_TIP = 288          # angle where the outline meets the volute's edge (its last point)
ATTIC_STRIP_OUT = [(270, 12.5), (285, 11.5), (300, 11), (315, 10), (330, 8.5), (345, 8), (360, 7),
                   (405, 6.5), (450, 5.5), (495, 4.5), (540, 4)]
ATTIC_STRIP_IN = [(0, 20.5), (45, 18), (90, 15.3), (120, 13.5), (135, 12.5), (165, 10.5), (180, 10),
                  (210, 9.5), (240, 8.5), (255, 7.5), (270, 6.5), (285, 5.5), (300, 4), (315, 3)]
ATTIC_STRIP_W = 4.5             # strip width along the band's lower edge, px
EST_VOLUTE_ROLL = 0.012         # the rolled strip stands this far proud of the band (estimate)
# The strip's face is rounded over (user review 2026-11-30: the curl read as one solid with a
# shallow groove; the album draws a light band between its outer edge and a parallel inner line,
# whose radii the model's strip already matches within 1 px). A half-round crown this high sits
# on the strip, inset ATTIC_CROWN_INSET of its width from each edge so the edges stay crisp; past
# 315 degrees, where the strip's inner line has reached the eye, the crown is ATTIC_CROWN_TIP_W
# px wide and narrows into the eye.
EST_VOLUTE_CROWN = 0.012
ATTIC_CROWN_INSET = 0.08
ATTIC_CROWN_TIP_W = 7.0
ATTIC_CROWN_U = (-1, -0.7, 0, 0.7, 1)   # crown cross-section samples, outer edge to inner
ATTIC_CROWN_EASE_PX = 6.0                # the crown rises from nothing over this length at each end
ATTIC_FIELD_SINK = 0.025      # field set back behind the band (estimate)
# Corner finials, 157.5 px either side of the axis, standing on the eave. Square block, bevel and
# plinth, then a round collar and neck, as (y px, half-width px) bottom up; ball radius 15 px
# centred at y 1093.
X_FINIAL = 157.5 * K
FINIAL_SQUARE = [(1137, 22), (1124, 22), (1121, 17), (1121, 16.5), (1116, 13)]
FINIAL_ROUND = [(1117, 12.5), (1114, 12.5), (1113, 9), (1106, 9), (1105, 7), (1100, 7)]
FINIAL_BALL = (1093, 15)
# Column ressaut, measured on the left column. The left column leans in the engraving (shaft
# centre 2133 at its top, 2127.5 at y 1860; the right one stands upright at 2821), so the parts
# above it are measured about RESSAUT_PX, the common centre of the pilaster, the console and the
# capital's echinus (all within 1 px). The scan is turned about 0.4 degrees (the axis is 2475 at
# the ground, 2477 here, 2478 at the pediment), so the ressauts' half-span is taken about the
# local axis: left 2136 and right 2821 give 342.5 px, a little inside the columns' feet (X_COL)
# as the engraved columns lean in; this keeps the pediment volutes 39 px inside the ressaut
# centres, as engraved. Rows are (y top, y bottom, outer px, inner px); inner None means the
# mirror of outer about RESSAUT_PX.
RESSAUT_PX = 2136
RESSAUT_HALF_SPAN = 342.5
RESSAUT_PILASTER = (2085, 2187)       # pilaster behind the column, from the ground to the abacus
RESSAUT_FRIEZE = (1378, 1471)         # the pilaster's continuation between abacus and cornice
PILASTER_CAP = (1520, 1535, 2079, 2194)
# Cornice over the column, top down: fascia, shaded cove, fascia, shaded cove, fillet, deep cove
# under the soffit. Each layer's return at the outer end shows its projection beyond the frieze.
RESSAUT_CORNICE = [(1336, 1342, 2052, None), (1342, 1351, 2060, None), (1351, 1357, 2063, None),
                   (1357, 1363, 2067, None), (1363, 1366, 2072, None), (1366, 1378, 2080, None)]
# Abacus over capital and pilaster (its inner end also covers the pier strip at 2187-2196);
# projection beyond the column's front as the outer return beyond the pilaster (2085).
ABACUS = [(1471, 1478, 2072, 2207), (1478, 1487, 2081, 2198)]
# Console on the frieze: a pedestal (base, body, under-cap, cap, bottom up) and a bell rising from
# it to the soffit; its three leaves are a traced relief (huayuanmen_console.json) on the bell's
# front, placed like every part col_x places.
CONSOLE_PEDESTAL = [(1466, 1470, 2094, 2178), (1452, 1466, 2108, 2164), (1447, 1452, 2104, 2168),
                    (1440, 1447, 2097, 2175)]
# The body (second row) is a bowl: (y px, half-width px), its left outline read row by row.
CONSOLE_PEDESTAL_BOWL = [(1452, 32.5), (1455, 31), (1458, 29.5), (1461, 27.8), (1464, 26.4), (1466, 26)]
# (y px, half-width px), the left outline read row by row (user review 2026-11-28: the leaves
# were fat drops on a bell rolled 7 px at each side; the leaves reach to 4 px of its edge).
CONSOLE_BELL = [(1381, 33), (1386, 35.5), (1390, 37), (1410, 37), (1415, 36), (1420, 34), (1425, 30.5),
                (1430, 29), (1436, 28), (1440, 28)]
CONSOLE_BELL_ROUND = 4                 # px the bell's sides roll in over
CONSOLE_RELIEF_PX = (2098, 1386)       # top-left of the "console" relief (huayuanmen_relief.py)
# Capital (y px, radius px) about the column axis, bottom up: astragal, a band of beads, the
# echinus carved with eggs; then the abacus.
# Under the beads a round torus (1521-1534), and over the eggs a plain band 1487-1494.5 narrower
# than the echinus (self-check 2026-11-28 on an edge overlay of the render on album_2: the abacus
# reached down to 1491 with no band, so the eggs sat 4 px low; the torus was a flat plate).
CAPITAL = [(1535, 25), (1534, 28), (1532.5, 31), (1530.5, 33), (1527.5, 34), (1524.5, 33.5), (1522.5, 31.5),
           (1521, 30), (1512, 30), (1510, 33), (1500, 36), (1494.5, 36), (1494.5, 33.5), (1487, 33.5)]
# Beads are ovals 7 px wide and 9 tall; each egg sits in a thin shell (a U-shaped rim rising to the
# egg's top) and a small drop hangs below where neighbouring shells meet (user review 2026-11-28:
# round beads and bare eggs did not match).
CAPITAL_BEADS = (1516.5, 30, 3.6, 4.6)   # y, centre radius, half-width, half-height (px)
CAPITAL_EGGS = (1501, 33, 4, 5.5)        # y, centre radius, half-width, half-height (px)
CAPITAL_SHELL = (35, 6.6, 7.2, 0.7)      # shell: radius it runs at, half-width, half-height, tube radius (px);
                                         # 8 shells over 200 degrees nearly touch, as in the album
CAPITAL_DROP = (1509.5, 35, 1.5, 2.2)    # drop: y, radius it hangs at, half-width, half-height (px)
# Depths (estimates): the frieze stands 4 cm behind the column's front, the console's pedestal
# body is flush with it, the bell 2 cm behind.
EST_FRIEZE_BACK, EST_BELL_DEPTH = 0.04, 0.035

# Broken pediment over each column: a raking cornice that rises inward from a point on the main
# cornice and curls into a volute, over a sunk triangle. Measured on the left piece; the volute
# ring centres (2174.5 / 2781.5) put its axis at 2478. The cornice's lines from the top: the
# cyma's top (A) and bottom (B), the corona's bottom (C), a shaded cove down to D, a fillet down
# to E, then the sunk triangle, closed on the right by a stem under the volute. Neck lines as
# (x, y) px from the point inward; on the volute each line is a radius per angle (degrees as
# polar_path reads them) about PED_VOLUTE; the corona's face carries the volute disc.
PED_AXIS_PX = 2478
PED_VOLUTE = (2174.5, 1270)
PED_DISC_R, PED_EYE_RING_R, PED_ROSETTE_R = 19.5, 13, 9
PED_BASE_PX = 1338          # 1 px into the main cornice's top (1337)
PED_POINT_X = 2076
PED_NECK = {
    "A": [(2074, 1322), (2077, 1319.5), (2085, 1315), (2090, 1311), (2095, 1307), (2100, 1301),
          (2105, 1295), (2110, 1289), (2115, 1283), (2120, 1275), (2125, 1269), (2130, 1262), (2135, 1256),
          (2140, 1252), (2145, 1247), (2150, 1245), (2155, 1243)],
    "B": [(2077, 1324.5), (2083, 1322), (2090, 1318), (2095, 1314), (2100, 1310), (2105, 1304), (2110, 1298),
          (2115, 1291), (2120, 1284), (2125, 1277), (2130, 1270), (2135, 1265), (2140, 1259), (2145, 1254),
          (2150, 1250), (2155, 1248), (2160, 1246)],
    "C": [(2076, 1333), (2090, 1333), (2097, 1332), (2100, 1331), (2105, 1327), (2110, 1323), (2115, 1317),
          (2120, 1312), (2125, 1305), (2130, 1300), (2135, 1292), (2140, 1286), (2145, 1282), (2150, 1276),
          (2155, 1273)],
    "D": [(2113, 1338), (2115, 1335), (2120, 1332), (2125, 1328), (2130, 1323), (2135, 1316), (2140, 1308),
          (2145, 1300), (2150, 1294), (2155, 1289), (2160, 1285)],
    "E": [(2130, 1338), (2135, 1332), (2140, 1326), (2145, 1321), (2150, 1314), (2155, 1306), (2160, 1298),
          (2165, 1292), (2170, 1288)],
}
PED_SPIRAL = {"A": [(144.2, 33.3), (150, 32.5), (180, 29), (210, 27), (240, 26.5), (270, 26.5), (300, 26.5),
                    (330, 20)],
              "B": [(148.9, 28), (180, 24), (210, 22.5), (240, 22.5), (270, 20.5), (285, 19.5)]}
# The stem is the album's narrow leg under the eye: a lit left arris at 2172 and its shaded face
# to 2183 (column darkness profiles every 5 rows, 1291-1321; it was 2173-2185).
PED_STEM_PX = (2172, 2183)
# Faces set back from the cyma's front (estimates): corona, fillet and stem, sunk triangle, and the
# narrow fillets under lines B and D. User review 2026-11-30 ("not enough detail"): the album's
# triangle between the bands and the leg is a deep dark recess (it was 0.14 m, a flat mid-grey
# face), and lines B and D are doubled by a narrow fillet below each (cross-band darkness
# profiles at x 2100-2130: B is darker than A, D is a dark line with a shaded tail).
PED_SET_BACK = {"corona": 0.02, "fillet": 0.08, "stem": 0.08, "triangle": 0.22,
                "fillet_B": 0.01, "fillet_D": 0.065}
PED_FILLET_PX = 2.5         # narrow fillet under lines B and D, px down from the line
# The cove between C and D is a cavetto tucked under the corona: a soffit facing down under C,
# curving to an upright face at D. The album shows a dark strip about 5 px deep under C fading
# toward D (the same profiles); a flat face 0.03 m behind the corona read as one plain band.
# The rings are packed under C, where the soffit turns fastest.
PED_COVE_SET_BACK = (0.09, 0.05)   # set back under C and at D (estimates)
PED_COVE_RINGS = (0, 0.05, 0.15, 0.3, 0.5, 0.75, 1)   # height fractions from C down to D

# Estimates (not readable from the engraving).
EST_BODY_HALF_DEPTH = 0.45   # gate body projects 0.15 m beyond the wall faces
EST_WALL_HALF_THICK = 0.30
EST_WALL_LENGTH = 10.0       # wall runs off both edges of the engraving; length is illustrative
EST_ATTIC_HALF_DEPTH = 0.35
EST_COL_OFFSET = R_COL + 0.06  # column stands just in front of the pier face

GF = EST_BODY_HALF_DEPTH

# ---------------------------------------------------------------------------
# Materials: (base colour sRGB, roughness). Inferred: white marble for carved stone,
# pink-grey lime plaster for wall fields (the convention used for the other Xiyang Lou
# entries), bronze doors after the uncited "黄铜雕花门两扇" description.
# ---------------------------------------------------------------------------
MATERIALS = {
    "marble": ((0.84, 0.82, 0.77), 0.5),
    "plaster": ((0.80, 0.72, 0.69), 0.85),
    "bronze": ((0.47, 0.34, 0.18), 0.4),
    "paving": ((0.63, 0.62, 0.59), 0.9),
    "pebble": ((0.47, 0.45, 0.41), 0.95),
    "grass": ((0.24, 0.34, 0.15), 0.95),
}
METALLIC = {"bronze": 0.85}


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_materials():
    mats = {}
    for name, (rgb, rough) in MATERIALS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in rgb], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = METALLIC.get(name, 0.0)
        mats[name] = m
    return mats


# ---------------------------------------------------------------------------
# Mesh helpers (bmesh only, no operators, so the build is fast and deterministic)
# ---------------------------------------------------------------------------
class Builder:
    def __init__(self, collection, mats):
        self.col = collection
        self.mats = mats
        self.count = 0
        self.section = "part"
        self.relief_meshes = {}

    def _add(self, mat, bm, smooth=False, crease=math.radians(40)):
        self.count += 1
        if smooth:  # keep caps and creases crisp (faces meeting at over crease) while curves shade smoothly
            for e in bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0) > crease:
                    e.smooth = False
        me = bpy.data.meshes.new(f"{self.section}.{mat}.{self.count}")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = smooth
        me.materials.append(self.mats[mat])
        obj = bpy.data.objects.new(me.name, me)
        self.col.objects.link(obj)
        return obj

    def box(self, mat, x0, x1, y0, y1, z0, z1):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal(
            (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1))
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
        return self._add(mat, bm)

    def rotated_box(self, mat, center, size, angle_y):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        m = Matrix.Translation(center) @ Matrix.Rotation(angle_y, 4, "Y") @ Matrix.Diagonal((*size, 1))
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
        return self._add(mat, bm)

    def cylinder(self, mat, center, radius, depth, axis="Z", segments=24, radius_top=None):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius,
                              radius2=radius if radius_top is None else radius_top, depth=depth)
        rot = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"),
               "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
        bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
        return self._add(mat, bm, smooth=True)

    def ellipsoid(self, mat, center, radii, segments=20):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=1.0)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*radii, 1)),
                            verts=bm.verts)
        return self._add(mat, bm, smooth=True)

    def lathe(self, mat, center, profile, segments=32, phase=0.0):
        """Revolve a closed (radius, z) profile (starting and ending on the axis) around Z.
        segments=4 with phase=pi/4 gives a square block whose half-width is radius / sqrt(2)."""
        bm = bmesh.new()
        rings = []
        for s in range(segments):
            a = 2 * math.pi * s / segments + phase
            rings.append([bm.verts.new((center[0] + r * math.cos(a), center[1] + r * math.sin(a),
                                        center[2] + z)) for r, z in profile])
        for s in range(segments):
            r0, r1 = rings[s], rings[(s + 1) % segments]
            for i in range(len(profile) - 1):
                quad = [r0[i], r1[i], r1[i + 1], r0[i + 1]]
                if len({v.co.to_tuple(6) for v in quad}) >= 3:
                    bm.faces.new(_dedupe(quad))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(mat, bm, smooth=True)

    def _prism(self, mat, verts, offset, smooth=True):
        """Extrusion of a polygon. Its side walls shade smoothly across outline turns under
        PRISM_CREASE, so a sampled arc or curve reads as one curved wall instead of a row of
        flat strips (user review 2026-11-30: arcs must read as true arcs); sharper turns, such as
        the cornice's 30 degree break from flat to rake, and the 90 degree caps stay crisp."""
        bm = bmesh.new()
        face = bm.faces.new([bm.verts.new(v) for v in verts])
        ext = bmesh.ops.extrude_face_region(bm, geom=[face])
        moved = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=offset, verts=moved)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = self._add(mat, bm, smooth=smooth, crease=PRISM_CREASE)
        obj[FLAT_FACES] = True   # every face is flat whatever its shading: find_shared_faces checks them all
        return obj

    def prism_xz(self, mat, pts, y0, y1, smooth=True):
        """Extrude a simple polygon drawn in the XZ (elevation) plane from y0 to y1."""
        return self._prism(mat, [(x, y0, z) for x, z in pts], (0, y1 - y0, 0), smooth)

    def prism_xy(self, mat, pts, z0, z1):
        """Extrude a simple polygon drawn in plan (XY) from z0 to z1."""
        return self._prism(mat, [(x, y, z0) for x, y in pts], (0, 0, z1 - z0))

    def prism_yz(self, mat, pts, x0, x1):
        """Extrude a simple polygon drawn in the YZ (section) plane from x0 to x1."""
        return self._prism(mat, [(x0, y, z) for y, z in pts], (x1 - x0, 0, 0))

    def cut_xz(self, obj, mat, pts, y0, y1):
        """Subtract a prism (simple polygon in XZ, extruded from y0 to y1) from obj's mesh."""
        cutter = self.prism_xz(mat, pts, y0, y1, smooth=False)
        mod = obj.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", cutter
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        obj.modifiers.remove(mod)
        old, obj.data = obj.data, me
        me.name = old.name
        if any(p.use_smooth for p in old.polygons):   # re-derive the crisp edges the boolean added
            me.shade_smooth()
            me.set_sharp_from_angle(angle=PRISM_CREASE)
        bpy.data.meshes.remove(old)
        bpy.data.meshes.remove(cutter.data)   # also removes the cutter object
        return obj

    def frame(self, mat, x0, x1, z0, z1, y0, y1, w):
        """Rectangular moulding frame from four bars that touch but never overlap."""
        xa, xb = sorted((x0, x1))
        self.box(mat, xa, xb, y0, y1, z0, z0 + w)
        self.box(mat, xa, xb, y0, y1, z1 - w, z1)
        self.box(mat, xa, xa + w, y0, y1, z0 + w, z1 - w)
        self.box(mat, xb - w, xb, y0, y1, z0 + w, z1 - w)

    def loft_xz(self, mat, rings, open_ends=False, capped=False):
        """Closed ring solid swept through (outline, y) rings. Outlines are closed XZ loops
        sampled at matching points; the last ring joins back to the first, or with capped the
        first and last rings are closed with a face each. With open_ends the outlines are open
        paths and both ends are capped (archivolt legs). A ring's y is a number or one per point."""
        bm = bmesh.new()
        vs = [[bm.verts.new((x, yk, z)) for (x, z), yk in zip(path, np.broadcast_to(y, len(path)))]
              for path, y in rings]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:] + ([] if capped else vs[:1])):
            for k in range(n - 1 if open_ends else n):
                j = (k + 1) % n
                bm.faces.new((a[k], a[j], b[j], b[k]))
        if capped:
            bm.faces.new(vs[0])
            bm.faces.new(vs[-1])
        if open_ends:
            for k in (0, n - 1):
                bm.faces.new([v[k] for v in vs])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(mat, bm, smooth=True)

    def stack(self, mat, rings):
        """Closed solid lofted top down through rings. Each ring is an elevation line (x, z),
        sampled left to right with the same count in every ring, run along the front at +y and
        back along the rear at -y; the first and last rings are capped with strips."""
        bm = bmesh.new()
        loops = [[bm.verts.new((x, d, z)) for x, z in pts] + [bm.verts.new((x, -d, z)) for x, z in reversed(pts)]
                 for pts, d in rings]
        n = len(loops[0])
        for a, c in zip(loops, loops[1:]):
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
        for loop in (loops[0], loops[-1]):
            for i in range(n // 2 - 1):
                bm.faces.new((loop[i], loop[i + 1], loop[n - 2 - i], loop[n - 1 - i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(mat, bm, smooth=True)

    def tube(self, mat, points, radius, closed=False):
        """Round tube along a 3D polyline (scroll work, festoons, mouldings)."""
        cu = bpy.data.curves.new("tube", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(len(points) - 1)
        sp.use_cyclic_u = closed
        for i, p in enumerate(points):
            sp.points[i].co = (*p, 1.0)
        cu.bevel_depth = radius
        cu.bevel_resolution = 2
        cu.use_fill_caps = True
        tmp = bpy.data.objects.new("tube_tmp", cu)
        self.col.objects.link(tmp)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.curves.remove(cu)
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        return self._add(mat, bm, smooth=True)

    def relief(self, mat, name, px_x0, px_y0, y_face, s, mirror=False):
        """Place a traced relief panel (see huayuanmen_relief.py) on a face.

        The panel's top-left corner sits at engraving pixel (px_x0, px_y0); s=+1 faces north,
        -1 south (the south face repeats the north elevation as seen by its viewer); mirror
        flips the panel left-right. Instances share one mesh, so repeats cost nothing in the glb.
        """
        if name not in self.relief_meshes:
            self.relief_meshes[name] = relief_mesh(name, self.mats[mat])
        self.count += 1
        obj = bpy.data.objects.new(f"{self.section}.{mat}.relief.{self.count}", self.relief_meshes[name])
        obj.location = (-s * (px_x0 - AXIS_X) * K, y_face, (BASE_Y - px_y0) * K)
        obj.rotation_euler = (0, 0, 0 if s > 0 else math.pi)
        obj.scale = (-1 if mirror else 1, 1, 1)
        self.col.objects.link(obj)
        return obj



def _dedupe(verts):
    out = []
    for v in verts:
        if not out or (out[-1].co - v.co).length > 1e-7:
            out.append(v)
    if len(out) > 1 and (out[0].co - out[-1].co).length < 1e-7:
        out.pop()
    return out


def arc(cx, cz, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def cornice_line(frac, half_w, n=48):
    """Main-cornice line at a fraction of its height (0 underside, 1 top), sampled left to right
    from -half_w to half_w: flat outside, raked and arched over the centre (see CORNICE_*)."""
    z0, z1 = Z_CORNICE
    flat = z0 + frac * (z1 - z0)
    a = math.atan(CORNICE_RAKE)
    off = frac * CORNICE_T
    zc = z0 + CORNICE_RAKE * (CORNICE_BREAK - CORNICE_R * math.sin(a)) - CORNICE_R * math.cos(a)
    r = CORNICE_R + off
    x_t = r * math.sin(a)                                    # rake meets arc
    x_k = CORNICE_BREAK + (off / math.cos(a) - (flat - z0)) / CORNICE_RAKE   # rake meets flat

    def z(x):
        x = abs(x)
        if x <= x_t:
            return zc + math.sqrt(r * r - x * x)
        return max(flat, z0 + CORNICE_RAKE * (CORNICE_BREAK - x) + off / math.cos(a))
    xs = sorted({half_w * i / n for i in range(n + 1)} | {x_t, x_k})
    xs = [x for x in xs if x <= half_w]
    xs = [-x for x in reversed(xs) if x > 0] + xs
    return [(x, z(x)) for x in xs]


def arch_path(r, n=48):
    """Archivolt line of radius r: up the right leg from the impost, over the crown, down the left."""
    return [(r, Z_ARCHIVOLT_FOOT)] + arc(0, Z_ARCH_C, r, 0, math.pi, n) + [(-r, Z_ARCHIVOLT_FOOT)]


def spandrel_outline(inset):
    """Right-hand spandrel panel outline (x > 0), shrunk by inset."""
    x0, r = SPANDREL_X - inset, R_SPANDREL + inset
    z0, z1 = Z_SPANDREL[0] + inset, Z_SPANDREL[1] - inset
    a_top = math.asin((z1 - Z_ARCH_C) / r)
    if r > x0 and Z_ARCH_C + math.sqrt(r * r - x0 * x0) > z0:
        # Deep insets: the arc meets the straight side above the panel foot, so the outline ends in
        # a point there (left as a rectangle foot, the arc would cross the side and the polygon would
        # turn inside out, which made the inner rim's boolean cut fail and fill the whole field).
        return [(x0, z1)] + arc(0, Z_ARCH_C, r, a_top, math.acos(x0 / r), 24)
    return [(x0, z0), (x0, z1)] + arc(0, Z_ARCH_C, r, a_top, math.asin((z0 - Z_ARCH_C) / r), 24)


def eave_line(f, a, half_w, n=24):
    """Attic eave line f px below the top line where flat and a px below it at the crown,
    sampled left to right from -half_w to half_w (see EAVE_*); always n + 3 points."""
    z_flat, z_crown = vz(EAVE_TOP_PX + f), vz(EAVE_CROWN_PX + a)
    b0, b1 = EAVE_BREAK_PX
    xk = (b0 + (b1 - b0) * f / EAVE_PROFILE[-1][0]) * K
    rise = z_crown - z_flat
    r = (xk * xk + rise * rise) / (2 * rise)
    ak = math.asin(xk / r)
    arch = [(r * math.sin(t), z_crown - r + r * math.cos(t)) for t in (ak * (2 * i / n - 1) for i in range(n + 1))]
    return [(-half_w, z_flat)] + arch + [(half_w, z_flat)]


def smooth_line(points, tol=FAIR_TOL_PX, step=1.0):
    """Fair curve through measured album px points, sampled every step px of its length.

    Measured lines are read to the nearest pixel and spirals interpolate their radius linearly
    between knots; drawn through as they are, both show as folds and flats where the engraving's
    lines flow (user review 2026-11-28 of the broken pediment). A Gaussian low-pass (the first
    fix) still left the pediment's neck lines turning back and forth (curvature changed sign 6-7
    times on lines A and C) and kept the knots' dips (user review 2026-11-30: arcs must read as
    true arcs). So the curve is fitted instead: least squares to the points plus a penalty on the
    third difference (the change of curvature), as strong as keeps every point within tol px;
    the ends are pinned so joins stay where they were measured."""
    p = np.asarray(points, float)
    p = p[np.r_[True, np.hypot(*np.diff(p, axis=0).T) > 1e-9]]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(4, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], n)
    j = np.clip(np.searchsorted(t, d, side="right") - 1, 0, n - 2)
    w = (d - t[j]) / (t[j + 1] - t[j])
    a = np.zeros((len(p), n))
    a[np.arange(len(p)), j], a[np.arange(len(p)), j + 1] = 1 - w, w
    jerk = np.diff(np.eye(n), 3, axis=0)
    pin = np.zeros((2, n))
    pin[0, 0] = pin[1, -1] = 1.0

    def fit(lam):
        m = a.T @ a + lam * jerk.T @ jerk + FAIR_PIN * pin.T @ pin
        return np.linalg.solve(m, a.T @ p + FAIR_PIN * pin.T @ p[[0, -1]])

    lo, hi, best = -4.0, 8.0, fit(1e-4)
    for _ in range(30):   # bisect log10(lambda) for the stiffest fit within tol
        mid = (lo + hi) / 2
        q = fit(10 ** mid)
        if np.hypot(*(a @ q - p).T).max() <= tol:
            lo, best = mid, q
        else:
            hi = mid
    return [tuple(v) for v in best]


def offset_px(pts, d):
    """Polyline in image axes (y down) moved d px to the left of its direction of travel."""
    p = np.asarray(pts, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return [tuple(q) for q in p + d * np.stack([t[:, 1], -t[:, 0]], 1)]


def resample(pts, n=None, step=2.0):
    """Polyline resampled to n points evenly along its length (or one every step px)."""
    p = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = n or max(2, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)


def polar_angle(centre, p):
    """Angle of album px point p about centre, as polar_path reads angles (0 down, 90 left)."""
    return math.degrees(math.atan2(centre[0] - p[0], p[1] - centre[1])) % 360


def polar_path(centre, radii, a0, a1, grow=0.0, step=10):
    """Album px points round centre from angle a0 to a1 degrees (0 straight down, 90 to the left,
    180 up), the radius interpolated in radii [(angle, r px)] (or a constant) and grown by grow px."""
    cx, cy = centre
    angs, rs = zip(*radii) if isinstance(radii, list) else ((0,), (radii,))
    n = max(1, round(abs(a1 - a0) / step))
    out = []
    for a in (a0 + (a1 - a0) * i / n for i in range(n + 1)):
        r = float(np.interp(a, angs, rs)) + grow
        out.append((cx - r * math.sin(math.radians(a)), cy + r * math.cos(math.radians(a))))
    return out


def volute_edge(radii, a0, a1, grow=0.0):
    """Attic volute: the edge with radii (see ATTIC_VOLUTE_OUTER) from angle a0 to a1 degrees,
    radius grown by grow px, as unsmoothed album px points 2 degrees apart."""
    return polar_path(ATTIC_VOLUTE, radii, a0, a1, grow, step=2)


def attic_crown_rings(lower):
    """The attic volute strip's half-round crown (EST_VOLUTE_CROWN) as (album px path, height
    fractions, one per point) rings across it, outer edge to inner; the height eases to nothing
    over ATTIC_CROWN_EASE_PX at both ends, so the crown never ends in a square step. The strip's
    outer and inner lines are paired point by point: along the band's lower edge (lower, every 4 px), across the gap into the
    volute, then every 6 degrees round the eye to the strip's end at 540 (within 0.1 px of the
    curves; finer sampling did not fit the model's size budget)."""
    def at(radii, a):
        return np.array(polar_path(ATTIC_VOLUTE, radii, a, a, step=1)[0])

    def outer_r(a):
        return float(np.interp(a, *zip(*(ATTIC_VOLUTE_OUTER if a <= 270 else ATTIC_STRIP_OUT))))

    lo = np.asarray(lower)
    li = np.asarray(offset_px(lower, -ATTIC_STRIP_W))
    keep = list(range(0, len(lo) - 1, 4)) + [len(lo) - 1]
    outer, inner = list(lo[keep]), list(li[keep])
    o0, i0 = at(outer_r(0), 0), at(ATTIC_STRIP_IN, 0)
    n = max(2, math.ceil(np.hypot(*(o0 - outer[-1])) / 4))
    for k in range(1, n):
        outer.append(outer[-1] + (o0 - outer[-1]) / (n - k + 1))
        inner.append(inner[-1] + (i0 - inner[-1]) / (n - k + 1))
    for a in range(0, 541, 6):
        r = outer_r(a)
        outer.append(at(r, a))
        inner.append(at(ATTIC_STRIP_IN if a <= 315 else max(r - ATTIC_CROWN_TIP_W, 0.8), a))
    # A light Gaussian pass (sigma 1 sample, ends held) takes out the kinks where the radius
    # tables interpolate linearly, as smooth_line does for the strip's own edges.
    g = np.exp(-0.5 * (np.arange(-4, 5) / 1.0) ** 2)
    g /= g.sum()

    def soft(q):
        q = np.asarray(q)
        pad = np.concatenate([q[:1].repeat(4, 0), q, q[-1:].repeat(4, 0)])
        out = np.stack([np.convolve(pad[:, j], g, "valid") for j in range(2)], 1)
        out[0], out[-1] = q[0], q[-1]
        return out

    outer, inner = soft(outer), soft(inner)
    mid = (outer + inner) / 2
    run = np.r_[0, np.cumsum(np.hypot(*np.diff(mid, axis=0).T))]
    t = np.clip(np.minimum(run, run[-1] - run) / ATTIC_CROWN_EASE_PX, 0, 1)
    ease = t * t * (3 - 2 * t)
    rings = []
    for u in ATTIC_CROWN_U:
        f = ATTIC_CROWN_INSET + (1 - 2 * ATTIC_CROWN_INSET) * (u + 1) / 2
        rings.append(([tuple(q) for q in outer + f * (inner - outer)], ease * math.sqrt(max(0.0, 1 - u * u))))
    return rings


def attic_xz(pts_px, sx=-1):
    """Album px about the attic axis -> model (x, z) on side sx; the right side is the mirror."""
    return [(sx * abs(x - ATTIC_AXIS_PX) * K, vz(y)) for x, y in pts_px]


def pediment_outlines():
    """Album px outlines of the left broken-pediment piece's layers (see PED_NECK), front to back.
    A layer's top edge is the line above it raised 1 px, so it starts inside the layer in front
    and no two layers share a face."""
    def line(k, up=0.0):
        """Line k from the point inward (and on round the volute for A and B) as one smooth curve."""
        pts = [(x, y - up) for x, y in PED_NECK[k]]
        if k in PED_SPIRAL:
            sp = PED_SPIRAL[k]
            pts += polar_path(PED_VOLUTE, sp, sp[0][0], sp[-1][0], grow=up, step=2)[1:]
        return smooth_line(pts)

    disc = lambda a0, a1, r=PED_DISC_R - 1: polar_path(PED_VOLUTE, r, a0, a1, step=4)
    # Each lower line runs into the disc radially, at the angle of its last point.
    meet = {k: math.degrees(math.atan2(PED_VOLUTE[0] - PED_NECK[k][-1][0], PED_NECK[k][-1][1] - PED_VOLUTE[1]))
            for k in "CDE"}
    base, x_pt = PED_BASE_PX, PED_POINT_X
    a_end, b_end = PED_SPIRAL["A"][-1][0], PED_SPIRAL["B"][-1][0]
    cyma = line("A") + disc(a_end, b_end, PED_DISC_R)[1:-1] + line("B")[::-1]
    corona = line("B", 1) + disc(b_end, 360 + meet["C"], PED_DISC_R)[1:] + line("C")[::-1]
    fillet = line("D", 1) + disc(meet["D"], meet["E"]) + line("E")[::-1]
    x_stem = PED_STEM_PX[1] - 1   # just inside the stem's right side
    a_stem = -math.degrees(math.asin((x_stem - PED_VOLUTE[0]) / (PED_DISC_R - 1)))
    triangle = line("E", 1) + disc(meet["E"], a_stem) + [(x_stem, base)]
    # Narrow fillets under B and D. B's stops on the volute while its lower edge is still 1 px
    # outside the disc's rim; run on to where it touched the rim, its end stood on the disc's face
    # and cast a dark notch there (first build, grey 83 against 178 at album px 2190,1262).
    # D's runs into the disc like D.
    r_cut = PED_DISC_R + PED_FILLET_PX + 1
    (a0, r0), (a1, r1) = next(seg for seg in zip(PED_SPIRAL["B"], PED_SPIRAL["B"][1:]) if seg[1][1] < r_cut)
    a_cut = a0 + (a1 - a0) * (r0 - r_cut) / (r0 - r1)
    keep = lambda pts: [p for p in pts if polar_angle(PED_VOLUTE, p) < a_cut]
    # Their tops start 0.5 px up, inside the layer above but clear of its own 1 px raised edge,
    # and they are sampled every 3 px (the model's size budget; still within 0.1 px of the curve).
    thin = lambda pts: [tuple(q) for q in resample(pts, step=3)]
    fillet_b = thin(keep(line("B", 0.5))) + thin(keep(line("B", -PED_FILLET_PX)))[::-1]
    fillet_d = thin(line("D", 0.5)) + disc(meet["D"], meet["D"])[:1] + thin(line("D", -PED_FILLET_PX))[::-1]
    return {"cyma": cyma, "corona": corona, "fillet": fillet, "triangle": triangle,
            "fillet_B": fillet_b, "fillet_D": fillet_d}


def pediment_cove_rings():
    """The cove (PED_COVE_*) as (album px line, set back) rings from C down to D: each ring runs from
    the pediment's point on the main cornice, between C and D at its height fraction, into the
    disc; the set back follows a quarter circle: a soffit facing down under C (in the corona's
    shadow), turning to an upright face at D (lit like the faces). The first build ran the quarter
    circle the other way (upright under C, facing down at D) and the whole cove rendered dark,
    where the album darkens only the top 5 px (grey 98-119 under C, 147-181 toward D at x 2115)."""
    def line(k, up=0.0):
        return np.asarray(smooth_line([(x, y - up) for x, y in PED_NECK[k]]))
    c, d = resample(line("C", 1)), resample(line("D"))
    n = max(len(c), len(d))
    c, d = resample(c, n), resample(d, n)
    a_c, a_d = (polar_angle(PED_VOLUTE, q[-1]) for q in (c, d))
    top, bottom = PED_COVE_SET_BACK
    rings = []
    for f in PED_COVE_RINGS:
        rim = polar_path(PED_VOLUTE, PED_DISC_R - 1, a_c + (a_d - a_c) * f, a_c + (a_d - a_c) * f, step=1)[:1]
        pts = [(PED_POINT_X, PED_BASE_PX)] + [tuple(q) for q in (1 - f) * c + f * d] + rim
        rings.append((pts, bottom + (top - bottom) * (1 - math.sqrt(1 - (1 - f) ** 2))))
    return rings


def col_x(px, sx):
    """Album px on the left column ressaut -> model x on side sx."""
    return sx * (RESSAUT_HALF_SPAN + RESSAUT_PX - px) * K


def ressaut_rows(rows):
    """Yield (x outer, x inner, z bottom, z top, outer return px) for rows (y0, y1, outer, inner)."""
    for y0, y1, o, i in rows:
        yield o, (2 * RESSAUT_PX - o) if i is None else i, vz(y1), vz(y0), RESSAUT_PILASTER[0] - o


def bell_rows():
    """CONSOLE_BELL as (y, centre, half-width) rows every 2 px."""
    ys, hs = zip(*CONSOLE_BELL)
    return [(y, RESSAUT_PX, float(np.interp(y, ys, hs))) for y in range(ys[0], ys[-1] + 1, 2)]


def build_pillow(b, rows, sx, s, y_back, depth, round_px, steps=5):
    """Relief with rounded flanks on face s: rows (y px, centre px, half-width px) top down give the
    outline; its sides roll in over round_px (a quarter ellipse) to a flat front at y_back + depth."""
    rings = []
    for k in range(steps):
        a = math.pi / 2 * k / (steps - 1)
        d = round_px * (1 - math.cos(a))
        lo = [(col_x(c - max(h - d, 0.3), sx), vz(y)) for y, c, h in rows]
        hi = [(col_x(c + max(h - d, 0.3), sx), vz(y)) for y, c, h in rows]
        rings.append((lo + hi[::-1], s * (y_back + depth * math.sin(a))))
    b.loft_xz("marble", rings, capped=True)


def ped_xz(pts_px, sx=-1):
    """Album px about the pediment axis -> model (x, z) on side sx; the right side is the mirror."""
    return [(sx * abs(x - PED_AXIS_PX) * K, vz(y)) for x, y in pts_px]


# ---------------------------------------------------------------------------
# Traced relief panels
# ---------------------------------------------------------------------------
RELIEF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "huayuanmen_relief")
RELIEF_LIFT = 0.003     # lowest carved level stands this far proud of its face (no shared faces)
RELIEF_SINK = 0.004     # the panel's outer edge dips this far into the face, so no gap shows
RELIEF_DECIMATE = 0.23  # share of triangles kept; flat ground and gentle slopes go first (keeps the glb under 10 MB)
RELIEF_SHARP = math.radians(50)   # faces meeting at more than this are a carved edge, not a curve


def relief_meta(name):
    with open(os.path.join(RELIEF_DIR, "manifest.json")) as f:
        return json.load(f)[name]


def load_relief(name):
    """Height (0..1) and outline mask arrays of a traced panel, rows top to bottom."""
    meta = relief_meta(name)
    px = load_relief_png(name)
    return px[..., 0], px[..., 3] > 0.5, meta


def load_relief_png(name):
    """RGBA pixels of one relief PNG, rows top to bottom."""
    img = bpy.data.images.load(os.path.join(RELIEF_DIR, f"{name}.png"))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return px


def relief_mesh(name, material):
    """Height-field mesh of one traced panel in local space.

    Local axes: engraving columns run along -X (the north viewer's right is -X), rows along
    -Z, carving depth along +Y. One vertex per traced sample, then decimated.
    """
    height, inside, meta = load_relief(name)
    rows, cols = height.shape
    edge = inside & ~(np.roll(inside, 1, 0) & np.roll(inside, -1, 0) & np.roll(inside, 1, 1) &
                      np.roll(inside, -1, 1))
    edge[[0, -1], :] |= inside[[0, -1], :]
    edge[:, [0, -1]] |= inside[:, [0, -1]]
    # Uncarved ground inside the outline sinks into the face as well, so the carving rises straight
    # from the face instead of standing on a RELIEF_LIFT plinth one engraving pixel wide.
    sunk = -RELIEF_SINK
    if "recess" in meta:   # hatched ground sunk into the face: it lies on the pocket floor
        sunk = np.where(load_relief_png(f"{name}.pocket")[..., 0] > 0.5, -meta["recess"], -RELIEF_SINK)
    y = np.where(edge | (height <= 0), sunk, RELIEF_LIFT + meta["depth"] * height)
    index = -np.ones((rows, cols), dtype=np.int64)
    r, c = np.nonzero(inside)
    index[r, c] = np.arange(len(r))
    step = K / meta["scale"]   # traced at meta["scale"] samples per engraving pixel
    verts = np.stack([-c * step, y[r, c], -r * step], axis=1)
    q = inside[:-1, :-1] & inside[1:, :-1] & inside[1:, 1:] & inside[:-1, 1:]
    qr, qc = np.nonzero(q)
    faces = np.stack([index[qr, qc], index[qr + 1, qc], index[qr + 1, qc + 1], index[qr, qc + 1]], axis=1)
    me = bpy.data.meshes.new(f"relief.{name}.raw")
    me.from_pydata(verts.tolist(), [], faces.tolist())
    tmp = bpy.data.objects.new("relief_tmp", me)
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new("decimate", "DECIMATE")
    mod.ratio = meta.get("decimate", RELIEF_DECIMATE)
    bpy.context.view_layer.update()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.meshes.remove(me)
    drop_hidden_ground(out)
    out.name = f"relief.{name}"
    out.shade_smooth()
    out.set_sharp_from_angle(angle=RELIEF_SHARP)   # keep carved walls crisp: no smoothing across a cliff
    out.materials.append(material)
    return out


def drop_hidden_ground(me):
    """Delete the faces lying wholly on the sunk ground (-RELIEF_SINK): they sit behind the face
    the panel is set on, so no view sees them, and they are about an eighth of a decimated panel's
    triangles. Done after decimation, so the carved forms keep the triangles it gave them; pocket
    floors (recess) lie deeper and stay."""
    bm = bmesh.new()
    bm.from_mesh(me)
    hidden = [f for f in bm.faces if all(abs(v.co.y + RELIEF_SINK) < 1e-5 for v in f.verts)]
    bmesh.ops.delete(bm, geom=hidden, context="FACES")
    bm.to_mesh(me)
    bm.free()


# ---------------------------------------------------------------------------
# Building parts
# ---------------------------------------------------------------------------
def build_body(b):
    """Gate body: two piers and the arch spandrel, through the full depth. From the side walls'
    coping up the engraving shows sky outside the pilaster, so the body narrows to the pilaster
    there and the walls' coping runs on to it (build_walls)."""
    top = Z_CORNICE[0]
    for sx in (-1, 1):
        xp = abs(col_x(RESSAUT_PILASTER[0], sx))
        outline = [(X_OPEN, 0), (X_BODY, 0), (X_BODY, Z_COPING_BOTTOM), (xp, Z_COPING_BOTTOM), (xp, top),
                   (X_OPEN, top)]
        b.prism_xz("plaster", [(sx * x, z) for x, z in outline], -GF, GF)
    # the head fills the arch up to the underside of the raised cornice
    head = cornice_line(0, X_OPEN) + arc(0, Z_ARCH_C, X_OPEN, 0, math.pi, 48)[1:-1]
    b.prism_xz("plaster", head, -GF, GF)
    b.box("marble", -X_OPEN, X_OPEN, -GF, GF, 0, Z_THRESHOLD + 0.03)


DOOR_LEAF_HALF_T = 0.04
DOOR_FIELD = 0.006          # raised sub-panel fields stand this far proud of the leaf


def door_arc(px_cx, px_cy, r, px_x0, px_x1, upper, n=16):
    """Engraving-pixel points of a circular arc between two x positions (upper or lower half)."""
    sign = -1 if upper else 1
    return [(x, px_cy + sign * math.sqrt(r * r - (x - px_cx) ** 2))
            for x in (px_x0 + (px_x1 - px_x0) * i / n for i in range(n + 1))]


DOOR_RIM_W = 3              # raised rim round the arch-cut fields, engraving px (double line in the print)
DOOR_RIM_H = 0.012          # its height above the field, about the carved panels' own border


def door_fields(w=0):
    """Outlines (engraving px) of the upper and lower arch-cut fields of the left leaf, inset by w.

    Upper field: rectangle whose bottom is cut by the circle round the medallion; lower field: the
    same below. Each arch meets the sides where the circle crosses them.
    """
    upper = [(2338 + w, 1761 + w), (2432 - w, 1761 + w)] + door_arc(2385, 1842.8, 51.8 + w, 2432 - w, 2338 + w, True)
    lower = [(2340 + w, 1922 - w)] + door_arc(2385, 1824, 65 + w, 2340 + w, 2430 - w, False) + [(2430 - w, 1922 - w)]
    return upper, lower


def build_doors(b):
    """Closed double doors, transom and carved tympanum in the middle of the opening.

    Leaf layout read off the engraving (left leaf; the right leaf mirrors it): an upper panel
    with a carved sub-panel, and a tall panel holding an arch-cut sub-panel, a four-lobed
    medallion and a second arch-cut sub-panel. Below the tall panel the leaf is plain.
    """
    t = DOOR_LEAF_HALF_T
    for y0, y1, d in TRANSOM:
        b.box("marble", -X_OPEN, X_OPEN, -d, d, vz(y1), vz(y0))
    fields, insets = door_fields(), door_fields(DOOR_RIM_W)
    for sx in (-1, 1):
        leaf = b.box("bronze", 0, sx * X_OPEN, -t, t, Z_THRESHOLD + 0.03, Z_LEAF_TOP)
        for s in (-1, 1):
            f = s * t

            def out(d):
                return sorted((f, f + s * d))

            b.frame("bronze", sx * hx(2323), sx * hx(2449), vz(1721), vz(1660), *out(0.010), 3 * K)
            b.frame("bronze", sx * hx(2320), sx * hx(2448), vz(1941), vz(1745), *out(0.010), 4 * K)
            b.box("bronze", sx * hx(2341), sx * hx(2431), *out(DOOR_FIELD), vz(1709), vz(1675))
            ff = s * (t + DOOR_FIELD)
            for field, inset in zip(fields, insets):
                def xz(poly):
                    return [(sx * hx(x), vz(y)) for x, y in poly]
                b.prism_xz("bronze", xz(field), *out(DOOR_FIELD))
                # rim: the field outline less its inset, unbroken; where it passes door_band's own
                # carved border the two merge into one band, as in the print
                rim = b.prism_xz("bronze", xz(field), *sorted((ff - s * 0.001, ff + s * DOOR_RIM_H)))
                b.cut_xz(rim, "bronze", xz(inset), *sorted((ff - s * 0.002, ff + s * (DOOR_RIM_H + 0.001))))
        for s in (-1, 1):
            f, ff = s * t, s * (t + DOOR_FIELD)
            for name, (x0, y0), y in (("door_top", (2341, 1675), ff), ("door_band", (2340, 1761), ff),
                                      ("door_low", (2340, 1890), ff), ("door_medallion", (2347, 1800), f)):
                if sx * s > 0:   # +X is the north viewer's left leaf, the south viewer's right leaf
                    b.relief("bronze", name, x0, y0, y, s)
                else:
                    b.relief("bronze", name, 2 * AXIS_X - x0, y0, y, s, mirror=True)
            # The medallion's hatched ground is sunk into the leaf (see huayuanmen_relief.py): cut its
            # pocket a little deeper than the relief's floor so the two never share a face.
            meta = relief_meta("door_medallion")
            b.cut_xz(leaf, "bronze", [(sx * hx(x), vz(y)) for x, y in meta["pocket"]],
                     *sorted((f - s * (meta["recess"] + RELIEF_SINK / 2), f + s * 0.01)))
    # Tympanum: the carving is traced from the engraving (huayuanmen_relief.py). Whether it was
    # openwork or relief on a solid plate cannot be told from the print; a solid plate is assumed.
    # The plate reaches 2 cm into the masonry all round, so no daylight shows at its edge.
    rp = X_OPEN + 0.02
    b.prism_xz("plaster", [(-rp, Z_TRANSOM_TOP), (rp, Z_TRANSOM_TOP)] + arc(0, Z_ARCH_C, rp, 0, math.pi, 48),
               -0.012, 0.012)
    r0, r1 = R_TYMPANUM_FRAME
    ring = [(r1, Z_TRANSOM_TOP)] + arc(0, Z_ARCH_C, r1, 0, math.pi, 48) + [(-r1, Z_TRANSOM_TOP), (-r0, Z_TRANSOM_TOP)] + \
        arc(0, Z_ARCH_C, r0, math.pi, 0, 48) + [(r0, Z_TRANSOM_TOP)]
    for s in (-1, 1):
        b.relief("marble", "tympanum", 2299, 1422, s * 0.012, s)
        b.prism_xz("marble", ring, *sorted((s * 0.008, s * 0.03)))


def build_face(b, s):
    """Pilasters, column, archivolt, keystone and statuary on one face (s=+1 north, -1 south)."""
    f = s * GF

    def proj(d):
        return sorted((f, f + s * d))

    for sx in (-1, 1):
        # door-frame pilaster and the impost on which the archivolt leg stands
        b.box("marble", sx * X_OPEN, sx * X_FRAME_PLINTH, *proj(0.06), 0, Z_FRAME_PLINTH)
        pil = b.box("marble", sx * X_OPEN, sx * X_FRAME, *proj(0.04), Z_FRAME_PLINTH, Z_FRAME_TOP)
        (px0, px1), (py0, py1) = FRAME_PANEL
        b.cut_xz(pil, "marble", [(sx * hx(px0), vz(py0)), (sx * hx(px1), vz(py0)), (sx * hx(px1), vz(py1)),
                                 (sx * hx(px0), vz(py1))], *sorted((f + s * 0.025, f + s * 0.06)))
        for y0, y1, i0, o0, i1, o1, d in IMPOST:
            pts = [(sx * i1 * K, vz(y1)), (sx * o1 * K, vz(y1)), (sx * o0 * K, vz(y0)), (sx * i0 * K, vz(y0))]
            b.prism_xz("marble", pts if sx > 0 else pts[::-1], *proj(d))
        cy = s * (GF + EST_COL_OFFSET)
        build_column(b, sx * X_COL, cy, s)
        build_ressaut(b, sx, s)
        build_spandrel(b, sx, s, f)
        # lion stands in front of the column (plate 4); depth offset is an estimate
        build_lion(b, sx * X_LION, s * (GF + 0.78), s)
        b.box("marble", sx * (X_BLOCK - 0.09), sx * (X_BLOCK + 0.09), *proj(0.40), 0, Z_BLOCK_TOP)
    # archivolt: the measured profile swept round the arch; its back sits 1 cm inside the wall
    rings = [(arch_path(r * K), f + s * d) for r, d in ARCHIVOLT]
    rings += [(arch_path(ARCHIVOLT[-1][0] * K), f - s * 0.01), (arch_path(ARCHIVOLT[0][0] * K + 0.004), f - s * 0.01)]
    b.loft_xz("marble", rings, open_ends=True)
    build_keystone(b, s, f)


def build_keystone(b, s, f):
    """Keystone stack on the crown, read top down off the engraving (y px, half-widths px):
    flared bowl 1270-1300 (51 -> 26), gadrooned bulb 1301-1345 (30), round plinth 1345-1360 (32),
    console with a diamond 1360-1387 (25 -> 17), ring 1387-1393 (18), drop 1393-1405 (10).
    The turned parts are centred on the wall face; projections follow from their radii."""
    def y(d):
        return f + s * d
    b.prism_xz("marble", [(-25 * K, vz(1360)), (25 * K, vz(1360)), (17 * K, vz(1387)), (-17 * K, vz(1387))],
               *sorted((y(-0.01), y(0.11))))
    b.prism_xz("marble", [(0, vz(1364)), (10 * K, vz(1373.5)), (0, vz(1383)), (-10 * K, vz(1373.5))],
               *sorted((y(0.105), y(0.122))))
    b.lathe("marble", (0, y(0.03), vz(1393)), [(0, 0), (16 * K, 0), (18 * K, 3 * K), (16 * K, 6 * K), (0, 6 * K)])
    b.lathe("marble", (0, y(0.05), vz(1405)),
            [(0, 0), (3 * K, 2 * K), (8 * K, 6 * K), (10 * K, 9 * K), (9 * K, 12 * K), (0, 12 * K)])
    b.lathe("marble", (0, f, vz(1360)),
            [(0, 0), (28 * K, 0), (32 * K, 4 * K), (32 * K, 10 * K), (29 * K, 15 * K), (0, 15 * K)], segments=48)
    b.lathe("marble", (0, f, vz(1345)),
            [(0, 0), (22 * K, 0), (26 * K, 6 * K), (28 * K, 16 * K), (28 * K, 26 * K), (26 * K, 36 * K),
             (24 * K, 42 * K), (23 * K, 44 * K), (0, 44 * K)], segments=48)
    for k in range(14):  # gadroons
        a = 2 * math.pi * (k + 0.5) / 14
        b.ellipsoid("marble", (26 * K * math.cos(a), f + 26 * K * math.sin(a), vz(1323)), (0.021, 0.021, 20 * K),
                    segments=12)
    b.lathe("marble", (0, f, vz(1300)),
            [(0, 0), (26 * K, 0), (28 * K, 4 * K), (34 * K, 10 * K), (44 * K, 18 * K), (50 * K, 22 * K),
             (51 * K, 26 * K), (51 * K, 30 * K), (0, 30 * K)], segments=48)


def build_spandrel(b, sx, s, f):
    """Spandrel panel with a double rim (SPANDREL_*); the field is the wall face, so it reads sunk."""
    def xz(pts):
        p = [(sx * x, z) for x, z in pts]
        return p if sx > 0 else p[::-1]
    for i0, i1, h, back in ((0, 3, 0.025, 0.005), (4.5, 6.5, 0.018, 0.007)):
        rim = b.prism_xz("marble", xz(spandrel_outline(i0 * K)), *sorted((f - s * back, f + s * h)))
        b.cut_xz(rim, "marble", xz(spandrel_outline(i1 * K)), *sorted((f - s * 0.01, f + s * (h + 0.01))))
    x0, y0 = SPANDREL_RELIEF_PX
    if sx * s > 0:   # the drawing is the left spandrel as the viewer sees it
        b.relief("marble", "spandrel", x0, y0, f, s)
    else:
        b.relief("marble", "spandrel", 2 * AXIS_X - x0, y0, f, s, mirror=True)


def build_column(b, x, y, s):
    z_base = 0.14
    b.box("marble", x - 0.16, x + 0.16, y - 0.16, y + 0.16, 0, z_base)
    b.lathe("marble", (x, y, z_base), [(0, 0), (R_COL + 0.04, 0), (R_COL + 0.04, 0.04),
                                       (R_COL + 0.02, 0.07), (R_COL, 0.09), (0, 0.09)])
    z0, z1 = z_base + 0.09, Z_COL_CAP[0]
    prof = [(0, 0)] + [(R_COL * (1 - 0.12 * (t / 8) ** 1.5), (z1 - z0) * t / 8) for t in range(9)] + [(0, z1 - z0)]
    b.lathe("marble", (x, y, z0), prof, segments=48)
    zc0 = Z_COL_CAP[0]
    prof = [(r * K, vz(py) - zc0) for py, r in CAPITAL]
    b.lathe("marble", (x, y, zc0), [(0, 0)] + prof + [(0, prof[-1][1])], segments=32)
    # beads and eggs on the half facing out (the back half is against the pilaster)
    def at(a, r, py):
        return (x + r * K * math.sin(a), y + s * r * K * math.cos(a), vz(py))
    for (py, rc, ra, rz), n, seg in ((CAPITAL_BEADS, 13, 10), (CAPITAL_EGGS, 8, 12)):
        for k in range(n):
            b.ellipsoid("marble", at(math.radians(-100 + 200 * (k + 0.5) / n), rc, py), (ra * K, ra * K, rz * K),
                        segments=seg)
    py = CAPITAL_EGGS[0]
    r_sh, sw, sh, tube = CAPITAL_SHELL
    y_dr, r_dr, w_dr, h_dr = CAPITAL_DROP
    for k in range(8):
        a = math.radians(-100 + 200 * (k + 0.5) / 8)
        # the shell: from the egg's top down its side, round under it and up the other side
        u = [(sw * math.cos(t), sh * math.sin(t)) for t in np.linspace(-1.2, math.pi + 1.2, 13)]
        b.tube("marble", [at(a + du / r_sh, r_sh, py + dv) for du, dv in u], tube * K)
        if k:   # the drop hanging where this shell meets the last
            b.ellipsoid("marble", at(math.radians(-100 + 200 * k / 8), r_dr, y_dr), (w_dr * K, w_dr * K, h_dr * K),
                        segments=8)


def build_ressaut(b, sx, s):
    """Pilaster behind the column and, over its capital, the abacus, the frieze with its console
    and the cornice that breaks forward over the column (RESSAUT_* and friends), on face s."""
    f = GF
    y_pil = GF + EST_COL_OFFSET - R_COL          # the column's back touches the pilaster
    y_col = GF + EST_COL_OFFSET + R_COL          # the column's front
    y_frieze = y_col - EST_FRIEZE_BACK

    def slab(o, i, z0, z1, y):
        b.box("marble", *sorted((col_x(o, sx), col_x(i, sx))), *sorted((s * f, s * y)), z0, z1)

    o, i = RESSAUT_PILASTER
    slab(o, i, 0, Z_COL_CAP[1], y_pil)
    b.box("marble", *sorted((sx * X_BODY, col_x(o, sx))), *sorted((s * f, s * (f + 0.03))), 0, Z_COPING_BOTTOM)
    y0, y1, o2, i2 = PILASTER_CAP
    slab(o2, i2, vz(y1), vz(y0), y_pil + (o - o2) * K)
    for o2, i2, z0, z1, ret in ressaut_rows(ABACUS):
        slab(o2, i2, z0, z1, y_col + ret * K)
    slab(o, i, vz(RESSAUT_FRIEZE[1]), vz(RESSAUT_FRIEZE[0]), y_frieze)
    for o2, i2, z0, z1, ret in ressaut_rows(RESSAUT_CORNICE):
        slab(o2, i2, z0, z1, y_frieze + ret * K)
    # console: pedestal, bell and the relief of its three leaves
    body = CONSOLE_PEDESTAL[1][2]
    for k, (o2, i2, z0, z1, _) in enumerate(ressaut_rows(CONSOLE_PEDESTAL)):
        if k != 1:
            slab(o2, i2, z0, z1, y_col + (body - o2) * K)
    # its body is a bowl, narrowing down (CONSOLE_PEDESTAL_BOWL)
    ys, hs = zip(*CONSOLE_PEDESTAL_BOWL)
    rows = [(yy, float(np.interp(yy, ys, hs))) for yy in np.linspace(ys[0], ys[-1], 8)]
    bowl = ([(RESSAUT_PX + rows[0][1], rows[0][0]), (RESSAUT_PX - rows[0][1], rows[0][0])]
            + [(RESSAUT_PX - h, yy) for yy, h in rows[1:]] + [(RESSAUT_PX + h, yy) for yy, h in rows[::-1][:-1]])
    pts = [(col_x(px, sx), vz(py)) for px, py in bowl]
    b.prism_xz("marble", pts if sx < 0 else pts[::-1], *sorted((s * f, s * y_col)))
    build_pillow(b, bell_rows(), sx, s, y_frieze, EST_BELL_DEPTH, CONSOLE_BELL_ROUND)
    x0, y0 = CONSOLE_RELIEF_PX
    x0 -= RESSAUT_PX - (AXIS_X - RESSAUT_HALF_SPAN)   # album px -> the px Builder.relief places by
    if sx * s > 0:   # the drawing is the console as the viewer sees it on its left
        b.relief("marble", "console", x0, y0, s * (y_frieze + EST_BELL_DEPTH), s)
    else:
        b.relief("marble", "console", 2 * AXIS_X - x0, y0, s * (y_frieze + EST_BELL_DEPTH), s, mirror=True)


def build_lion(b, x, y, s):
    """Seated lion on a two-tier pedestal, simplified; faces away from the wall."""
    P = H_LION_PEDESTAL
    b.box("marble", x - 0.28, x + 0.28, y - 0.37, y + 0.37, 0, 0.09)
    b.box("marble", x - 0.24, x + 0.24, y - 0.33, y + 0.33, 0.09, P - 0.09)
    b.box("marble", x - 0.27, x + 0.27, y - 0.36, y + 0.36, P - 0.09, P)
    zm = P / 2
    b.ellipsoid("marble", (x, y + s * 0.335, zm), (0.14, 0.015, 0.12))      # relief cartouches
    for ex in (-1, 1):
        b.ellipsoid("marble", (x + ex * 0.245, y, zm), (0.015, 0.18, 0.12))
    b.ellipsoid("marble", (x, y - s * 0.10, P + 0.13), (0.17, 0.21, 0.15))  # haunches
    b.ellipsoid("marble", (x, y + s * 0.05, P + 0.30), (0.14, 0.12, 0.22))  # upright chest
    for lx in (-1, 1):
        b.cylinder("marble", (x + lx * 0.075, y + s * 0.14, P + 0.15), 0.04, 0.30)
        b.ellipsoid("marble", (x + lx * 0.075, y + s * 0.17, P + 0.025), (0.05, 0.07, 0.03))
    zh = P + H_LION - 0.14
    b.ellipsoid("marble", (x, y + s * 0.05, zh), (0.16, 0.10, 0.15))        # mane
    for k in range(14):  # dense, overlapping curls so the mane reads as one mass
        a = 2 * math.pi * k / 14
        b.ellipsoid("marble", (x + 0.12 * math.cos(a), y + s * (0.06 + 0.02 * (k % 2)), zh + 0.115 * math.sin(a)),
                    (0.065, 0.06, 0.065), segments=10)
    b.ellipsoid("marble", (x, y + s * 0.13, zh), (0.10, 0.09, 0.10))        # face
    b.ellipsoid("marble", (x, y + s * 0.22, zh - 0.04), (0.06, 0.05, 0.045))  # muzzle


def build_entablature(b):
    xr = X_COL - 0.2  # the cornice breaks forward over the columns from here outward
    # Profile bottom up, as the engraving's bands read near the break: a set-back fillet (dark
    # band under the fascia), the fascia, a set-back cove (dark band under the corona), the corona.
    layers = [(0, 0.28, 0.03), (0.28, 0.58, 0.07), (0.58, 0.72, 0.09), (0.72, 1, 0.12)]
    for t0, t1, d in layers:
        b.prism_xz("marble", cornice_line(t0, xr) + cornice_line(t1, xr)[::-1], -(GF + d), GF + d)
    build_pediment(b, GF + EST_COL_OFFSET + R_COL - EST_FRIEZE_BACK)


def build_pediment(b, y_front):
    """Broken pediment over each column (PED_*), both faces; y_front is the cyma's front."""
    outlines = pediment_outlines()
    cy = PED_VOLUTE[1]
    for sx in (-1, 1):
        for layer, pts in outlines.items():
            y = y_front - PED_SET_BACK.get(layer, 0)
            b.prism_xz("marble", ped_xz(pts, sx), -y, y)
        b.stack("marble", [(ped_xz(pts, sx), y_front - back) for pts, back in pediment_cove_rings()])
        x0, x1 = PED_STEM_PX
        y = y_front - PED_SET_BACK["stem"]
        b.prism_xz("marble", ped_xz([(x0, cy), (x1, cy), (x1, PED_BASE_PX), (x0, PED_BASE_PX)], sx), -y, y)
        # On the disc: a ring round the eye and a whirled rosette (eight petals) on a low boss.
        yd = y_front - PED_SET_BACK["corona"]
        (xc, zc), = ped_xz([PED_VOLUTE], sx)
        rb = PED_ROSETTE_R * K
        for s in (-1, 1):
            ring = [(x, s * yd, z) for x, z in ped_xz(polar_path(PED_VOLUTE, PED_EYE_RING_R, 0, 360, step=10), sx)]
            b.tube("marble", ring, 1.2 * K, closed=True)
            b.ellipsoid("marble", (xc, s * yd, zc), (rb, 0.012, rb), segments=16)
            for k in range(8):
                petal = []
                for i in range(7):
                    r = 1.5 + 7 * i / 6
                    a = 45 * k + 70 * i / 6
                    (x, z), = ped_xz(polar_path(PED_VOLUTE, r, a, a, step=1)[:1], sx)
                    petal.append((x, s * (yd + 0.012 * math.sqrt(max(0.0, 1 - (r / PED_ROSETTE_R) ** 2)) + 0.002), z))
                b.tube("marble", petal, 1.0 * K)


def build_attic(b):
    d = EST_ATTIC_HALF_DEPTH
    face_w = ATTIC_FACE_HALF_W_PX
    # Eave: one solid lofted down through the profile lines.
    b.stack("marble", [(eave_line(f, a, w * K), d + (w - face_w) * K) for f, a, w in EAVE_PROFILE])
    # Field: the attic's whole outline (inset 0.5 px behind the band's edges), its top buried in
    # the eave's bottom fillet and its foot in the main cornice.
    left = attic_xz(offset_px(smooth_line(ATTIC_OUTLINE), 0.5)
                    + smooth_line(volute_edge(ATTIC_VOLUTE_OUTER, ATTIC_VOLUTE_TIP, 45, -1)))
    x_foot = -left[-1][0]
    top = eave_line(EAVE_PROFILE[-1][0] - 3.5, EAVE_PROFILE[-1][1] - 4, (face_w - 0.5) * K)
    right = [(-x, z) for x, z in left]
    field = top + right + cornice_line(0.5, x_foot)[::-1] + left[::-1]
    b.prism_xz("marble", field, -(d - ATTIC_FIELD_SINK), d - ATTIC_FIELD_SINK)
    # Cartouche carved on the field (huayuanmen_attic.json), both faces; the relief is centred on
    # ATTIC_AXIS_PX, so its corner shifts by the attic's offset from AXIS_X.
    x0, y0 = relief_meta("attic")["box"][:2]
    for s in (-1, 1):
        b.relief("marble", "attic", x0 - (ATTIC_AXIS_PX - AXIS_X), y0, s * (d - ATTIC_FIELD_SINK), s)
    # The garlands and the scrolls under the cartouche sit on the field either side of it (one
    # drawing each, mirrored).
    for name in ("garland", "attic_scroll"):
        gx0, gy0 = relief_meta(name)["box"][:2]
        gx0 -= ATTIC_AXIS_PX - AXIS_X
        for s in (-1, 1):
            b.relief("marble", name, gx0, gy0, s * (d - ATTIC_FIELD_SINK), s)
            b.relief("marble", name, 2 * AXIS_X - gx0, gy0, s * (d - ATTIC_FIELD_SINK), s, mirror=True)
    # Raised band round the field, ending in the volute; its top runs 3 px up into the eave.
    y_top = ATTIC_OUTLINE[0][1] - 3
    # Under the rolled strip the band's edge keeps 0.5 px inside it, so no faces coincide.
    # lower runs down the band's lower edge to the volute; offset_px's -d is into the band.
    lower = smooth_line(ATTIC_BAND_INNER)
    band = ([(ATTIC_BAND_END_PX, y_top), (ATTIC_OUTLINE[0][0], y_top)] + smooth_line(ATTIC_OUTLINE)
            + smooth_line(volute_edge(ATTIC_VOLUTE_OUTER, ATTIC_VOLUTE_TIP, 0, -0.5)[:-1] + offset_px(lower[::-1], 0.5))
            + [(ATTIC_BAND_END_PX, ATTIC_BAND_INNER[0][1])])
    strip = (smooth_line(lower + volute_edge(ATTIC_VOLUTE_OUTER, 0, 270)[1:]
                         + volute_edge(ATTIC_STRIP_OUT, 270, 540)[1:])
             + smooth_line(volute_edge(ATTIC_STRIP_IN, 315, 0) + offset_px(lower, -ATTIC_STRIP_W)[::-1][1:]))
    for sx in (-1, 1):
        pts = attic_xz(band, sx)
        b.prism_xz("marble", pts if sx < 0 else pts[::-1], -d, d)
        pts = attic_xz(strip, sx)
        b.prism_xz("marble", pts if sx < 0 else pts[::-1], -(d + EST_VOLUTE_ROLL), d + EST_VOLUTE_ROLL)
        for s in (-1, 1):   # the crown starts 1 mm inside the strip's face, so no faces coincide
            b.loft_xz("marble", [(attic_xz(path, sx), s * (d + EST_VOLUTE_ROLL - 0.001 + EST_VOLUTE_CROWN * h))
                                 for path, h in attic_crown_rings(lower)], open_ends=True)
    # Corner finials.
    z0, z1 = vz(FINIAL_SQUARE[0][0]), vz(FINIAL_ROUND[0][0])
    for sx in (-1, 1):
        x = sx * X_FINIAL
        b.lathe("marble", (x, 0, z0), [(0, 0)] + [(h * K * math.sqrt(2), vz(y) - z0) for y, h in FINIAL_SQUARE]
                + [(0, vz(FINIAL_SQUARE[-1][0]) - z0)], segments=4, phase=math.pi / 4)
        b.lathe("marble", (x, 0, z1), [(0, 0)] + [(h * K, vz(y) - z1) for y, h in FINIAL_ROUND]
                + [(0, vz(FINIAL_ROUND[-1][0]) - z1)], segments=32)
        yb, rb = FINIAL_BALL
        b.ellipsoid("marble", (x, 0, vz(yb)), (rb * K,) * 3, segments=32)
    build_crown(b)


def build_crown(b):
    """Crowning cartouche on the attic eave: a slab cut to the traced silhouette (huayuanmen_crown.json,
    via the relief manifest) with the tracing carved on both faces, and the ball on a short neck."""
    meta = relief_meta("crown")
    t = EST_CROWN_HALF_THICK
    b.prism_xz("marble", [((px - ATTIC_AXIS_PX) * K, vz(py)) for px, py in meta["silhouette"]], -t, t)
    x0, y0 = meta["box"][:2]
    for s in (-1, 1):
        b.relief("marble", "crown", x0 - (ATTIC_AXIS_PX - AXIS_X), y0, s * t, s)
    z0 = vz(CROWN_NECK[-1][0])   # neck foot, sunk into the cap's rim
    b.lathe("marble", (0, 0, z0), [(0, 0)] + [(w * K, vz(y) - z0) for y, w in CROWN_NECK[::-1]]
            + [(0, vz(CROWN_NECK[0][0]) - z0)])
    yb, rb = CROWN_BALL
    b.ellipsoid("marble", (0, 0, vz(yb)), (rb * K,) * 3, segments=32)


def build_walls(b):
    t = EST_WALL_HALF_THICK
    zc = Z_COPING_BOTTOM
    tc = t + 0.06
    coping = [(-tc, zc), (tc, zc), (tc, zc + 0.06), (0, Z_WALL_TOP), (-tc, zc + 0.06)]  # thin pitched coping
    for sx in (-1, 1):
        x0, x1 = sx * X_BODY, sx * (X_BODY + EST_WALL_LENGTH)
        b.box("plaster", x0, x1, -t, t, 0, zc)
        b.box("marble", x0, x1 + sx * 0.03, -(t + 0.03), t + 0.03, 0, 0.22)  # plinth course (inferred)
        b.prism_yz("marble", coping, col_x(RESSAUT_PILASTER[0], sx), x1 + sx * 0.05)
        for s in (-1, 1):
            y = s * t
            centres = [X_FIRST_PANEL + i * WALL_PANEL_PITCH for i in range(4)]
            strips = [X_BODY + 0.14] + [c + WALL_PANEL_PITCH / 2 for c in centres[:-1]] + \
                     [min(centres[-1] + WALL_PANEL_PITCH / 2, X_BODY + EST_WALL_LENGTH - 0.1)]
            for c in strips:
                b.box("marble", sx * (c - 0.085), sx * (c + 0.085), *sorted((y, y + s * 0.03)), 0.22, zc)
            for c in centres:
                build_wall_panel(b, sx * c, y, s)


WALL_PANEL_HALF = (161 * K, 106 * K)    # frame outer edge, x 2964-3286.5 and y 1669-1880.5 px
WALL_PANEL_Z = 1775                     # frame centre row (px)
WALL_FRAME_BAND = 0.02                  # moulding band height off the wall face (estimate)
WALL_FRAME_COVE = 6                     # sections across the cove
WALL_FRAME_ARC = 10                     # samples per traced corner arc
ORNAMENT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "huayuanmen_ornament.json")
WALL_ORNAMENT = ("wall_ornament", 140, 1682)  # traced panel: left edge 140 px left of the frame centre
                                              # (ornament axis 3129 px, frame 3125 px, as drawn) and top row


def frame_outline(arcs, origin, scale, a, h):
    """Closed outline (panel-centred metres) of one moulding line from its traced upper-left
    corner: each arc resampled to WALL_FRAME_ARC points so every line has matching samples."""
    corner = []
    for arc in arcs:
        p = np.asarray(arc, dtype=float)
        t = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        corner += [(np.interp(v, t, p[:, 0]), np.interp(v, t, p[:, 1]))
                   for v in np.linspace(0.0, t[-1], WALL_FRAME_ARC + 1)[:-1]]
    corner.append(tuple(arcs[-1][-1]))
    ul = [(-a + (x - origin[0]) * scale * K, h - (y - origin[1]) * scale * K) for x, y in corner]
    ur = [(-x, z) for x, z in reversed(ul)]
    return ul + ur + [(x, -z) for x, z in reversed(ur)] + [(x, -z) for x, z in reversed(ul)]


def build_wall_panel(b, cx, y, s):
    """Panel with the traced lobed-corner moulding (flat band, then a cove down to the field)
    and the traced cross-and-scroll ornament."""
    with open(ORNAMENT_JSON) as f:
        d = json.load(f)
    fr, zm = d["frame"], vz(WALL_PANEL_Z)
    line = {k: [(cx + x, zm + z) for x, z in frame_outline(fr[k], fr["origin"], d["album_scale"], *WALL_PANEL_HALF)]
            for k in ("outer", "band_inner", "cove_inner")}
    cove = []
    for i in range(1, WALL_FRAME_COVE):
        t = i / WALL_FRAME_COVE
        ring = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                for p, q in zip(line["band_inner"], line["cove_inner"])]
        cove.append((ring, y + s * WALL_FRAME_BAND * (1 - math.sqrt(1 - (1 - t) ** 2))))
    y_band, sink = y + s * WALL_FRAME_BAND, y - s * RELIEF_SINK
    # the cove's last ring sits just behind the face so it cuts the wall cleanly
    b.loft_xz("marble", [(line["outer"], sink), (line["outer"], y_band), (line["band_inner"], y_band), *cove,
                         (line["cove_inner"], y - s * 0.5 * RELIEF_SINK), (line["cove_inner"], sink)])
    name, left, top = WALL_ORNAMENT
    centre_px = AXIS_X - s * cx / K
    b.relief("marble", name, centre_px - left, top, y, s)


def build_ground(b):
    b.box("grass", -13, 13, -10, 10, -0.05, 0)
    # north: fan-shaped paving in concentric rings, then a straight path toward the bridge
    radii = [3.2, 2.4, 1.6]
    for i, r in enumerate(radii):
        pts = [(r * math.cos(a), GF + r * math.sin(a)) for a in (math.pi * k / 40 for k in range(41))]
        b.prism_xy("paving" if i % 2 == 0 else "pebble", pts, 0, 0.02 + 0.005 * i)
    b.box("pebble", -1.15, 1.15, GF + 3.0, 9.98, 0, 0.018)
    b.box("paving", -0.75, 0.75, GF + 3.0, 10, 0, 0.03)
    for sx in (-1, 1):
        b.box("paving", sx * 1.15, sx * 1.25, GF + 3.0, 10, 0, 0.035)
    b.box("paving", -X_BODY - 0.4, X_BODY + 0.4, GF, GF + 0.9, 0, 0.05)
    # south (not depicted): a plain paved approach, inferred
    b.box("paving", -X_BODY - 0.4, X_BODY + 0.4, -(GF + 0.9), -GF, 0, 0.05)
    b.box("paving", -0.9, 0.9, -10, -(GF + 0.9), 0, 0.03)


def find_shared_faces(col, min_overlap=0.005):
    """List visible flat faces (flat-shaded, or on a prism) of different parts that lie in the same plane and overlap.

    Coincident faces render as black patches in Cycles (each shadows the other), so the
    build must have none. Faces on the ground plane facing down are ignored.
    """
    buckets = {}
    for ob in col.objects:
        me = ob.data
        for poly in me.polygons:
            if poly.area < 1e-5 or (poly.use_smooth and not ob.get(FLAT_FACES)):
                continue
            n = poly.normal
            co = [me.vertices[i].co for i in poly.vertices]
            d = n.dot(co[0])
            if n.z < -0.99 and abs(d) < 1e-3:
                continue
            axis = max(range(3), key=lambda i: abs(n[i]))
            u, v = [i for i in range(3) if i != axis]
            bb = (min(c[u] for c in co), max(c[u] for c in co), min(c[v] for c in co), max(c[v] for c in co))
            key = (round(n.x, 3), round(n.y, 3), round(n.z, 3), round(d, 3))
            buckets.setdefault(key, []).append((ob.name, bb))
    hits = {}
    for key, faces in buckets.items():
        for i in range(len(faces)):
            for j in range(i + 1, len(faces)):
                (na, a), (nb, bb) = faces[i], faces[j]
                if na == nb:
                    continue
                if min(a[1], bb[1]) - max(a[0], bb[0]) > min_overlap and \
                        min(a[3], bb[3]) - max(a[2], bb[2]) > min_overlap:
                    hits.setdefault(tuple(sorted((na.rsplit(".", 1)[0], nb.rsplit(".", 1)[0]))), set()).add(key)
    return hits


def join_by_material(col):
    """One mesh per material keeps the glb small and the draw-call count low."""
    groups = {}
    for ob in list(col.objects):
        if ".relief." in ob.name:   # shared relief meshes stay instanced
            continue
        groups.setdefault(ob.data.materials[0].name, []).append(ob)
    for name, obs in groups.items():
        bm = bmesh.new()
        expected = 0
        for ob in obs:
            bm.from_mesh(ob.data)
            expected += len(ob.data.vertices)
        if len(bm.verts) != expected:
            raise RuntimeError(f"join {name}: {len(bm.verts)} verts, expected {expected}")
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(bpy.data.materials[name])
        for ob in obs:
            data = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(data)
        col.objects.link(bpy.data.objects.new(name, me))


# ---------------------------------------------------------------------------
# Scene, light, render, export
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


def setup_world_and_light(scene, azimuth_deg, elevation_deg):
    """Physical sky and one sun lamp sharing the same direction.

    Azimuth is a compass bearing from north (+Y) toward east (+X). Measured in Blender
    4.5: Nishita sun_rotation 0 puts the sun at +Y and 90 deg at +X, i.e. the same bearing.
    """
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = el
    sky.sun_rotation = az
    sky.air_density = 1.2
    sky.dust_density = 1.5
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.35
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.0
    sun.angle = math.radians(1.5)
    ob = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(ob)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    ob.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()


def setup_render(scene, samples, res_x, res_y):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = res_x, res_y
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 90


def render_view(scene, out_dir, name, location, target, lens):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_end = 500
    cam = bpy.data.objects.new(name, cam_data)
    scene.collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    path = os.path.join(out_dir, f"huayuanmen-{name}.webp")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    report_exposure(path)
    return path


def report_exposure(path):
    """Numeric exposure check: mean level and share of clipped pixels."""
    img = bpy.data.images.load(path)
    px = img.pixels[:]
    lum = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4 * 7)]
    n = len(lum)
    print(f"EXPOSURE {os.path.basename(path)}: mean={sum(lum) / n:.3f} "
          f"white={sum(v > 0.98 for v in lum) / n:.3%} black={sum(v < 0.02 for v in lum) / n:.3%}")
    bpy.data.images.remove(img)


def save_thumb(src, dst, width, height):
    img = bpy.data.images.load(src)
    img.scale(width, height)
    img.file_format = "WEBP"
    img.save(filepath=dst, quality=88)
    bpy.data.images.remove(img)


def export_glb(path, col):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in col.objects:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_draco_mesh_compression_enable=False,
                              export_cameras=False, export_lights=False,
                              # No material has a texture, so UVs only add weight (about 0.6 MB).
                              export_texcoords=False)
    print(f"GLB {path}: {os.path.getsize(path) / 1e6:.2f} MB")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--no-render", action="store_true")
    return p.parse_args(argv)


# Summer evening in Beijing: low sun in the west-north-west, the only time the north face is lit.
SUN_AZIMUTH, SUN_ELEVATION = 300, 20
RES = (1600, 1040)
THUMB = (720, 468)
VIEWS = {  # name: (camera location, target, lens mm); the documented north face looks to +Y
    "hero": ((-6.5, 11.5, 1.7), (0, 0, 2.4), 35),
    "front": ((0, 13, 2.6), (0, 0, 2.6), 50),
    "side": ((-12.6, 3.4, 2.5), (0, 0.3, 2.6), 50),  # from the west: the wall hides a pure profile
    "oblique": ((11, 13, 9.5), (0, 0, 1.6), 35),
}


def main():
    args = parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    scene = reset_scene()
    mats = make_materials()
    col = bpy.data.collections.new("huayuanmen")
    scene.collection.children.link(col)
    b = Builder(col, mats)
    for section, fn in (("body", build_body), ("doors", build_doors),
                        ("north", lambda bb: build_face(bb, 1)), ("south", lambda bb: build_face(bb, -1)),
                        ("entablature", build_entablature), ("attic", build_attic),
                        ("walls", build_walls), ("ground", build_ground)):
        b.section = section
        fn(b)
    print(f"PARTS {b.count}")
    shared = find_shared_faces(col)
    print(f"SHARED_FACES {sum(len(v) for v in shared.values())}")
    for (pa, pb), keys in sorted(shared.items()):
        for key in sorted(keys):
            print(f"  SHARED {pa} <-> {pb} plane={key}")
    join_by_material(col)
    export_glb(os.path.join(out, "huayuanmen.glb"), col)
    if args.no_render:
        return
    # render-only ground reaching the horizon (the glb keeps its small lawn)
    env = bpy.data.collections.new("environment")
    scene.collection.children.link(env)
    Builder(env, mats).box("grass", -200, 200, -200, 200, -0.06, -0.002)
    setup_world_and_light(scene, SUN_AZIMUTH, SUN_ELEVATION)
    setup_render(scene, args.samples, *RES)
    for name, (loc, target, lens) in VIEWS.items():
        path = render_view(scene, out, name, loc, target, lens)
        if name == "hero":
            save_thumb(path, os.path.join(out, "huayuanmen-thumb.webp"), *THUMB)


if __name__ == "__main__":
    main()
