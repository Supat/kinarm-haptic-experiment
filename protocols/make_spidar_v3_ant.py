"""Generate protocols/spidar_v3_ant.dtp - anticipation before impact.

Follow-up to spidar_v3 (docs/anticipation-experiment-notes.md). In v3 the
hand starts moving toward the ball ~50 ms before contact, but release-to-
contact time spans only 32 ms across the rungs, so "a fixed interval after
release" and "a fixed lead before the predicted arrival" cannot be told
apart, and every trial ends in contact. This protocol:

  1. varies FLIGHT TIME (release -> contact) over ~360 ms while the contact
     speed, ball mass and contact model are identical on every trial. Two
     levers, both protocol-only: the slope angle/length (a shallower, longer
     slope reaches the same speed later) and the track length (ball start
     row 2 = 30 cm from home as in v1-v3, row 5 = 40 cm). The angle for each
     slope length is solved so the speed AT CONTACT equals the v3 standard
     (25 deg, 15 cm slope, 30 cm track -> 0.916 m/s);
  2. varies the OCCLUDER independently: the ball vanishes 5 cm (as v3) or
     12 cm before contact. v3 could not separate "movement triggered by the
     ball disappearing" from "movement timed to arrival" (onset fell within
     10 ms of the vanish); here the hidden interval is crossed with flight
     time;
  3. adds CATCH trials (HapticsOn = 0): the ball rolls, vanishes and the
     impact is withheld. Unseen behind the occluder the ball still meets the
     hand, so CONTACT_START is stamped at the expected arrival - the
     alignment event for the catch-trial window.

Design: 5 flight times x 2 occluder distances = 10 conditions (TPs 1-10),
REPS contact trials each, plus CATCH_REPS catch trials each (TPs 11-20 =
same condition, force off). No standard/test pairing and no 2AFC question:
the reach to the answer zones would contaminate the window after contact.
Contact trials run in shuffled mini-blocks of 10 (every condition once);
catch trials are inserted at random with none in the first 10 trials and
never two in a row.

Regress movement onset (from BALL_RELEASE) on flight time: slope ~0 =
release-locked, ~1 = arrival-locked; then check whether onset follows the
vanish time instead (the two occluder distances shift it by ~75 ms at a
given flight time).

The subject sees the track geometry (slope length, start point) before the
release, so flight time is predictable from the display - intended. The
40 cm start point (Target row 5, x = 17.75) has NOT been tried on the lab
display; if it is off-screen, move row 5 in Dexterit-E and regenerate with
TRACK2 changed (angles depend on it).

Requires the 2026-12-08 build (one impact per trial).

Run:  py -3.12 -I protocols/make_spidar_v3_ant.py
Deterministic (seeded): rerunning reproduces the same file.
"""
import math
import random
from pathlib import Path

OUT = Path(__file__).with_name("spidar_v3_ant.dtp")

REPS = 12         # contact trials per condition  -> 120
CATCH_REPS = 2    # catch trials per condition    ->  20  (14 % of 140)
SEED = 20261209

# ---- physics (mirrors Ball_Engine) --------------------------------------------
G, CRR, DT = 9.81, 0.01, 0.001
R_BALL, R_HAND = 3.0, 2.0                 # cm; contact at track - (R_BALL + R_HAND)
TRACK1, TRACK2 = 30.0, 40.0               # cm, slope top -> home (Target rows 2, 5)

def contact_dist(track):
    return (track - R_BALL - R_HAND) / 100.0

def vc2(theta_deg, L, D):
    """Speed^2 at contact: slope gain minus rolling loss over the whole run."""
    return 2 * (5 / 7) * G * math.sin(math.radians(theta_deg)) * L - 2 * CRR * G * D

VC2_STD = vc2(25.0, 0.15, contact_dist(TRACK1))      # the v1-v3 standard

def angle_for(L_cm, track):
    """Slope angle giving the standard contact speed for this slope/track."""
    L, D = L_cm / 100.0, contact_dist(track)
    return math.degrees(math.asin((VC2_STD + 2 * CRR * G * D) / (2 * (5 / 7) * G * L)))

def simulate(theta_deg, L_cm, track, occl_cm):
    """Engine integration, hand fixed at home: (flight s, hidden s, v contact)."""
    th, L, D = math.radians(theta_deg), L_cm / 100.0, contact_dist(track)
    s = v = t = 0.0
    t_hide = None
    while s < D:
        a = (5 / 7) * G * math.sin(th) if s < L else 0.0
        if v > 1e-4:
            a -= CRR * G
        v += a * DT
        s += v * DT
        t += DT
        if t_hide is None and s >= occl_cm / 100.0:
            t_hide = t
    return t, t - t_hide, v

# Five flight-time levels: (name, track cm, BallTarget row, SlopeLength cm)
FLIGHT = [("f1", TRACK1, 2, 10.0), ("f2", TRACK1, 2, 15.0), ("f3", TRACK1, 2, 22.0),
          ("f4", TRACK2, 5, 24.0), ("f5", TRACK2, 5, 33.0)]
HIDE = [5.0, 12.0]                        # cm of travel hidden before contact

# ---- tables -----------------------------------------------------------------
# Load columns: BallMass BallRadius SlopeAngle SlopeLength FlatLength RollRes
#               Kc Bc Fmax HapticsOn TransientAmp TransientFreq DrawRadius
#               OccludeDist
BASE = [0.2, R_BALL, None, None, 10.0, CRR, 2000.0, 10.0, 20.0, 1, 0.0, 150.0, 3.0, None]

conds = []                                # (name, target row, load row values)
for name, track, trow, L in FLIGHT:
    for hide in HIDE:
        r = BASE[:]
        r[2] = round(angle_for(L, track), 2)
        r[3] = L
        r[13] = track - R_BALL - R_HAND - hide
        conds.append(("%s/h%d" % (name, hide), trow, track, r))
NC = len(conds)                           # 10

def catch(r):
    c = r[:]
    c[9] = 0                              # HapticsOn off: impact withheld
    return c

loadtable = [c[3] for c in conds] + [catch(c[3]) for c in conds]    # rows 1-10, 11-20
assert len(loadtable) == 20

# Rows 3/4 are the 2AFC zones of v2/v3, unused here (AskQuestion = 0) but
# kept so the rows mean the same thing in every spidar protocol.
targettable = [[-22.25, 10.0, 0.0, 1.5, "255255255"],   # home ring @ display centre
               [-22.25 + TRACK1, 10.0, 0.0, 0.0, "0"],  # slope top, 30 cm track
               [-26.25, 2.0, 2.5, 3.0, "0"],            # (zone FIRST, unused)
               [-18.25, 2.0, 2.5, 3.0, "0"],            # (zone SECOND, unused)
               [-22.25 + TRACK2, 10.0, 0.0, 0.0, "0"]]  # slope top, 40 cm track
targettable += [[0.0, 0.0, 0.0, 0.0, "0"] for _ in range(32 - len(targettable))]

# TP columns: HomeTarget BallTarget Load HoldTime DelayMin DelayMax Timeout
#             AskQuestion.  TP k = condition k (contact), TP k+10 = its catch.
tptable = [[1, conds[(k - 1) % NC][1], k, 1000, 500, 1500, 0, 0] for k in range(1, 2 * NC + 1)]
tptable += [[0]*8 for _ in range(100 - len(tptable))]

# ---- trial sequence -----------------------------------------------------------
rng = random.Random(SEED)
contact_seq, prev = [], None
for _ in range(REPS):
    order = list(range(1, NC + 1))
    rng.shuffle(order)
    if order[0] == prev:
        order[0], order[1] = order[1], order[0]
    contact_seq += order
    prev = order[-1]
catches = []
for _ in range(CATCH_REPS):
    order = list(range(NC + 1, 2 * NC + 1))
    rng.shuffle(order)
    catches += order
# one catch per chosen gap (gap g = before contact trial g): distinct gaps ->
# never two catches in a row; gaps start at 10 -> none in the first 10 trials
gaps = sorted(rng.sample(range(10, len(contact_seq)), len(catches)))
seq, ci = [], 0
for g, tp in enumerate(contact_seq):
    if ci < len(gaps) and gaps[ci] == g:
        seq.append(catches[ci]); ci += 1
    seq.append(tp)
assert ci == len(catches) and len(seq) == NC * (REPS + CATCH_REPS)
assert all(not (a > NC and b > NC) for a, b in zip(seq, seq[1:]))
assert all(tp <= NC for tp in seq[:10])
# Dexterit-E's get_tp_list_from_expr splits ONLY on commas; a space-separated
# list is one giant token and fails task load with "contains invalid value".
blockseq = ", ".join(str(n) for n in seq)               # 140 trials

blocktable = [[blockseq, 1, "", False, 1]]
blocktable += [["", 0, "", False, 0] for _ in range(50 - len(blocktable))]

analog = [["ball_x", "m"], ["ball_y", "m"], ["ball_v", "m/s"], ["pen", "m"],
          ["Fx", "N"], ["Fy", "N"], ["phase", ""], ["s", "m"],
          ["scal1", ""], ["scal2", ""], ["tq_s", "Nm"], ["tq_e", "Nm"],
          ["mon", ""], ["runstat", ""], ["m37_r1", ""], ["m37_r2", ""]]
analog_inputs = [[n, u, 1.0, 0.0, "", True] for n, u in analog]

loadtable_defs = [["BallMass", "float"], ["BallRadius", "float"],
                  ["SlopeAngle", "float"], ["SlopeLength", "float"],
                  ["FlatLength", "float"], ["RollRes", "float"],
                  ["Kc", "float"], ["Bc", "float"], ["Fmax", "float"],
                  ["HapticsOn", "int"], ["TransientAmp", "float"],
                  ["TransientFreq", "float"], ["DrawRadius", "float"],
                  ["OccludeDist", "float"]]

# ---- emit -------------------------------------------------------------------
def tag(name, body):
    return "\t<%s>\n\t\t%s\n\t</%s>\n" % (name, body, name)

parts = ['<?xml version="1.0" ?>\n<task_protocol>\n']
parts.append(tag("analog_inputs", repr(analog_inputs)))
parts.append(tag("blocktable", repr(blocktable)))
parts.append(tag("code", "''"))
parts.append(tag("data_rate", "1000"))
parts.append(tag("description", repr(
    "SPIDAR port v3_ant, anticipation: 5 flight times (0.38-0.74 s release to "
    "contact) x 2 occluder distances (5/12 cm before contact) at one constant "
    "contact speed (0.916 m/s); catch trials (TPs 11-20, force off) %d %%; "
    "no question; seed %d, %d trials"
    % (round(100.0 * CATCH_REPS / (REPS + CATCH_REPS)), SEED, len(seq)))))
parts.append(tag("feedback_mode", "3"))
parts.append(tag("gaze_feedback_mode", "0"))
parts.append(tag("instructions", "''"))
parts.append(tag("instructions_default", "u''"))
parts.append(tag("last_modified", "'2026-12-09  10:00 AM'"))
parts.append(tag("loadtable", repr(loadtable)))
parts.append(tag("loadtable_defs", repr(loadtable_defs)))
parts.append(tag("name", "'spidar_v3_ant'"))
parts.append(tag("pause_behaviour", "0"))
parts.append(tag("random_seed", "1"))
parts.append(tag("targetfor_ep", "['Handle', ['Active', 0, -44], True]"))
parts.append(tag("targetfor_exo", "('Fingertip', ['Active', 30, 90], True)"))
parts.append(tag("targettable", repr(targettable)))
parts.append(tag("targettable_defs",
    "[['X', 'float'], ['Y', 'float'], ['VisRadius', 'float'], "
    "['LogRadius', 'float'], ['Colour', 'colour']]"))
parts.append(tag("tasklevelparams", "[['ApproachDir', '90.00'], ['HandRadius', '2.00']]"))
parts.append(tag("tasklevelparams_defs", "[['HandRadius', 'float'], ['ApproachDir', 'float']]"))
parts.append(tag("tptable", repr(tptable)))
parts.append(tag("tptable_defs",
    "[['HomeTarget', 'target'], ['BallTarget', 'target'], ['Load', 'load'], "
    "['HoldTime', 'int'], ['ReleaseDelayMin', 'int'], ['ReleaseDelayMax', 'int'], "
    "['TrialTimeout', 'int'], ['AskQuestion', 'int']]"))
# 1 = error trials (hand-left-home aborts) are re-queued at the END of the
# block (BKIN semantics). No pairing here, so repeats are ordinary trials.
parts.append(tag("use_repeat_trial_flag", "1"))
parts.append(tag("version", "3.5"))
parts.append(tag("video", "''"))
parts.append("</task_protocol>\n")

OUT.write_text("".join(parts), encoding="ascii")
print("wrote %s  (%d trials: %d contact + %d catch)" % (OUT, len(seq), NC * REPS, NC * CATCH_REPS))
print("TP  cond    track  slope  angle   occl   flight  hidden  v_contact")
for k, (name, trow, track, r) in enumerate(conds, 1):
    fl, hid, v = simulate(r[2], r[3], track, r[13])
    assert abs(v - math.sqrt(VC2_STD)) < 0.005, (name, v)
    print("%2d  %-6s  %4.0f   %4.1f   %5.2f   %4.1f   %.3f   %.3f   %.3f"
          % (k, name, track, r[3], r[2], r[13], fl, hid, v))
print("sequence head:", blockseq[:60], "...")
