"""Generate protocols/spidar_v3.dtp - graded-speed psychometric version.

The v2 pilot showed the three SPIDAR speeds (0.76/0.93/1.20 m/s, +-30 %
around the standard) saturate the 2AFC: every cell off the standard speed
was 0 % or 100 %, so the logistic slope and any size-induced PSE shift are
unresolvable. v3 keeps the v2 machinery (fixed 20 cm occluder edge, 2AFC
heaviness question after each pair, standard before every test) and replaces
the speed axis with a 5-step ladder that brackets the standard finely:

    test speed (m/s)   0.80   0.86   0.93*  0.98   1.04     (* = standard)
    SlopeLength (cm)   11.2   12.9   15.0   16.8   18.9

Speeds follow v = sqrt(2*a*L) with a = (5/7)*g*sin(25 deg) - RollRes*g
= 2.863 m/s^2; the middle rung is exactly the standard's 15.0 cm, so the
matched pair is physically identical (its 2AFC rate measures the response
bias / time-order error, common to all sizes). All slopes stay below the
20 cm occluder edge, so every condition is hidden before contact and the
visible track geometry is unchanged from v2.

Design: 5 speeds x 3 drawn sizes (2.1/3.0/4.2 cm) x REPS reps
      = 90 pairs = 180 trials at REPS = 6 (n = 6 per psychometric point;
        drop to 2 sizes or lower REPS for a shorter session).

Requires the 2026-11-30 build or later (QUESTION chart, 14-col Load /
8-col TP); the 2026-12-01 occluder-latch build is recommended so the
rebound stays hidden.

Run:  py -3.12 -I protocols/make_spidar_v3.py
Deterministic (seeded): rerunning reproduces the same file.
"""
import random
from pathlib import Path

OUT = Path(__file__).with_name("spidar_v3.dtp")

REPS = 6          # repetitions of each of the 15 test conditions
SEED = 20261201

# ---- tables -----------------------------------------------------------------
# Load columns: BallMass BallRadius SlopeAngle SlopeLength FlatLength RollRes
#               Kc Bc Fmax HapticsOn TransientAmp TransientFreq DrawRadius
#               OccludeDist
OCCLUDE = 20.0    # fixed occluder edge (cm from slope top), all conditions
BASE = [0.2, 3.0, 25.0, None, 10.0, 0.01, 2000.0, 10.0, 20.0, 1, 0.0, 150.0, None, OCCLUDE]
# SlopeLength (cm) -> foot speed (m/s): 11.2->0.80, 12.9->0.86, 15.0->0.927
# (= standard), 16.8->0.98, 18.9->1.04
SPEED = {"s1": 11.2, "s2": 12.9, "s3": 15.0, "s4": 16.8, "s5": 18.9}
SIZE = {"small": 2.1, "normal": 3.0, "big": 4.2}        # DrawRadius (cm)

# 15 test conditions, size-major (TPs 2..16):
#   2-6 big s1..s5, 7-11 small s1..s5, 12-16 normal s1..s5
conds = [(sz, sp) for sz in ("big", "small", "normal")
         for sp in ("s1", "s2", "s3", "s4", "s5")]

def load_row(size, speed):
    r = BASE[:]
    r[3] = SPEED[speed]
    r[12] = SIZE[size]
    return r

loadtable = [load_row("normal", "s3")]                  # row 1 = standard
loadtable += [load_row(sz, sp) for sz, sp in conds]     # rows 2..16
loadtable += [[0.0]*9 + [0] + [0.0]*4 for _ in range(20 - len(loadtable))]

# Rows 3/4 = question response zones (FIRST/SECOND), 8 cm apart, 8 cm nearer
# the subject than home. VisRadius = drawn circle, LogRadius = dwell zone;
# Ball_Engine draws them itself during the question, so no colour needed.
targettable = [[-22.25, 10.0, 0.0, 1.5, "255255255"],   # home ring @ display centre
               [7.75, 10.0, 0.0, 0.0, "0"],             # slope top (30 cm track)
               [-26.25, 2.0, 2.5, 3.0, "0"],            # zone FIRST (digit 1)
               [-18.25, 2.0, 2.5, 3.0, "0"]]            # zone SECOND (digit 2)
targettable += [[0.0, 0.0, 0.0, 0.0, "0"] for _ in range(32 - len(targettable))]

# TP columns: HomeTarget BallTarget Load HoldTime DelayMin DelayMax Timeout
#             AskQuestion (1 on test TPs: the question follows Ball 2 of a pair)
tptable = [[1, 2, k, 1000, 500, 1500, 0, 0 if k == 1 else 1] for k in range(1, 17)]
tptable += [[0]*8 for _ in range(100 - len(tptable))]

# ---- trial sequence: standard (TP 1) before every test trial ----------------
rng = random.Random(SEED)
seq, prev = [], None
for _ in range(REPS):
    order = list(range(2, 17))
    rng.shuffle(order)
    if order[0] == prev:
        order[0], order[1] = order[1], order[0]
    for k in order:
        seq += [1, k]
    prev = order[-1]
# Dexterit-E's get_tp_list_from_expr splits ONLY on commas; a space-separated
# list is one giant token and fails task load with "contains invalid value".
blockseq = ", ".join(str(n) for n in seq)               # 180 trials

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
    "SPIDAR port v3, psychometric: 3 drawn sizes x 5 graded approach speeds "
    "(0.80-1.04 m/s bracketing the 0.93 standard; middle rung physically "
    "identical to the standard), fixed 20 cm occluder, 2AFC heaviness "
    "question after each pair; seed %d, %d reps, %d trials"
    % (SEED, REPS, len(seq)))))
parts.append(tag("feedback_mode", "3"))
parts.append(tag("gaze_feedback_mode", "0"))
parts.append(tag("instructions", "''"))
parts.append(tag("instructions_default", "u''"))
parts.append(tag("last_modified", "'2026-12-01  06:00 PM'"))
parts.append(tag("loadtable", repr(loadtable)))
parts.append(tag("loadtable_defs", repr(loadtable_defs)))
parts.append(tag("name", "'spidar_v3'"))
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
# block (BKIN semantics - unpaired with a fresh standard). CAVEAT for the
# paired comparison: the repeat's "first ball" is whatever ran before it at
# block end; exclude repeats from the 2AFC analysis, or set this to 0 and
# regenerate to drop re-queueing entirely (protocol-only change, no rebuild).
parts.append(tag("use_repeat_trial_flag", "1"))
parts.append(tag("version", "3.5"))
parts.append(tag("video", "''"))
parts.append("</task_protocol>\n")

OUT.write_text("".join(parts), encoding="ascii")
print("wrote %s  (%d trials: %d pairs of standard+test)" % (OUT, len(seq), len(seq)//2))
print("sequence head:", blockseq[:60], "...")
