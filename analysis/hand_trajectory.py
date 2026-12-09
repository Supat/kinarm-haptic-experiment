"""Hand trajectory of one spidar_v2 / spidar_v3 trial.

Reads the 1 kHz Right_Hand / Left_Hand points plus the task's analog channels
(ball_x, ball_y, Fx, Fy) from a Dexterit-E trial and draws three panels on a
common colour scheme: the workspace path of hand and ball, the hand's
displacement around the impact, and the contact force. The hand that moved
(larger displacement range) is the one plotted.

Run:  .venv/bin/python analysis/hand_trajectory.py spidarv3exp/<exam>.zip [--trial 03_12_06] [--seed N]
Without --trial a random test trial (TP 2..) is picked; --seed fixes the pick.
Output: analysis/results/<exam>/hand_<trial>.png (or --out).
"""
import argparse
import glob
import os
import random
import sys
import tempfile
import zipfile

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c3dparams import read_params, read_frames, events  # noqa: E402
from spidar_psychometric import PROTOCOLS, DRAW  # noqa: E402

C_HAND, C_BALL, C_FORCE = "#257de0", "#f47230", "#00b894"
C_TEXT, C_TEXT2, C_GRID, C_BAND = "#191919", "#666666", "#e4e4e4", "#f1f1f1"


def unpack(src):
    if os.path.isdir(src):
        return src, os.path.basename(os.path.normpath(src))
    d = tempfile.mkdtemp(prefix="exam_")
    zipfile.ZipFile(src).extractall(d)
    return d, os.path.splitext(os.path.basename(src))[0]


def protocol_of(root):
    try:
        txt = open(os.path.join(root, "exam_info_3.txt"), errors="replace").read().lower()
    except OSError:
        return "spidar_v3"
    return "spidar_v2" if "spidar_v2" in txt else "spidar_v3"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exam")
    ap.add_argument("--trial", help="trial file stem, e.g. 03_12_06")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out")
    a = ap.parse_args()
    root, name = unpack(a.exam)
    proto = PROTOCOLS[protocol_of(root)]
    files = sorted(glob.glob(os.path.join(root, "raw", "*.c3d")))
    if a.trial:
        f = os.path.join(root, "raw", a.trial + ".c3d")
    else:
        tests = [p for p in files if read_params(p).get("TRIAL", {}).get("TP", [1])[0] in proto["cond"]]
        random.seed(a.seed)
        f = random.choice(tests)
    stem = os.path.splitext(os.path.basename(f))[0]
    P = read_params(f)
    tp = P["TRIAL"]["TP"][0]
    size, speed = proto["cond"].get(tp, ("standard", proto["standard"]))
    ev = events(P)
    pts, an, lab = read_frames(f)
    t = np.arange(pts.shape[0]) / P["POINT"]["RATE"][0]
    A = {l: an[:, i] for i, l in enumerate(lab["analog"])}
    # the hand that moved
    hi = max(range(len(lab["points"])), key=lambda i: np.ptp(pts[:, i, :2], axis=0).sum())
    hand = lab["points"][hi].replace("_", " ")
    hx, hy = pts[:, hi, 0], pts[:, hi, 1]
    bx, by, fx = A["ball_x"], A["ball_y"], A["Fx"]
    t_rel, t_c0, t_c1 = ev.get("BALL_RELEASE"), ev.get("CONTACT_START"), ev.get("CONTACT_END")
    answer = "test heavier" if "RESPONSE_SECOND" in ev else "standard heavier" if "RESPONSE_FIRST" in ev else "no answer"
    pre = (t > t_rel - 0.3) & (t < t_rel)
    x0, y0 = hx[pre].mean(), hy[pre].mean()
    win = (t > t_rel - 0.3) & (t < t_c1 + 0.8)
    v_c = float(np.interp(t_c0, t, A["ball_v"]))
    f_pk = float(fx.min())
    d_pk = float(np.hypot(hx[win] - x0, hy[win] - y0).max() * 1000)

    fig, ax = plt.subplots(3, 1, figsize=(7.6, 9.6), sharex=True)
    for x in ax:
        x.spines[["top", "right"]].set_visible(False)
        x.spines[["left", "bottom"]].set_color(C_GRID)
        x.tick_params(colors=C_TEXT2, labelsize=9)
        x.grid(True, color=C_GRID, lw=0.6)
        x.set_axisbelow(True)
    # A: approach, x against time
    a0 = ax[0]
    tw = t[win] - t_c0
    a0.plot(tw, bx[win] * 100, color=C_BALL, lw=2, label="ball centre")
    a0.plot(tw, hx[win] * 100, color=C_HAND, lw=2, label=hand)
    a0.plot(t_rel - t_c0, bx[t > t_rel][0] * 100, "o", ms=8, mfc="white", mec=C_BALL, mew=2)
    a0.plot(0, float(np.interp(t_c0, t, bx)) * 100, "o", ms=8, color=C_BALL)
    a0.annotate("release", (t_rel - t_c0, bx[t > t_rel][0] * 100), xytext=(6, 2), textcoords="offset points", color=C_BALL, fontsize=9)
    a0.annotate("contact", (0, float(np.interp(t_c0, t, bx)) * 100), xytext=(6, 6), textcoords="offset points", color=C_BALL, fontsize=9)
    a0.annotate(hand, (tw[0], hx[win][0] * 100), xytext=(0, 6), textcoords="offset points", color=C_HAND, fontsize=9)
    a0.set_ylabel("x, Kinarm global (cm)", color=C_TEXT2, fontsize=9)
    a0.set_title("A  Ball approach and hand position along x", loc="left", fontsize=10, color=C_TEXT)
    a0.legend(frameon=False, fontsize=9, loc="upper right")
    a0.axvspan(0, t_c1 - t_c0, color=C_BAND, zorder=0)
    a0.axvline(t_rel - t_c0, color=C_TEXT2, lw=0.8, ls=":")
    # B: hand displacement
    a1 = ax[1]
    a1.plot(tw, (hx[win] - x0) * 1000, color=C_HAND, lw=2, label="x (same direction as the ball)")
    a1.plot(tw, (hy[win] - y0) * 1000, color=C_HAND, lw=1.4, ls=(0, (3, 2)), label="y")
    a1.set_ylabel("hand displacement (mm)", color=C_TEXT2, fontsize=9)
    a1.set_title("B  %s displacement from its pre-release position" % hand, loc="left", fontsize=10, color=C_TEXT)
    a1.legend(frameon=False, fontsize=9, loc="upper left")
    # C: force
    a2 = ax[2]
    a2.plot(tw, fx[win], color=C_FORCE, lw=2)
    a2.set_ylabel("Fx on hand (N)", color=C_TEXT2, fontsize=9)
    a2.set_xlabel("time from CONTACT_START (s)", color=C_TEXT2, fontsize=9)
    a2.set_title("C  Contact force from the task model", loc="left", fontsize=10, color=C_TEXT)
    for x in (a1, a2):
        x.axvspan(0, t_c1 - t_c0, color=C_BAND, zorder=0)
        x.axvline(t_rel - t_c0, color=C_TEXT2, lw=0.8, ls=":")
    a1.text(t_rel - t_c0, a1.get_ylim()[1], " ball release", color=C_TEXT2, fontsize=8, va="top")
    a2.text(t_c1 - t_c0, a2.get_ylim()[0], "  contact %.0f ms" % ((t_c1 - t_c0) * 1000), color=C_TEXT2, fontsize=8, va="bottom")
    fig.suptitle("%s   trial %s\nTP %d: %s ball (drawn r %.1f cm), slope %.1f cm, %.2f m/s at contact\n"
                 "answer: %s   |   peak hand displacement %.1f mm, peak |Fx| %.1f N"
                 % (name, stem, tp, size, DRAW.get(size, 3.0), proto["slope"][speed], v_c, answer, d_pk, abs(f_pk)),
                 fontsize=9.5, color=C_TEXT, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", name, "hand_%s.png" % stem)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=150)
    print(out)
    print("hand=%s release=%.3f contact=%.3f..%.3f v=%.2f peak_disp=%.1fmm peak_Fx=%.1fN answer=%s"
          % (hand, t_rel, t_c0, t_c1, v_c, d_pk, f_pk, answer))


if __name__ == "__main__":
    main()
