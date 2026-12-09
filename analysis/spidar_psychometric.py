"""Psychometric functions from a spidar_v2 or spidar_v3 exam archive.

Each test trial is the second ball of a standard + test pair and ends with a
2AFC answer ("which ball felt heavier"): RESPONSE_FIRST (the standard) or
RESPONSE_SECOND (the test). The physics are identical in every condition, so
the only physical difference is the approach speed set by SlopeLength; the
drawn size is a purely visual manipulation.

Protocols (auto-detected from exam_info_3.txt, or forced with --protocol):
  spidar_v2  TPs 2..10 = 3 sizes x 3 speeds (slope 10/15/25 cm), 5 reps
  spidar_v3  TPs 2..16 = 3 sizes x 5 speeds (slope 11.2..18.9 cm), 6 reps;
             the middle rung equals the standard (pure bias cell)

Outputs, in --out (default analysis/results/<exam-name>/):
  trials.csv       one row per trial: TP row, condition, size, speed, answer, timings
  summary.csv      per condition: n, k = "test felt heavier", proportion, Wilson 95% CI
  psychometric.png panel A: P(test heavier) vs approach speed, one curve per drawn size
                   panel B: P(test heavier) vs drawn radius, one line per speed
  psychometric_A.png panel A alone
  fits.csv         logistic fit per drawn size: PSE (speed judged equal to the
                   standard) and slope (speed change for 25% -> 75%)

Run:  .venv/bin/python analysis/spidar_psychometric.py spidarv2exp/<exam>.zip
Needs only numpy + matplotlib (no scipy): the logistic fit is a Newton MLE.
"""
import argparse
import csv
import glob
import math
import os
import sys
import tempfile
import zipfile

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c3dparams import read_params, events  # noqa: E402

# ---- engine model: contact speed from slope length ---------------------------
# a = (5/7) g sin25 - RollRes g = 2.863 m/s^2 on the slope, then the ball
# decelerates at RollRes g on the flat until the centre reaches s = 25 cm
# (3 cm ball + 2 cm hand). Matches the measured 0.76/0.93/1.19 m/s (v2 exam).
A_SLOPE = (5 / 7) * 9.81 * math.sin(math.radians(25)) - 0.01 * 9.81
A_FLAT = 0.01 * 9.81
S_CONTACT = 0.25


def v_contact(slope_cm):
    L = slope_cm / 100
    return round(math.sqrt(2 * A_SLOPE * L - 2 * A_FLAT * (S_CONTACT - L)), 2)


SIZES = ["small", "normal", "big"]
DRAW = {"small": 2.1, "normal": 3.0, "big": 4.2}          # cm

# ---- protocol tables (make_spidar_v2.py / make_spidar_v3.py) -----------------
PROTOCOLS = {
    "spidar_v2": dict(
        # Load rows 2..10 = SPIDAR conditions 1..9, size-major big/small/normal
        cond={2: ("big", "low"), 3: ("big", "normal"), 4: ("big", "high"),
              5: ("small", "low"), 6: ("small", "normal"), 7: ("small", "high"),
              8: ("normal", "low"), 9: ("normal", "normal"), 10: ("normal", "high")},
        speeds=["low", "normal", "high"],
        slope={"low": 10.0, "normal": 15.0, "high": 25.0},
        standard="normal", xlim=(0.60, 1.35), jit=0.012,
        # validated categorical palette (dataviz skill), fixed slot order
        c_speed={"low": "#257de0", "normal": "#f47230", "high": "#00b894"}),
    "spidar_v3": dict(
        # Load rows 2..16 = 15 conditions, size-major big/small/normal x s1..s5
        cond={2 + 5 * i + j: (sz, "s%d" % (j + 1))
              for i, sz in enumerate(("big", "small", "normal")) for j in range(5)},
        speeds=["s1", "s2", "s3", "s4", "s5"],
        slope={"s1": 11.2, "s2": 12.9, "s3": 15.0, "s4": 16.8, "s5": 18.9},
        standard="s3", xlim=(0.68, 1.32), jit=0.005,
        # five ordered speeds: ordinal blue ramp (steps 250..700), light->dark
        c_speed={"s1": "#84b9f3", "s2": "#519ced", "s3": "#257de0", "s4": "#1b64be", "s5": "#0e3d7e"}),
}
for _p in PROTOCOLS.values():
    _p["v"] = {sp: v_contact(L) for sp, L in _p["slope"].items()}
    _p["v_std"] = _p["v"][_p["standard"]]

# module-level v2 names kept for mock_size_effect.py
COND = PROTOCOLS["spidar_v2"]["cond"]
SPEEDS = PROTOCOLS["spidar_v2"]["speeds"]
SLOPE = PROTOCOLS["spidar_v2"]["slope"]
V_CONTACT = PROTOCOLS["spidar_v2"]["v"]
V_STANDARD = PROTOCOLS["spidar_v2"]["v_std"]

C_SERIES = {"small": "#257de0", "normal": "#f47230", "big": "#00b894"}
C_SPEED = PROTOCOLS["spidar_v2"]["c_speed"]
C_TEXT, C_TEXT2, C_GRID = "#191919", "#666666", "#e4e4e4"


def spread(ys, gap=0.075, lo=0.03, hi=0.97):
    """Nudge label y-positions apart so none are closer than gap (keeps order)."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for a, b in zip(order, order[1:]):
        if out[b] - out[a] < gap:
            out[b] = out[a] + gap
    shift = max(0.0, out[order[-1]] - hi)
    out = [max(lo, y - shift) for y in out]
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, min(p, max(0.0, c - h)), max(p, min(1.0, c + h))   # clamps absorb rounding at p = 0 / 1


def fit_logistic(x, k, n, iters=200):
    """MLE of P = 1/(1+exp(-(a + b x))) by Newton-Raphson on (a, b).
    Returns (a, b, pse = -a/b, converged). With few levels the slope can be
    unbounded (perfect separation); the step is damped and capped."""
    x = np.asarray(x, float); k = np.asarray(k, float); n = np.asarray(n, float)
    xm, xs = x.mean(), x.std() if x.std() > 0 else 1.0
    z = (x - xm) / xs
    a, b = 0.0, 1.0
    ok = False
    for _ in range(iters):
        eta = a + b * z
        p = 1 / (1 + np.exp(-eta))
        w = n * p * (1 - p)
        g = np.array([np.sum(k - n * p), np.sum((k - n * p) * z)])
        H = np.array([[np.sum(w), np.sum(w * z)], [np.sum(w * z), np.sum(w * z * z)]])
        if abs(np.linalg.det(H)) < 1e-12:
            break
        step = np.linalg.solve(H, g)
        step = np.clip(step, -2, 2)
        a, b = a + step[0], b + step[1]
        if abs(b) > 25:            # separation: slope runs away
            b = 25 * np.sign(b)
            break
        if np.all(np.abs(step) < 1e-8):
            ok = True
            break
    # back to raw x: eta = a + b (x - xm)/xs
    b_raw = b / xs
    a_raw = a - b * xm / xs
    pse = -a_raw / b_raw if b_raw != 0 else float("nan")
    return a_raw, b_raw, pse, ok


def detect_protocol(tmp):
    """Protocol name from exam_info_3.txt (field 2), else from the TP range."""
    for f in glob.glob(os.path.join(tmp, "**", "exam_info_*.txt"), recursive=True):
        with open(f, encoding="latin1") as fh:
            fields = fh.readline().strip().split(";")
        if len(fields) > 1 and fields[1] in PROTOCOLS:
            return fields[1]
    return None


def load_trials(zip_path, tmp, protocol=None):
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(tmp)
    protocol = protocol or detect_protocol(tmp)
    raw = []
    for f in sorted(glob.glob(os.path.join(tmp, "**", "raw", "*_*_*.c3d"), recursive=True)):
        P = read_params(f)
        raw.append((P["TRIAL"], events(P)))
    if protocol is None:
        protocol = "spidar_v3" if max(int(T["TP"][0]) for T, _ in raw) > 10 else "spidar_v2"
    pr = PROTOCOLS[protocol]
    rows = []
    for T, ev in raw:
        tp = int(T["TP"][0])
        answer = ("second" if "RESPONSE_SECOND" in ev else
                  "first" if "RESPONSE_FIRST" in ev else
                  "none" if "RESPONSE_NONE" in ev else "")
        sz, sp = pr["cond"].get(tp, ("standard", pr["standard"]))
        rows.append({
            "trial": int(T["TRIAL_NUM"][0]), "tp": tp, "is_error": int(T["IS_ERROR"][0]),
            "kind": "test" if tp in pr["cond"] else "standard",
            "cond": tp - 1 if tp in pr["cond"] else 0, "size": sz, "speed": sp,
            "draw_cm": DRAW.get(sz, DRAW["normal"]), "slope_cm": pr["slope"][sp],
            "v_contact": pr["v"][sp],
            "answer": answer,
            "t_release": ev.get("BALL_RELEASE", float("nan")),
            "t_contact": ev.get("CONTACT_START", float("nan")),
            "t_question": ev.get("QUESTION_ON", float("nan")),
            "t_response": ev.get("RESPONSE_FIRST", ev.get("RESPONSE_SECOND", ev.get("RESPONSE_NONE", float("nan")))),
            "hand_left_home": int("HAND_LEFT_HOME" in ev),
        })
    rows.sort(key=lambda r: r["trial"])
    for r in rows:
        r["rt_s"] = r["t_response"] - r["t_question"]
    return rows, protocol


def summarise(rows, protocol):
    """Per-condition counts (summ) and logistic fits per drawn size + pooled (fits)."""
    pr = PROTOCOLS[protocol]
    SP, V = pr["speeds"], pr["v"]
    tests = [r for r in rows if r["kind"] == "test" and not r["is_error"]]
    answered = [r for r in tests if r["answer"] in ("first", "second")]
    summ = {}
    for sz in SIZES:
        for sp in SP:
            sel = [r for r in answered if r["size"] == sz and r["speed"] == sp]
            n = len(sel); k = sum(r["answer"] == "second" for r in sel)
            p, lo, hi = wilson(k, n)
            summ[(sz, sp)] = dict(size=sz, speed=sp, draw_cm=DRAW[sz], slope_cm=pr["slope"][sp], v_contact=V[sp],
                                  n=n, k_test_heavier=k, p=p, ci_lo=lo, ci_hi=hi,
                                  rt_median_s=float(np.median([r["rt_s"] for r in sel])) if sel else float("nan"))
    fits = []
    xs = np.array([V[sp] for sp in SP])
    for sz in SIZES:
        k = [summ[(sz, sp)]["k_test_heavier"] for sp in SP]
        n = [summ[(sz, sp)]["n"] for sp in SP]
        a, b, pse, ok = fit_logistic(xs, k, n)
        jnd = math.log(3) / b if b else float("nan")     # (x75 - x25)/2 = ln3/b
        fits.append(dict(size=sz, draw_cm=DRAW[sz], n=sum(n), k=sum(k), a=a, b=b, pse_m_s=pse,
                         jnd_m_s=jnd, converged=ok))
    # pooled over sizes
    k = [sum(summ[(sz, sp)]["k_test_heavier"] for sz in SIZES) for sp in SP]
    n = [sum(summ[(sz, sp)]["n"] for sz in SIZES) for sp in SP]
    a, b, pse, ok = fit_logistic(xs, k, n)
    fits.append(dict(size="all", draw_cm=float("nan"), n=sum(n), k=sum(k), a=a, b=b, pse_m_s=pse,
                     jnd_m_s=math.log(3) / b if b else float("nan"), converged=ok))
    return summ, fits, tests, answered


RC = {"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": C_GRID,
      "axes.labelcolor": C_TEXT, "xtick.color": C_TEXT2, "ytick.color": C_TEXT2, "text.color": C_TEXT}


def style_axis(ax):
    ax.set_facecolor("white")
    ax.set_ylim(-0.03, 1.03); ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0", "25", "50", "75", "100 %"])
    ax.grid(axis="y", color=C_GRID, lw=0.8); ax.set_axisbelow(True)
    for sp_ in ("top", "right"):
        ax.spines[sp_].set_visible(False)
    ax.axhline(0.5, color=C_TEXT2, lw=0.8, ls=(0, (3, 3)))


def draw_panel_a(axA, protocol, summ, fits, prefix="A  ", xlim=None,
                 title="Psychometric function by drawn size (logistic fit)"):
    """Speed on x, one curve per drawn size, PSE in the right-hand labels."""
    pr = PROTOCOLS[protocol]
    SP, V, VSTD = pr["speeds"], pr["v"], pr["v_std"]
    xs = np.array([V[sp] for sp in SP])
    x0, x1 = xlim or pr["xlim"]
    xr_lab = x1 - 0.006 * (x1 - x0) / 0.75           # right-edge label x
    xx = np.linspace(x0, x1, 200)
    labA, curvesA = [], []
    jit = {"small": -pr["jit"], "normal": 0.0, "big": pr["jit"]}
    for sz, fit in zip(SIZES, fits):
        c = C_SERIES[sz]
        p = [summ[(sz, sp)]["p"] for sp in SP]
        lo = [summ[(sz, sp)]["ci_lo"] for sp in SP]
        hi = [summ[(sz, sp)]["ci_hi"] for sp in SP]
        x = xs + jit[sz]
        axA.errorbar(x, p, yerr=[np.array(p) - np.array(lo), np.array(hi) - np.array(p)],
                     fmt="o", color=c, ms=7, mec="white", mew=1.5, capsize=0, elinewidth=1.2, zorder=3)
        yy = 1 / (1 + np.exp(-(fit["a"] + fit["b"] * xx)))
        # a curve identical to an earlier one is drawn dashed on top so both stay visible
        dup = any(np.allclose(yy, prev) for prev in curvesA)
        axA.plot(xx, yy, color=c, lw=2, zorder=2 + dup, ls=(0, (5, 4)) if dup else "-")
        curvesA.append(yy)
        if fit["converged"]:
            axA.plot([fit["pse_m_s"]] * 2, [0.47, 0.53], color=c, lw=2, zorder=4)   # PSE tick
        labA.append((sz, float(yy[-1])))
    for (sz, _), y in zip(labA, spread([y for _, y in labA], hi=0.90)):
        same = [o for o, _ in labA if o != sz and all(summ[(o, sp)]["k_test_heavier"] == summ[(sz, sp)]["k_test_heavier"] for sp in SP)]
        ft = fits[SIZES.index(sz)]
        axA.text(xr_lab, y, f"{sz} ({DRAW[sz]:.1f} cm)" + (f"  PSE {ft['pse_m_s']:.2f} m/s" if ft["converged"] else "")
                 + (" = " + ", ".join(same) if same else ""),
                 color=C_TEXT, fontsize=9, va="center", ha="right", bbox=dict(fc="white", ec="none", pad=1))
    if not all(ft["converged"] for ft in fits[:3]):
        axA.text(xr_lab, 0.30, "fits saturated (cells at 0 % or 100 %):\nthe step lies between the two speeds\nthat bracket it; PSE not resolvable",
                 color=C_TEXT2, fontsize=8.5, va="center", ha="right")
    axA.axvline(VSTD, color=C_TEXT2, lw=0.8, ls=(0, (3, 3)))
    axA.text(VSTD + 0.008 * (x1 - x0) / 0.75, 0.02, f"standard\n{VSTD:.2f} m/s", color=C_TEXT2, fontsize=8.5, va="bottom")
    axA.set_xlim(x0, x1); axA.set_xticks(list(xs)); axA.set_xticklabels([f"{v:.2f}" for v in xs])
    axA.set_xlabel("approach speed of the test ball at contact (m/s)")
    axA.set_ylabel("\"test ball felt heavier\" (% of answers)")
    axA.set_title(prefix + title, loc="left", fontsize=11, pad=10)
    axA.legend(handles=[plt.Line2D([], [], color=C_SERIES[s], lw=2, marker="o", mec="white", label=f"drawn {s} {DRAW[s]:.1f} cm")
                        for s in SIZES],
               loc="upper left", frameon=False, fontsize=8.5, handlelength=1.6)   # PSE values sit in the right-hand labels


def analyse(rows, protocol, name, out):
    pr = PROTOCOLS[protocol]
    SP, V = pr["speeds"], pr["v"]
    os.makedirs(out, exist_ok=True)
    summ, fits, tests, answered = summarise(rows, protocol)
    n_cell = max(s["n"] for s in summ.values())

    with open(os.path.join(out, "trials.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(summ.values())).keys()))
        w.writeheader(); w.writerows(summ.values())
    with open(os.path.join(out, "fits.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fits[0].keys()))
        w.writeheader(); w.writerows(fits)

    # ---- figure --------------------------------------------------------------
    plt.rcParams.update(RC)
    fig, (axA, axB) = plt.subplots(1, 2, figsize=(12.5, 5.6), facecolor="white")
    fig.subplots_adjust(wspace=0.32, left=0.07, right=0.98, top=0.78, bottom=0.14)
    style_axis(axA); style_axis(axB)
    draw_panel_a(axA, protocol, summ, fits)

    # panel B: drawn size on x, one line per speed
    xr = np.array([DRAW[s] for s in SIZES])
    labB = []
    dxs = np.linspace(-0.05, 0.05, len(SP)) * (len(SP) - 1) / 2 if len(SP) > 1 else [0.0]
    for sp, dx in zip(SP, dxs):
        c = pr["c_speed"][sp]
        p = [summ[(sz, sp)]["p"] for sz in SIZES]
        lo = [summ[(sz, sp)]["ci_lo"] for sz in SIZES]
        hi = [summ[(sz, sp)]["ci_hi"] for sz in SIZES]
        axB.errorbar(xr + dx, p, yerr=[np.array(p) - np.array(lo), np.array(hi) - np.array(p)],
                     fmt="o-", color=c, ms=7, mec="white", mew=1.5, lw=2, capsize=0, elinewidth=1.2)
        labB.append((sp, p[-1]))
    for (sp, _), y in zip(labB, spread([y for _, y in labB])):
        axB.text(xr[-1] + 0.14, y, f"{sp} {V[sp]:.2f} m/s", color=C_TEXT, fontsize=9, va="center")
    axB.set_xlim(1.7, 5.3); axB.set_xticks(list(xr)); axB.set_xticklabels([f"{s}\n{DRAW[s]:.1f} cm" for s in SIZES])
    axB.set_xlabel("drawn ball radius (contact ball always 3.0 cm)")
    axB.set_title("B  Same data by drawn size, one line per speed", loc="left", fontsize=11, pad=32 if len(SP) > 3 else 20)
    axB.legend(handles=[plt.Line2D([], [], color=pr["c_speed"][s], lw=2, marker="o", mec="white",
                                   label=f"{s} {V[s]:.2f} m/s" + (" (standard)" if s == pr["standard"] else ""))
                        for s in SP],
               loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=3, columnspacing=1.2, frameon=False,
               fontsize=8.5, handlelength=1.6)   # above the axes: the data fill the panel

    n_err = sum(r["is_error"] for r in rows)
    fig.suptitle(f"{protocol} 2AFC: which ball felt heavier?   exam {name}   "
                 f"{len(rows)} trials, {len(answered)} answered test trials, {n_err} errors\n"
                 "Standard first, test second in every pair; physics identical, only drawn size and approach speed vary. "
                 f"Points: proportion with Wilson 95% CI (n = {n_cell} per cell).",
                 fontsize=10.5, x=0.07, ha="left", y=0.97)
    png = os.path.join(out, "psychometric.png")
    fig.savefig(png, dpi=150, facecolor="white")

    # standalone panel A
    figA, ax1 = plt.subplots(figsize=(7.2, 5.4), facecolor="white")
    figA.subplots_adjust(left=0.12, right=0.97, top=0.80, bottom=0.14)
    style_axis(ax1); draw_panel_a(ax1, protocol, summ, fits, prefix="")
    figA.suptitle(f"{protocol} 2AFC: which ball felt heavier?   exam {name}\n"
                  f"{len(answered)} answered test trials, standard first and test second in every pair;\n"
                  f"physics identical, only drawn size and approach speed vary. Wilson 95% CI, n = {n_cell} per point.",
                  fontsize=9.5, x=0.12, ha="left", y=0.975)
    figA.savefig(os.path.join(out, "psychometric_A.png"), dpi=150, facecolor="white")
    plt.close("all")

    # ---- console report ------------------------------------------------------
    print(f"exam {name} ({protocol}): {len(rows)} trials, {len(tests)} test trials, {len(answered)} answered, {n_err} errors")
    print("\n%-7s %-7s %5s %3s %3s %6s  %-14s %s" % ("size", "speed", "m/s", "n", "k", "p", "95% CI", "median RT"))
    for sz in SIZES:
        for sp in SP:
            s = summ[(sz, sp)]
            print("%-7s %-7s %5.2f %3d %3d %6.2f  [%.2f, %.2f]    %.2f s" % (sz, sp, V[sp], s["n"], s["k_test_heavier"], s["p"], s["ci_lo"], s["ci_hi"], s["rt_median_s"]))
    print("\nlogistic fits (x = contact speed, m/s):")
    for ft in fits:
        print("  %-7s n=%2d k=%2d  PSE=%.3f m/s  slope b=%.1f /(m/s)  JND(ln3/b)=%.3f  %s" %
              (ft["size"], ft["n"], ft["k"], ft["pse_m_s"], ft["b"], ft["jnd_m_s"], "" if ft["converged"] else "(not converged / separation)"))
    print("\nwrote", out)
    return summ, fits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip")
    ap.add_argument("--out", default=None)
    ap.add_argument("--protocol", choices=sorted(PROTOCOLS), default=None,
                    help="force the protocol (default: read from exam_info, else from the TP range)")
    args = ap.parse_args()
    name = os.path.splitext(os.path.basename(args.zip))[0]
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", name)
    with tempfile.TemporaryDirectory() as tmp:
        rows, protocol = load_trials(args.zip, tmp, args.protocol)
    analyse(rows, protocol, name, out)


if __name__ == "__main__":
    main()
