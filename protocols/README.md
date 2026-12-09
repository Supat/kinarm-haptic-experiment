# Protocols

- **smoke_v1.dtp** — development/sandbox protocol: one condition, 5 trials,
  hand-tuned target positions (home at the display centre). Loads on both
  the pre- and post-DrawRadius builds (the missing 13th Load column reads as
  0 = draw at BallRadius).
- **spidar_v1.dtp** — the SPIDAR experiment port. **Generated — do not hand
  edit**; run `py -3.12 -I protocols/make_spidar_v1.py` after changing
  `make_spidar_v1.py`, which is the single source of truth for the design:
  - Load rows 1–10 mirror SPIDAR numbering (1 = standard, 2–10 = conditions
    1–9): 3 drawn sizes (DrawRadius 2.1/3.0/4.2 cm, √2 steps like SPIDAR's
    0.4/0.5656/0.8 scales) × 3 approach speeds (SlopeLength 10/15/25 cm).
    Mass, contact radius, Kc/Bc/Fmax/transient are identical everywhere
    (inherited from the confirmed-feel smoke_v1 row).
  - 90 trials: a standard (TP 1) before every test trial, test order
    shuffled per repetition block with a fixed seed (reproducible).
  - Random release delay 500–1500 ms per trial; HoldTime 1000 ms.
  - Error trials re-queue (`use_repeat_trial_flag = 1`): a dodged trial
    (HAND_LEFT_HOME abort) is re-run at the **end of the block** — BKIN
    semantics, so the repeat is not preceded by a fresh standard trial.
    Trial timeouts do not re-queue (no error event).
  - Requires the 2026-11-27 build on the robot (DrawRadius col 13 +
    ABORT/repeat_trial chart).
- **spidar_v2.dtp** — spidar_v1 plus the two SPIDAR features the student ran
  manually. **Generated — do not hand edit**; run
  `py -3.12 -I protocols/make_spidar_v2.py` after changing `make_spidar_v2.py`.
  Same seed as v1 → identical 90-trial sequence (45 standard+test pairs).
  Additions:
  - **Occluder**: `OccludeDist` (Load col 14) = 20 cm for all conditions —
    a fixed occluder edge, the drawn equivalent of the paper taped over the
    SPIDAR screen. The ball vanishes at the same spot every trial (no
    positional cue to the condition), arriving there at visibly different
    speeds (0.76/0.93/1.07 m/s); the last ~66/54/44 ms (low/normal/high)
    and the impact itself are hidden. Since the 2026-12-01 build the hide
    is latched for the rest of the trial: the rebound does not bring the
    ball back into view (bounce speed would be a condition cue). Contact is at s = 25 cm, so keep the
    value below 25; values ≤ 15 make the normal and high conditions
    visually identical (same slope angle — trajectories only diverge past
    the shorter slope's foot). The hiding point is protocol data: edit the
    value and regenerate, no rebuild needed. 0 disables it.
  - **2AFC question**: `AskQuestion` (TP col 8) = 1 on test TPs only, so
    after the second ball of each pair the task asks which ball felt
    heavier. Two response zones (Target Table rows 3 = FIRST, 4 = SECOND —
    the chart hardcodes rows 3/4) drawn with digits 1/2; dwell 700 ms to
    answer. Events: QUESTION_ON, RESPONSE_FIRST/SECOND, RESPONSE_NONE
    (20 s timeout, marked error, not re-queued).
  - Repeat caveat: a re-queued (dodged) test trial runs at block end
    unpaired, so its 2AFC answer compares against whatever ran before it —
    exclude repeats from the comparison analysis, or set
    `use_repeat_trial_flag` to 0 and regenerate.
  - Requires the 2026-11-30 build (QUESTION chart, 14-col Load table,
    8-col TP table).
- **spidar_v3_ant.dtp** — anticipation before impact (follow-up to v3, see
  `docs/anticipation-experiment-notes.md`). **Generated — do not hand edit**;
  run `py -3.12 -I protocols/make_spidar_v3_ant.py`. One constant contact
  speed (0.916 m/s, the v3 standard) on every trial; what varies is the
  flight time from release to contact, 0.38 / 0.43 / 0.51 / 0.64 / 0.74 s,
  set by slope angle + length (39°/10 cm … 11°/33 cm) and by the track
  length (Target row 2 = 30 cm, row 5 = 40 cm from home), crossed with two
  occluder distances (ball hidden 5 or 12 cm before contact, ≈55 / 135 ms).
  TPs 1–10 = the 10 conditions × 12; TPs 11–20 = the same with
  `HapticsOn = 0` × 2 (catch trials, 14 %: impact withheld, CONTACT_START
  still stamped at the expected arrival). No question, no pairing; 140
  trials, seed 20261209. Needs the 2026-12-08 build. Row 5 (x = 17.75) is
  untested on the lab display — if off-screen, change `TRACK2` and
  regenerate (the angles depend on it).
- **spidar_v3.dtp** — psychometric version. **Generated — do not hand
  edit**; run `py -3.12 -I protocols/make_spidar_v3.py`. The v2 pilot
  (2026-12-01) saturated: the three SPIDAR speeds are ±30 % around the
  standard, so every off-standard cell was 0 %/100 % and no PSE or slope
  is resolvable. v3 keeps the v2 machinery (20 cm occluder edge, 2AFC
  question, standard before every test, same track and sizes) and swaps
  the speed axis for a 5-step ladder bracketing the standard:
  SlopeLength 11.2/12.9/15.0/16.8/18.9 cm → 0.80/0.86/0.93/0.98/1.04 m/s
  at contact. The middle rung is the standard's own 15.0 cm, so that pair
  is physically identical and its answer rate measures pure response bias
  (time-order error), common to all sizes. 15 test conditions (5 speeds ×
  3 sizes, TPs 2–16) × 6 reps = 90 pairs = 180 trials; lower REPS or drop
  a size in the generator for a shorter session. All slopes stay below
  the 20 cm occluder edge. Same build requirement as v2; the 2026-12-01
  occluder-latch build is recommended.

Improvements over the original SPIDAR implementation, for the record:
automatic condition sequencing (vs. manually enabling spheres), anticipation
control via random release delay, hand-at-home enforcement with abort
events, single-source scripted protocol generation, deterministic 1 kHz
logging with event codes, and per-subject data files handled by Dexterit-E.
