"""Mock storyboard and condition matrix for the spidar_v2 protocol.

Geometry and styling follow task/ball_engine_eml.m (what the robot actually
draws) and the values in protocols/make_spidar_v2.py:
  home ring  (-22.25, 10) cm, LogRadius 1.5 cm   (Target row 1)
  slope top  (  7.75, 10) cm                     (Target row 2)
  zones      (-26.25,  2) and (-18.25, 2) cm     (Target rows 3 FIRST, 4 SECOND;
                                                  VisRadius 2.5, LogRadius 3.0)
  the ball rolls from the slope top toward the ring (right -> left),
  SlopeLength 10 / 15 / 25 cm sets the approach speed,
  DrawRadius 2.1 / 3.0 / 4.2 cm sets the drawn size (contact radius 3 cm always),
  OccludeDist = 20 cm (all conditions) hides the ball past a fixed edge
  and keeps it hidden for the rest of the trial (latched, 2026-12-01 build),
  AskQuestion = 1 on test trials shows the 2AFC question after the second ball.

Outputs: docs/mockups/spidar_storyboard.png, docs/mockups/spidar_conditions.png
Run:     .venv/bin/python sim/mock_spidar.py
"""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

# ---- protocol values (cm) ---------------------------------------------------
HOME = (-22.25, 10.0)
TOP = (7.75, 10.0)
ZONE = [(-26.25, 2.0), (-18.25, 2.0)]   # Target rows 3 (FIRST) and 4 (SECOND)
ZONE_VIS, ZONE_LOG = 2.5, 3.0
RING_R = 1.5
HAND_R = 2.0          # Task Wide HandRadius (haptic hand disk)
BALL_R = 3.0          # physics radius, identical in every condition
FLAT_MIN = 10.0       # FlatLength column (engine actually runs the flat to the ring edge)
SLOPE = {"low": 10.0, "normal": 15.0, "high": 25.0}
DRAW = {"small": 2.1, "normal": 3.0, "big": 4.2}
THETA = math.radians(25.0)
OCCLUDE = 20.0        # fixed occluder edge, cm from the slope top (all conditions)
BAR_W = 2.0           # drawn bar width (engine: barw)

DD = TOP[0] - HOME[0]                        # 30 cm track
UX = -1.0                                     # unit vector from top toward home (leftwards)
G = 981.0                                     # cm/s^2
A_SLOPE = (5 / 7) * G * math.sin(THETA)       # rolling-sphere acceleration on the slope
CRR = 0.01

# colours from the engine (0xRRGGBB)
C_FLAT = "#303030"
C_SEG = ["#5A5A5A", "#4F4F4F", "#444444", "#393939"]
C_TICK = "#C8C8C8"
C_BALL, C_BALL_HIT = "#F5C542", "#FFFFFF"
C_HIL, C_HIL_HIT = "#FFF3C0", "#F5E0A0"
C_RING, C_RING_IN = "#FFFFFF", "#2ECC71"
C_ZONE = "#303030"


def approach_speed(L):
    """Ball speed (cm/s) at the ring edge for slope length L (cm)."""
    v2 = 2 * A_SLOPE * L
    flat = (DD - RING_R - 0.5) - L
    v2 -= 2 * CRR * G * max(flat, 0)
    return math.sqrt(max(v2, 0))


def track(ax, L, ring_colour=C_RING, cursor=True, hand_at=None):
    """Draw the static scene exactly as the engine lays it out."""
    ax.set_facecolor("black")
    foot_x = TOP[0] + UX * L
    flat_len = max((DD - RING_R - 0.5) - L, 0)
    # 4 shaded slope segments, lightest at the top
    seg = L / 4
    for i in range(4):
        x0 = TOP[0] + UX * seg * i
        ax.add_patch(Rectangle((x0 + UX * seg, TOP[1] - BAR_W / 2), seg, BAR_W, color=C_SEG[i], lw=0))
    # flat run-out from the foot to the ring edge
    ax.add_patch(Rectangle((foot_x + UX * flat_len, TOP[1] - BAR_W / 2), flat_len, BAR_W, color=C_FLAT, lw=0))
    # foot tick (perpendicular)
    ax.plot([foot_x, foot_x], [TOP[1] - 1.4, TOP[1] + 1.4], color=C_TICK, lw=2)
    # home ring (hollow) and hand cursor
    ax.add_patch(Circle(HOME, RING_R, fill=False, ec=ring_colour, lw=2.2))
    if cursor:
        ax.add_patch(Circle(hand_at or HOME, 0.5, color="white"))
    ax.set_xlim(-32, 16); ax.set_ylim(-3, 19); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#444")


def ball(ax, s, rdraw, hit=False):
    """Ball at path distance s (cm from the slope top), drawn at rdraw."""
    x, y = TOP[0] + UX * s, TOP[1]
    ax.add_patch(Circle((x, y), rdraw, color=C_BALL_HIT if hit else C_BALL))
    ax.add_patch(Circle((x - 0.35 * rdraw, y + 0.35 * rdraw), 0.3 * rdraw, color=C_HIL_HIT if hit else C_HIL))


def contact_ghost(ax, s, colour="#888"):
    """Dashed outline of the contact ball (3 cm): the haptic size, or an occluded ball."""
    ax.add_patch(Circle((TOP[0] + UX * s, TOP[1]), BALL_R, fill=False, ec=colour, ls="--", lw=1))


def occluder_edge(ax):
    """Where the ball vanishes (the engine draws no edge; shown dotted for the reader)."""
    x = TOP[0] + UX * OCCLUDE
    ax.plot([x, x], [TOP[1] - 3.2, TOP[1] + 3.2], color="#8a7a3a", ls=":", lw=1)


def zones(ax, hand_in=None):
    """The 2AFC response zones (engine rows 10-17): circles with bar-segment digits 1 and 2."""
    dh, dw, bw = 1.4, 0.8, 0.35      # digit half-height, half-width, bar width (cm)
    for k, (zx, zy) in enumerate(ZONE):
        ax.add_patch(Circle((zx, zy), ZONE_VIS, color=C_RING_IN if hand_in == k else C_ZONE, ec="white", lw=1.4))
    x1, y1 = ZONE[0]
    ax.plot([x1, x1], [y1 - dh, y1 + dh], color="white", lw=bw * 10, solid_capstyle="butt")
    x2, y2 = ZONE[1]
    for (ax0, ay0, ax1, ay1) in [(-dw, dh, dw, dh), (dw, dh, dw, 0), (-dw, 0, dw, 0),
                                 (-dw, 0, -dw, -dh), (-dw, -dh, dw, -dh)]:
        ax.plot([x2 + ax0, x2 + ax1], [y2 + ay0, y2 + ay1], color="white", lw=bw * 10, solid_capstyle="butt")


S_CONTACT = DD - (BALL_R + HAND_R)            # ball centre at first contact (hand at ring centre)
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "mockups")

# ---- 1. storyboard of one test trial (standard condition values) -------------
L0, R0 = SLOPE["normal"], DRAW["normal"]
HAND_UP = (HOME[0], HOME[1] + 4.5)
fig, axes = plt.subplots(4, 3, figsize=(16, 13.2), facecolor="#111")
fig.subplots_adjust(wspace=0.05, hspace=0.38, left=0.02, right=0.98, top=0.925, bottom=0.02)
# (title, ring colour, ball path distance or None, ball visible, contact flash, hand position, zones hand_in)
steps = [
    ("1  WAIT_HOME  (ring white until a hand rests inside it)", C_RING, None, True, False, None, None),
    ("2  HOLD  (ring green; hold 1000 ms)", C_RING_IN, None, True, False, None, None),
    ("3  RELEASE_WAIT  (ball parked at the slope top; random 500 to 1500 ms)", C_RING_IN, 0.0, True, False, None, None),
    ("4  ROLLING  (BALL_RELEASE; accelerates on the slope, hand must stay)", C_RING_IN, L0 * 0.6, True, False, None, None),
    ("5  ROLLING, occluded  (past the 20 cm edge: OccludeDist, same spot every trial)", C_RING_IN, 22.0, False, False, None, None),
    ("6  IMPACT, unseen  (CONTACT_START; force on the hand, not drawn)", C_RING_IN, S_CONTACT, False, True, None, None),
    ("7  RINGDOWN  (CONTACT_END; rebound stays hidden: latched occluder)", C_RING_IN, S_CONTACT - 7.0, False, False, None, None),
    ("8  QUESTION  (test trials: QUESTION_ON; which ball felt heavier?)", C_RING_IN, None, True, False, None, -1),
    ("9  DWELL_SECOND -> RESP_SECOND  (700 ms in zone 2: RESPONSE_SECOND)", C_RING, None, True, False, ZONE[1], 1),
    ("10  RESP_NONE  (20 s with no answer: RESPONSE_NONE, error)", C_RING, None, True, False, (-22.25, 5.0), -1),
    ("11  ABORT  (hand left home in ROLLING: HAND_LEFT_HOME, re-queued)", C_RING, L0 * 0.6, True, False, HAND_UP, None),
    ("12  EndOfTrial  (logging off, 1 s, then the next TP row)", C_RING, None, True, False, None, None),
]
for ax, (title, rc, s, visible, hit, hand_at, zin) in zip(axes.flat, steps):
    track(ax, L0, rc, hand_at=hand_at)
    if zin is not None:
        zones(ax, hand_in=zin if zin >= 0 else None)
    if s is not None:
        if visible:
            ball(ax, s, R0, hit)
        else:
            contact_ghost(ax, s, colour="#8a7a3a")      # where the hidden ball is (not drawn by the engine)
            occluder_edge(ax)
    ax.set_title(title, color="#ddd", fontsize=8.6, loc="left", pad=5)
axes[1, 2].text(TOP[0] + UX * S_CONTACT, TOP[1] - 4.6, "hidden", color="#8a7a3a", fontsize=8, ha="center")
axes[2, 0].annotate("", xy=(TOP[0] + UX * (S_CONTACT - 7.0) + 4, TOP[1] - 3.8),
                    xytext=(TOP[0] + UX * S_CONTACT - 2, TOP[1] - 3.8),
                    arrowprops=dict(arrowstyle="->", color="#aaa"))
axes[2, 2].annotate("", xy=(ZONE[1][0] - 1.0, ZONE[1][1] + 3.6), xytext=(HOME[0] + 1.2, HOME[1] - 1.6),
                    arrowprops=dict(arrowstyle="->", color="#aaa"))
axes[3, 1].annotate("", xy=(HOME[0], HOME[1] + 3.6), xytext=(HOME[0], HOME[1] + 1.2),
                    arrowprops=dict(arrowstyle="->", color="#aaa"))
fig.suptitle("spidar_v2 trial storyboard, 14 chart states (test trial, standard values: drawn radius 3 cm, slope 15 cm)\n"
             "Subject display, top-down; ball starts right and rolls left into the resting hand, hidden past the dotted 20 cm edge; "
             "dashed = unseen contact ball",
             color="#eee", fontsize=11)
out1 = os.path.join(OUT_DIR, "spidar_storyboard.png")
fig.savefig(out1, dpi=140, facecolor=fig.get_facecolor())
print("wrote", os.path.abspath(out1))

# ---- 2. condition matrix: 3 drawn sizes x 3 approach speeds ------------------
sizes = ["small", "normal", "big"]
speeds = ["low", "normal", "high"]
cond_no = {("big", "low"): 1, ("big", "normal"): 2, ("big", "high"): 3,
           ("small", "low"): 4, ("small", "normal"): 5, ("small", "high"): 6,
           ("normal", "low"): 7, ("normal", "normal"): 8, ("normal", "high"): 9}
fig, axes = plt.subplots(3, 3, figsize=(13.5, 8.4), facecolor="#111")
fig.subplots_adjust(wspace=0.05, hspace=0.42, left=0.03, right=0.97, top=0.84, bottom=0.03)
for i, sz in enumerate(sizes):
    for j, sp in enumerate(speeds):
        ax = axes[i, j]
        L, rd = SLOPE[sp], DRAW[sz]
        track(ax, L, C_RING_IN)
        ball(ax, 0.0, rd)
        contact_ghost(ax, 0.0)
        occluder_edge(ax)
        v = approach_speed(L)
        ax.set_title(f"cond {cond_no[(sz, sp)]}: {sz} x {sp}\ndrawn {rd:.1f} cm, slope {L:.0f} cm, ~{v / 100:.2f} m/s at the hand",
                     color="#ddd", fontsize=9, loc="left", pad=4)
fig.suptitle("spidar_v2 condition matrix: drawn ball size (rows) x approach speed (columns)\n"
             "Dashed circle = the 3 cm contact ball the hand actually feels; identical mass, stiffness and force limit in every cell.\n"
             "The ball vanishes at the dotted edge 20 cm from the top (OccludeDist, all conditions): the last 66 / 54 / 44 ms and the impact are unseen.\n"
             "Standard (row 1 of the Load Table) = normal x normal; it precedes every test trial (90 trials, 5 reps).",
             color="#eee", fontsize=10.5)
out2 = os.path.join(OUT_DIR, "spidar_conditions.png")
fig.savefig(out2, dpi=140, facecolor=fig.get_facecolor())
print("wrote", os.path.abspath(out2))

# ---- 3. spidar_v3 condition matrix: 3 drawn sizes x 5-step speed ladder -------
# make_spidar_v3.py: TPs 2..16 size-major (big, small, normal) x s1..s5;
# the middle rung s3 (15 cm) equals the standard, so that pair is physically identical.
SLOPE_V3 = {"s1": 11.2, "s2": 12.9, "s3": 15.0, "s4": 16.8, "s5": 18.9}
cond_v3 = {(sz, sp): 1 + 5 * i + j for i, sz in enumerate(("big", "small", "normal"))
           for j, sp in enumerate(SLOPE_V3)}
fig, axes = plt.subplots(3, 5, figsize=(19, 7.9), facecolor="#111")
fig.subplots_adjust(wspace=0.04, hspace=0.42, left=0.02, right=0.98, top=0.83, bottom=0.02)
for i, sz in enumerate(sizes):
    for j, sp in enumerate(SLOPE_V3):
        ax = axes[i, j]
        L, rd = SLOPE_V3[sp], DRAW[sz]
        track(ax, L, C_RING_IN)
        ball(ax, 0.0, rd)
        contact_ghost(ax, 0.0)
        occluder_edge(ax)
        v = approach_speed(L)
        std = " (= standard)" if sz == "normal" and sp == "s3" else ""
        ax.set_title(f"cond {cond_v3[(sz, sp)]}: {sz} x {sp}{std}\ndrawn {rd:.1f} cm, slope {L:.1f} cm, ~{v / 100:.2f} m/s at the hand",
                     color="#ddd", fontsize=8.6, loc="left", pad=4)
fig.suptitle("spidar_v3 condition matrix: drawn ball size (rows) x 5-step speed ladder (columns)\n"
             "Slope 11.2 / 12.9 / 15.0 / 16.8 / 18.9 cm brackets the standard finely (about 0.79 to 1.05 m/s at the hand); "
             "s3 is the standard's own slope, so normal x s3 is a physically identical pair (bias cell).\n"
             "Dashed circle = the 3 cm contact ball; every slope ends before the dotted 20 cm occluder edge, so the visible track is unchanged from v2.\n"
             "Standard (Load row 1) precedes every test trial: 15 conditions x 6 reps = 90 pairs = 180 trials.",
             color="#eee", fontsize=10.5)
out3 = os.path.join(OUT_DIR, "spidar_v3_conditions.png")
fig.savefig(out3, dpi=140, facecolor=fig.get_facecolor())
print("wrote", os.path.abspath(out3))
