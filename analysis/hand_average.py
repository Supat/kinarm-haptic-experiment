"""Average hand response across all trials of a spidar_v2 / spidar_v3 exam.

Every trial (standard and test) is aligned on CONTACT_START; the moving hand's
x displacement from its pre-release position (mean of the 0.3 s before
BALL_RELEASE) and the task's contact force Fx are averaged over trials.
Positive x = toward the side the ball comes from.

Run:  .venv/bin/python analysis/hand_average.py spidarv3exp/<exam>.zip
Output: analysis/results/<exam>/hand_average.png and hand_average.csv
"""
import csv
import glob
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c3dparams import read_params, read_frames, events  # noqa: E402
from hand_trajectory import unpack, protocol_of, C_HAND, C_FORCE, C_TEXT, C_TEXT2, C_GRID, C_BAND  # noqa: E402
from spidar_psychometric import PROTOCOLS  # noqa: E402

T0, T1, DT = -0.3, 0.8, 0.001
tw = np.arange(T0, T1 + DT / 2, DT)


def main():
    root, name = unpack(sys.argv[1])
    proto = PROTOCOLS[protocol_of(root)]
    rows, hx_all, fx_all, skipped = [], [], [], []
    for f in sorted(glob.glob(os.path.join(root, "raw", "*.c3d"))):
        P = read_params(f)
        if "TRIAL" not in P:
            continue
        ev = events(P)
        if not {"BALL_RELEASE", "CONTACT_START", "CONTACT_END"} <= set(ev):
            skipped.append(os.path.basename(f)); continue
        pts, an, lab = read_frames(f)
        t = np.arange(pts.shape[0]) / P["POINT"]["RATE"][0]
        hi = max(range(len(lab["points"])), key=lambda i: np.ptp(pts[:, i, :2], axis=0).sum())
        hx = pts[:, hi, 0]
        fx = an[:, lab["analog"].index("Fx")]
        t_rel, t_c0, t_c1 = ev["BALL_RELEASE"], ev["CONTACT_START"], ev["CONTACT_END"]
        x0 = hx[(t > t_rel - 0.3) & (t < t_rel)].mean()
        d = np.interp(tw + t_c0, t, hx - x0) * 1000
        F = np.interp(tw + t_c0, t, fx)
        tp = P["TRIAL"]["TP"][0]
        size, speed = proto["cond"].get(tp, ("standard", proto["standard"]))
        pre = d[(tw > -0.1) & (tw < 0)]
        rows.append(dict(trial=os.path.splitext(os.path.basename(f))[0], tp=tp, size=size, speed=speed,
                         hand=lab["points"][hi], contact_ms=round((t_c1 - t_c0) * 1000, 1),
                         drift_pre100ms_mm=round(float(pre[-1] - pre[0]), 3),
                         peak_disp_mm=round(float(d[(tw >= 0) & (tw < 0.4)].min()), 3),
                         peak_Fx_N=round(float(F.min()), 2)))
        hx_all.append(d); fx_all.append(F)
    H, Fm = np.array(hx_all), np.array(fx_all)
    n = len(H)
    mH, sH, mF, sF = H.mean(0), H.std(0), Fm.mean(0), Fm.std(0)
    speeds = np.array([r["speed"] for r in rows])

    fig, ax = plt.subplots(3, 1, figsize=(7.6, 9.6), sharex=True)
    for x in ax:
        x.spines[["top", "right"]].set_visible(False)
        x.spines[["left", "bottom"]].set_color(C_GRID)
        x.tick_params(colors=C_TEXT2, labelsize=9)
        x.grid(True, color=C_GRID, lw=0.6); x.set_axisbelow(True)
        x.axvspan(0, np.mean([r["contact_ms"] for r in rows]) / 1000, color=C_BAND, zorder=0)
    a0, a1, a2 = ax
    for d in H:
        a0.plot(tw, d, color=C_HAND, lw=0.5, alpha=0.12)
    a0.fill_between(tw, mH - sH, mH + sH, color=C_HAND, alpha=0.18, lw=0)
    a0.plot(tw, mH, color=C_HAND, lw=2.2)
    a0.set_ylabel("hand x displacement (mm)", color=C_TEXT2, fontsize=9)
    a0.set_title("A  Hand x, all %d trials (thin), mean (thick) and ±1 SD band" % n, loc="left", fontsize=10, color=C_TEXT)
    a0.set_ylim(np.percentile(H.min(1), 5) - 1, np.percentile(H.max(1), 95) + 1)
    for sp in proto["speeds"]:
        m = speeds == sp
        if not m.any():
            continue
        lab_ = "%s  %.2f m/s  (n=%d)" % (sp, proto["v"][sp], m.sum())
        a1.plot(tw, H[m].mean(0), color=proto["c_speed"][sp], lw=2, label=lab_)
    a1.set_ylabel("hand x displacement (mm)", color=C_TEXT2, fontsize=9)
    a1.set_title("B  Mean hand x by approach speed (standard trials counted at %s)" % proto["standard"], loc="left", fontsize=10, color=C_TEXT)
    a1.legend(frameon=False, fontsize=8.5, loc="lower right", title="speed", title_fontsize=8.5)
    a2.fill_between(tw, mF - sF, mF + sF, color=C_FORCE, alpha=0.18, lw=0)
    a2.plot(tw, mF, color=C_FORCE, lw=2.2)
    a2.set_ylabel("Fx on hand (N)", color=C_TEXT2, fontsize=9)
    a2.set_xlabel("time from CONTACT_START (s)", color=C_TEXT2, fontsize=9)
    a2.set_title("C  Contact force, mean and ±1 SD", loc="left", fontsize=10, color=C_TEXT)
    drift = np.array([r["drift_pre100ms_mm"] for r in rows]); pk = np.array([r["peak_disp_mm"] for r in rows])
    fig.suptitle("%s   %d trials aligned on CONTACT_START, x positive = toward the ball\n"
                 "pre-contact drift (last 100 ms) %.2f ± %.2f mm   peak displacement %.2f ± %.2f mm   contact %.0f ms"
                 % (name, n, drift.mean(), drift.std(), pk.mean(), pk.std(), np.mean([r["contact_ms"] for r in rows])),
                 fontsize=9.5, color=C_TEXT, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", name)
    os.makedirs(out, exist_ok=True)
    fig.savefig(os.path.join(out, "hand_average.png"), dpi=150)
    with open(os.path.join(out, "hand_average.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(os.path.join(out, "hand_average.png"))
    print("n=%d skipped=%s hands=%s" % (n, skipped, sorted(set(r["hand"] for r in rows))))
    print("drift %.2f±%.2f mm (positive in %d/%d trials)  peak %.2f±%.2f mm  Fx %.1f±%.1f N"
          % (drift.mean(), drift.std(), (drift > 0).sum(), n, pk.mean(), pk.std(),
             np.mean([r["peak_Fx_N"] for r in rows]), np.std([r["peak_Fx_N"] for r in rows])))


if __name__ == "__main__":
    main()
