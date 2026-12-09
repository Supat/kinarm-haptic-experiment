"""Anticipatory hand behaviour before the impact, spidar_v2 / spidar_v3 exam.

A descriptive secondary analysis: does the hand move toward the ball, and press
the handle toward it, before contact while the ball is already hidden behind
the occluder? Reported as the phenomenon and its limits in this protocol; the
protocol was not designed to characterise anticipatory timing (flight time
varies by only ~30 ms across rungs).

Per trial (anticipation.csv):
  onset_from_release_s / onset_before_contact_s  first time the hand speed toward
        the ball exceeds 5 mm/s and stays above it into contact (NaN if never)
  v_pre_mm_s        hand speed toward the ball over the 30 ms ending 5 ms before contact
  disp_pre_mm       hand displacement toward the ball from release to contact
  preload_N         handle force toward the ball, last 100 ms before contact,
                    minus the pre-release baseline (force sensor x)
  occluded_before_contact_s  time between the ball vanishing and contact
  knockback_mm      displacement from the position at contact to the post-impact minimum
  impulse_Ns        integral of the task's contact force over the contact
  peak_Fx_N, contact_ms, flight_s, v_ball

Figures: anticipation_timing.png  (mean displacement, speed, pre-load vs time)
         anticipation_outcome.png (knock-back vs pre-contact speed, standard trials;
                                   per-rung means)
Run:  .venv/bin/python analysis/anticipation.py spidarv3exp/<exam>.zip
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
from hand_trajectory import unpack, protocol_of, C_HAND, C_BALL, C_FORCE, C_TEXT, C_TEXT2, C_GRID, C_BAND  # noqa: E402
from spidar_psychometric import PROTOCOLS  # noqa: E402

THR = 5.0                      # mm/s, onset threshold
T0, T1, DT = -0.55, 0.02, 0.001
tw = np.arange(T0, T1 + DT / 2, DT)


def smooth_vel(x, win=21):
    return np.gradient(np.convolve(x, np.ones(win) / win, mode="same"), DT)


def main():
    root, name = unpack(sys.argv[1])
    proto = PROTOCOLS[protocol_of(root)]
    rows, D, V, FS = [], [], [], []
    for f in sorted(glob.glob(os.path.join(root, "raw", "*.c3d"))):
        P = read_params(f)
        if "TRIAL" not in P:
            continue
        ev = events(P)
        if not {"BALL_RELEASE", "CONTACT_START", "CONTACT_END"} <= set(ev):
            continue
        pts, an, lab = read_frames(f)
        L = lab["analog"]
        t = np.arange(pts.shape[0]) / P["POINT"]["RATE"][0]
        hi = max(range(len(lab["points"])), key=lambda i: np.ptp(pts[:, i, :2], axis=0).sum())
        side = lab["points"][hi].split("_")[0]
        hx = pts[:, hi, 0] * 1000
        fx = an[:, L.index("Fx")]
        fsx = an[:, L.index(side + "_FS_ForceX")]
        bx, bv = an[:, L.index("ball_x")], an[:, L.index("ball_v")]
        rel, c0, c1 = ev["BALL_RELEASE"], ev["CONTACT_START"], ev["CONTACT_END"]
        ir, ic = int(np.searchsorted(t, rel)), int(np.searchsorted(t, c0))
        # sign: +x = side the ball comes from (ball travels toward -x)
        sgn = 1.0 if bx[ir] > hx[ir] / 1000 else -1.0
        hx, fsx = sgn * hx, sgn * fsx
        base = (t > rel - 0.3) & (t < rel)
        x0, fs0 = hx[base].mean(), fsx[base].mean()
        v = smooth_vel(hx)
        pre = (t >= rel) & (t < c0)
        idx = np.where(pre & (v > THR))[0]
        onset = np.nan
        if len(idx):
            last = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)[-1]
            if t[last[-1]] > c0 - 0.02:
                onset = t[last[0]]
        v_pre = np.polyfit(np.arange(30) * DT, hx[ic - 35:ic - 5], 1)[0]
        x_occ = bx[ir] - 0.20
        i_occ = np.where((t > rel) & (bx < x_occ))[0]
        t_occ = t[i_occ[0]] if len(i_occ) else np.nan
        w = (t >= c0) & (t < c0 + 0.4)
        tp = P["TRIAL"]["TP"][0]
        size, speed = proto["cond"].get(tp, ("standard", proto["standard"]))
        rows.append(dict(
            trial=os.path.splitext(os.path.basename(f))[0], trial_num=P["TRIAL"]["TRIAL_NUM"][0], tp=tp,
            size=size, speed=speed, hand=side, v_ball=round(float(np.interp(c0, t, bv)), 3),
            flight_s=round(c0 - rel, 3), occluded_before_contact_s=round(c0 - t_occ, 3),
            onset_from_release_s=round(onset - rel, 3), onset_before_contact_s=round(c0 - onset, 3),
            v_pre_mm_s=round(float(v_pre), 2), disp_pre_mm=round(float(hx[ic - 5] - hx[ir]), 3),
            preload_N=round(float(fsx[ic - 100:ic].mean() - fs0), 3),
            knockback_mm=round(float(hx[w].min() - hx[ic - 5]), 3),
            impulse_Ns=round(float(np.sum(fx[(t >= c0) & (t <= c1)]) * DT), 4),
            peak_Fx_N=round(float(fx.min()), 2), contact_ms=round((c1 - c0) * 1000, 1)))
        D.append(np.interp(tw + c0, t, hx - x0)); V.append(np.interp(tw + c0, t, v)); FS.append(np.interp(tw + c0, t, fsx - fs0))
    D, V, FS = map(np.array, (D, V, FS))
    n = len(rows)
    g = lambda k: np.array([r[k] for r in rows], float)
    speeds, sizes = np.array([r["speed"] for r in rows]), np.array([r["size"] for r in rows])
    flight, occ = g("flight_s").mean(), g("occluded_before_contact_s")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", name)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "anticipation.csv"), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)

    def style(ax):
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(C_GRID)
        ax.tick_params(colors=C_TEXT2, labelsize=9)
        ax.grid(True, color=C_GRID, lw=0.6); ax.set_axisbelow(True)

    # ---- Figure 1: timing -------------------------------------------------
    fig, ax = plt.subplots(3, 1, figsize=(7.6, 9.0), sharex=True)
    for a in ax:
        style(a)
        a.axvspan(-occ.mean(), 0, color=C_BAND, zorder=0)
        a.axvline(-flight, color=C_TEXT2, lw=0.8, ls=":")
        a.axvline(0, color=C_TEXT2, lw=0.8)
    for arr, a, lab_, col in ((D, ax[0], "hand displacement toward ball (mm)", C_HAND),
                              (V, ax[1], "hand speed toward ball (mm/s)", C_HAND),
                              (FS, ax[2], "handle force toward ball (N)", C_FORCE)):
        m, s = arr.mean(0), arr.std(0)
        a.fill_between(tw, m - s, m + s, color=col, alpha=0.18, lw=0)
        a.plot(tw, m, color=col, lw=2.2)
        a.set_ylabel(lab_, color=C_TEXT2, fontsize=9)
    ax[0].set_ylim(-0.5, 2.0); ax[1].set_ylim(-5, 15); ax[2].set_ylim(-0.15, 0.4)
    ax[1].axhline(THR, color=C_TEXT2, lw=0.8, ls="--")
    ax[1].text(T0 + 0.01, THR, " onset threshold %.0f mm/s" % THR, color=C_TEXT2, fontsize=8, va="bottom")
    ax[0].text(-flight, 1.95, " ball release", color=C_TEXT2, fontsize=8, va="top")
    ax[0].text(-occ.mean(), 1.95, "ball hidden ", color=C_TEXT2, fontsize=8, va="top", ha="right")
    ax[0].text(0.003, -0.45, "contact", color=C_TEXT2, fontsize=8, va="bottom")
    ax[0].set_title("A  Hand position relative to its pre-release mean", loc="left", fontsize=10, color=C_TEXT)
    ax[1].set_title("B  Hand speed (positive = toward the ball)", loc="left", fontsize=10, color=C_TEXT)
    ax[2].set_title("C  Force on the handle toward the ball (force sensor, baseline removed)", loc="left", fontsize=10, color=C_TEXT)
    ax[2].set_xlabel("time from CONTACT_START (s)", color=C_TEXT2, fontsize=9)
    on_c, on_r, vp, pl = g("onset_before_contact_s"), g("onset_from_release_s"), g("v_pre_mm_s"), g("preload_N")
    fig.suptitle("%s   anticipation before impact, mean ± 1 SD over %d trials\n"
                 "onset %.0f ± %.0f ms before contact (%.0f ± %.0f ms after release), detected in %d trials\n"
                 "speed at contact %.1f ± %.1f mm/s, toward the ball in %d of %d; pre-load %.2f ± %.2f N; ball hidden for the last %.0f ms"
                 % (name, n, np.nanmean(on_c) * 1000, np.nanstd(on_c) * 1000, np.nanmean(on_r) * 1000, np.nanstd(on_r) * 1000,
                    np.sum(~np.isnan(on_c)), vp.mean(), vp.std(), (vp > 0).sum(), n, pl.mean(), pl.std(), occ.mean() * 1000),
                 fontsize=9, color=C_TEXT, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(out, "anticipation_timing.png"), dpi=150)

    # ---- Figure 2: outcome ------------------------------------------------
    fig, ax = plt.subplots(1, 3, figsize=(11.5, 4.3), gridspec_kw=dict(width_ratios=[1.5, 1, 1]))
    for a in ax:
        style(a)
    std = speeds == proto["standard"]
    x, y = vp[std], g("knockback_mm")[std]
    b, a0 = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    ax[0].scatter(x, y, s=22, color=C_HAND, alpha=0.6, lw=0)
    xx = np.linspace(x.min(), x.max(), 2)
    ax[0].plot(xx, a0 + b * xx, color=C_TEXT, lw=1.4)
    ax[0].set_xlabel("hand speed toward ball at contact (mm/s)", color=C_TEXT2, fontsize=9)
    ax[0].set_ylabel("knock-back from contact position (mm)", color=C_TEXT2, fontsize=9)
    ax[0].set_title("A  Standard-speed trials, identical impulse, n=%d\n     r = %.2f, slope %.2f mm per mm/s" % (std.sum(), r, b),
                    loc="left", fontsize=10, color=C_TEXT)
    xs = [proto["v"][sp] for sp in proto["speeds"]]
    dflight = (g("flight_s")[speeds == proto["speeds"][0]].mean() - g("flight_s")[speeds == proto["speeds"][-1]].mean()) * 1000
    for a, key, col, lab_, ttl in ((ax[1], "v_pre_mm_s", C_HAND, "hand speed toward ball at contact (mm/s)", "B  Anticipation per rung, mean ± SE"),
                                   (ax[2], "knockback_mm", C_BALL, "knock-back (mm)", "C  Knock-back per rung, mean ± SE")):
        vals = [g(key)[speeds == sp] for sp in proto["speeds"]]
        a.errorbar(xs, [v.mean() for v in vals], yerr=[v.std() / np.sqrt(len(v)) for v in vals], fmt="o", color=col, ms=6, capsize=3, lw=1.4)
        a.set_ylabel(lab_, color=C_TEXT2, fontsize=9)
        a.set_xlabel("nominal approach speed (m/s)", color=C_TEXT2, fontsize=9)
        a.set_title(ttl, loc="left", fontsize=10, color=C_TEXT)
    fig.suptitle("%s   consequence of anticipation: knock-back after the impact   (flight time differs by only %.0f ms across rungs)"
                 % (name, dflight), fontsize=9.5, color=C_TEXT, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(out, "anticipation_outcome.png"), dpi=150)
    print(out)
    print("n=%d onset found %d  v_pre %.1f±%.1f (toward ball %d)  preload %.2f±%.2f  standard r=%.2f slope=%.2f" %
          (n, np.sum(~np.isnan(on_c)), vp.mean(), vp.std(), (vp > 0).sum(), pl.mean(), pl.std(), r, b))


if __name__ == "__main__":
    main()
