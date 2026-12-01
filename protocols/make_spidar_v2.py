"""Generate protocols/spidar_v2.dtp - spidar_v1 plus the two SPIDAR features
the student ran manually: the impact occluder and the per-pair question.

Same design and SAME SEED as spidar_v1 (one physical ball; conditions vary
only DrawRadius and SlopeLength; standard before every test trial; 45 pairs),
plus:
  - OccludeDist (Load col 14) = 20 cm for ALL conditions: a fixed "paper on
    the screen" occluder edge, like the student's. The ball vanishes at the
    same spot every trial (no positional cue to the condition) and arrives
    there at visibly different speeds (0.76/0.93/1.07 m/s); the final
    ~66/54/44 ms (low/normal/high) and the impact itself are unseen - the
    natural covariation a physical occluder produces. Contact is at
    s = 25 cm, so values must stay below 25 to hide anything; values
    <= 15 would make normal and high visually identical (same angle, so
    trajectories only diverge past the shorter slope's foot). Timing is
    protocol data - change the value and regenerate, no rebuild.
  - AskQuestion (TP col 8) = 1 on test TPs only: after the SECOND ball of
    each pair the task shows the 2AFC question (which ball felt heavier).
    Response zones are Target Table rows 3 (FIRST) and 4 (SECOND) - the
    chart hardcodes rows 3/4, so keep them there. Subject dwells 700 ms in
    a zone to answer; RESPONSE_FIRST/SECOND/NONE event codes in the c3d.

Requires the 2026-11-30 build (QUESTION chart + 14-col Load / 8-col TP).

Run:  py -3.12 -I protocols/make_spidar_v2.py
Deterministic (seeded): rerunning reproduces the same file.
"""
import random
from pathlib import Path

OUT = Path(__file__).with_name("spidar_v2.dtp")

REPS = 5          # repetitions of each of the 9 test conditions
SEED = 20261126   # same seed as spidar_v1 -> identical trial sequence

# ---- tables -----------------------------------------------------------------
# Load columns: BallMass BallRadius SlopeAngle SlopeLength FlatLength RollRes
#               Kc Bc Fmax HapticsOn TransientAmp TransientFreq DrawRadius
#               OccludeDist
OCCLUDE = 20.0    # fixed occluder edge (cm from slope top), all conditions
BASE = [0.2, 3.0, 25.0, None, 10.0, 0.01, 2000.0, 10.0, 20.0, 1, 0.0, 150.0, None, OCCLUDE]
SPEED = {"low": 10.0, "normal": 15.0, "high": 25.0}     # SlopeLength (cm)
SIZE = {"small": 2.1, "normal": 3.0, "big": 4.2}        # DrawRadius (cm)

# SPIDAR condition order: 1..3 big x low/normal/high, 4..6 small, 7..9 normal
conds = [("big", "low"), ("big", "normal"), ("big", "high"),
         ("small", "low"), ("small", "normal"), ("small", "high"),
         ("normal", "low"), ("normal", "normal"), ("normal", "high")]

def load_row(size, speed):
    r = BASE[:]
    r[3] = SPEED[speed]
    r[12] = SIZE[size]
    return r

loadtable = [load_row("normal", "normal")]              # row 1 = standard
loadtable += [load_row(sz, sp) for sz, sp in conds]     # rows 2..10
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
tptable = [[1, 2, k, 1000, 500, 1500, 0, 0 if k == 1 else 1] for k in range(1, 11)]
tptable += [[0]*8 for _ in range(100 - len(tptable))]

# ---- trial sequence: standard (TP 1) before every test trial ----------------
rng = random.Random(SEED)
seq, prev = [], None
for _ in range(REPS):
    order = list(range(2, 11))
    rng.shuffle(order)
    if order[0] == prev:
        order[0], order[1] = order[1], order[0]
    for k in order:
        seq += [1, k]
    prev = order[-1]
# Dexterit-E's get_tp_list_from_expr splits ONLY on commas; a space-separated
# list is one giant token and fails task load with "contains invalid value".
blockseq = ", ".join(str(n) for n in seq)               # 90 trials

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
    "SPIDAR port v2: v1 design (3 drawn sizes x 3 approach speeds, constant "
    "contact physics, standard before every test; seed %d, %d reps, %d trials) "
    "plus a fixed occluder edge at 20 cm (ball and impact hidden, same spot "
    "every trial) and a 2AFC heaviness question after "
    "each pair" % (SEED, REPS, len(seq)))))
parts.append(tag("feedback_mode", "3"))
parts.append(tag("gaze_feedback_mode", "0"))
parts.append(tag("instructions", "''"))
parts.append(tag("instructions_default", "u''"))
parts.append(tag("last_modified", "'2026-12-01  09:00 AM'"))
parts.append(tag("loadtable", repr(loadtable)))
parts.append(tag("loadtable_defs", repr(loadtable_defs)))
parts.append(tag("name", "'spidar_v2'"))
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
