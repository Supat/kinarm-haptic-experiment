"""MOCKUP: what the spidar_v2 psychometric function would look like if the
drawn ball size shifted the heaviness judgement (a size-weight illusion).

Simulated data, not an exam. The standard is always the normal size at
0.92 m/s. Under the classic size-weight illusion the SMALLER-looking ball of
the same physical impact feels heavier, so its curve shifts LEFT (lower PSE:
a slower test ball already matches the standard) and the BIG ball's curve
shifts RIGHT. Speeds are sampled finely around the standard, which is what a
real psychometric design needs (the 3-level protocol only brackets the step).

Output: docs/mockups/psychometric_size_effect_mock.png
Run:    .venv/bin/python analysis/mock_size_effect.py
"""
import math
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spidar_psychometric import (fit_logistic, wilson, spread, SIZES, DRAW,
                                 C_SERIES, C_TEXT, C_TEXT2, C_GRID, V_STANDARD)  # noqa: E402

# ---- hypothetical truth -----------------------------------------------------
PSE = {"small": 0.86, "normal": 0.92, "big": 0.98}   # m/s at which the test feels equal to the standard
JND = 0.05                                           # m/s between 50 % and 75 % (same for all sizes)
SPEEDS = np.round(np.arange(0.74, 1.10 + 1e-9, 0.06), 2)   # 7 test speeds around the standard
N_PER = 10                                           # answers per point
rng = np.random.default_rng(20261201)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "mockups",
                   "psychometric_size_effect_mock.png")


def p_true(sz, v):
    return 1 / (1 + np.exp(-(v - PSE[sz]) / (JND / math.log(3))))


plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": C_GRID,
                     "axes.labelcolor": C_TEXT, "xtick.color": C_TEXT2, "ytick.color": C_TEXT2,
                     "text.color": C_TEXT})
fig, ax = plt.subplots(figsize=(7.2, 5.4), facecolor="white")
fig.subplots_adjust(left=0.12, right=0.97, top=0.80, bottom=0.14)
ax.set_facecolor("white")
ax.set_ylim(-0.03, 1.03); ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax.set_yticklabels(["0", "25", "50", "75", "100 %"])
ax.grid(axis="y", color=C_GRID, lw=0.8); ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.axhline(0.5, color=C_TEXT2, lw=0.8, ls=(0, (3, 3)))

xx = np.linspace(0.66, 1.15, 300)
jit = {"small": -0.006, "normal": 0.0, "big": 0.006}
labels, fits = [], {}
for sz in SIZES:
    c = C_SERIES[sz]
    k = rng.binomial(N_PER, p_true(sz, SPEEDS))
    n = np.full(len(SPEEDS), N_PER)
    p, lo, hi = zip(*[wilson(int(ki), int(ni)) for ki, ni in zip(k, n)])
    p, lo, hi = np.array(p), np.array(lo), np.array(hi)
    ax.errorbar(SPEEDS + jit[sz], p, yerr=[p - lo, hi - p], fmt="o", color=c, ms=6.5, mec="white",
                mew=1.5, capsize=0, elinewidth=1.1, zorder=3)
    a, b, pse, _ = fit_logistic(SPEEDS, k, n)
    fits[sz] = (a, b, pse)
    yy = 1 / (1 + np.exp(-(a + b * xx)))
    ax.plot(xx, yy, color=c, lw=2, zorder=2)
    # PSE tick on the 50 % line
    ax.plot([pse, pse], [0.47, 0.53], color=c, lw=2, zorder=4)
    labels.append((sz, float(yy[-1])))

ax.axvline(V_STANDARD, color=C_TEXT2, lw=0.8, ls=(0, (3, 3)))
ax.text(V_STANDARD + 0.006, 0.02, "standard\n0.92 m/s", color=C_TEXT2, fontsize=8.5, va="bottom")
ax.annotate("", xy=(fits["small"][2], 0.40), xytext=(fits["big"][2], 0.40),
            arrowprops=dict(arrowstyle="<->", color=C_TEXT2, lw=1))
ax.text((fits["small"][2] + fits["big"][2]) / 2, 0.36, "PSE shift = size effect",
        color=C_TEXT2, fontsize=8.5, ha="center", va="top")
ax.set_xlim(0.66, 1.15); ax.set_xticks(list(SPEEDS)); ax.set_xticklabels([f"{v:.2f}" for v in SPEEDS])
ax.set_xlabel("approach speed of the test ball at contact (m/s)")
ax.set_ylabel("\"test ball felt heavier\" (% of answers)")
ax.set_title("Psychometric function by drawn size (logistic fit)", loc="left", fontsize=11, pad=10)
ax.legend(handles=[plt.Line2D([], [], color=C_SERIES[s], lw=2, marker="o", mec="white",
                              label=f"drawn {s} {DRAW[s]:.1f} cm   PSE {fits[s][2]:.2f} m/s") for s in SIZES],
          loc="upper left", frameon=False, fontsize=8.5, handlelength=1.6, title="fitted point of subjective equality",
          title_fontsize=8.5, alignment="left")
fig.suptitle("MOCKUP, simulated data: if drawn size affected felt heaviness (size-weight illusion)\n"
             f"7 test speeds x {N_PER} answers per size; true PSE 0.86 / 0.92 / 0.98 m/s, JND 0.05 m/s.\n"
             "A smaller-looking ball at the same impact feels heavier, so its curve sits to the left.",
             fontsize=9.5, x=0.12, ha="left", y=0.975)
fig.text(0.97, 0.015, "not real data", color="#b45309", fontsize=9, ha="right", style="italic")
fig.savefig(OUT, dpi=150, facecolor="white")
print("wrote", os.path.abspath(OUT))
for sz in SIZES:
    print(f"  {sz:7s} fitted PSE {fits[sz][2]:.3f} m/s  (true {PSE[sz]:.2f})")
