"""Side-by-side psychometric functions: a spidar_v2 exam (3 speeds) next to a
spidar_v3 exam (5-speed ladder), same axes, so the saturation of v2 and the
resolved curves of v3 can be compared directly.

Run:  .venv/bin/python analysis/compare_v2_v3.py spidarv2exp/<v2>.zip spidarv3exp/<v3>.zip [--out PNG]
Default output: analysis/results/compare_<v2 exam>__<v3 exam>.png
"""
import argparse
import os
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spidar_psychometric import load_trials, summarise, style_axis, draw_panel_a, RC  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("zip_v2"); ap.add_argument("zip_v3"); ap.add_argument("--out", default=None)
args = ap.parse_args()

exams = []
for z in (args.zip_v2, args.zip_v3):
    with tempfile.TemporaryDirectory() as tmp:
        rows, protocol = load_trials(z, tmp)
    summ, fits, tests, answered = summarise(rows, protocol)
    exams.append(dict(name=os.path.splitext(os.path.basename(z))[0], protocol=protocol, rows=rows,
                      summ=summ, fits=fits, answered=answered, n_cell=max(s["n"] for s in summ.values()),
                      n_err=sum(r["is_error"] for r in rows)))

plt.rcParams.update(RC)
fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), facecolor="white", sharey=True)
fig.subplots_adjust(wspace=0.16, left=0.065, right=0.985, top=0.91, bottom=0.13)
XLIM = (0.60, 1.35)                      # common x range so the curves are comparable
for ax, e, letter in zip(axes, exams, "AB"):
    style_axis(ax)
    draw_panel_a(ax, e["protocol"], e["summ"], e["fits"], prefix=f"{letter}  ", xlim=XLIM,
                 title=f"{e['protocol']}: {e['name'][10:26].replace('_', ' ')}, "
                       f"{len(e['answered'])} answered pairs, n = {e['n_cell']} per point")
axes[1].set_ylabel("")
out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results",
                               f"compare_{exams[0]['name']}__{exams[1]['name']}.png")
fig.savefig(out, dpi=150, facecolor="white")
print("wrote", out)
for e in exams:
    print(f"  {e['protocol']} {e['name']}: " + ", ".join(
        f"{f['size']} PSE {f['pse_m_s']:.3f}" + ("" if f["converged"] else " (sat.)") for f in e["fits"]))
