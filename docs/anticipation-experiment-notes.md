# Anticipation before impact: notes for a follow-up experiment

Status: notes, 2026-12-09. Written from the secondary analysis of the spidar_v3
exam of 2026-12-01 (one subject, 180 trials, left hand). Scripts:
`analysis/anticipation.py`, `analysis/hand_trajectory.py`,
`analysis/hand_average.py`; results under `analysis/results/<exam>/`.

## 1. Definition

**Anticipation** is the construct: motor activity timed to a predicted impact,
produced before any contact force exists. Two directly measured signs:

- the hand moves toward the ball before contact (hand x, 1 kHz, Kinarm points);
- the hand presses the handle toward the ball before contact (force sensor x).

**Bracing** (stiffening by co-contraction) is *not* measured here. It can only be
inferred from the outcome, less knock-back for the same impulse, and is kept as a
secondary, inferred quantity. If stiffening itself becomes the question, it
needs EMG of an antagonist pair or a small robot perturbation just before
contact to read the limb stiffness directly.

## 2. What the v3 exam showed (for the discussion of the present experiment)

| Measure (180 trials) | Value |
|---|---|
| Movement onset (hand speed toward ball > 5 mm/s, held to contact) | 51 ± 30 ms before contact, 382 ± 29 ms after release, detected in 122 trials |
| Hand speed toward ball at contact | 6.4 ± 4.4 mm/s, positive in 173 of 180 |
| Handle pre-load toward ball, last 100 ms | 0.15 ± 0.11 N |
| Ball hidden behind the occluder for the last | 47–63 ms (rung dependent) |
| Knock-back vs pre-contact speed, standard trials (identical impulse, n = 108) | r = 0.77; slowest third 7.2 mm, fastest third 5.0 mm |
| Change over the session | none; present from trial 1 |

The onset falls within about 10 ms of the ball disappearing, far too short for a
visual reaction, so the movement is predictive. State the coincidence anyway.

## 3. Why v3 cannot characterise anticipatory timing

- **Flight time barely varies.** Release to contact is 0.42–0.45 s across the
  five rungs, a 32 ms spread. Release-locked timing (fixed interval after the
  cue) and arrival-locked timing (fixed lead before the predicted contact) are
  indistinguishable in that range. The falling pre-contact speed on faster
  rungs (8 → 5 mm/s) is a fixed movement sampled earlier, not a finding.
- **Every trial ends in contact.** The window after contact is dominated by the
  impact response, and on test trials by the reach to the answer zones
  (QUESTION_ON 0.4–0.6 s after contact), so settling measures must use standard
  trials only.
- **Fastest rung double hit.** On s5 the rebound apex comes before the 300 ms
  settle minimum, the ball rolls back and hits the hand again ~0.6 s after
  contact (16 of 18 trials), unseen because the occluder is latched. Does not
  affect pre-contact measures; does confound anything after.

## 4. Two protocol requirements for an anticipation experiment

1. **Vary the flight time substantially while keeping the impact constant.**
   Options: vary the release point along the track, or insert a random hold
   between the release cue and the start of rolling, with the same slope and
   contact speed every time. Regress movement onset on flight time: slope ≈ 0
   means release-locked, slope ≈ 1 means arrival-locked. Aim for a spread of
   several hundred milliseconds, not tens.
2. **Add catch trials.** The ball rolls, disappears behind the occluder and
   never arrives (or the contact force is switched off). These give the
   anticipatory movement and pre-load with no contact contaminating the window
   after the expected arrival, and test whether anticipation persists when the
   impact is withheld. Keep their proportion low enough (10–20 %) that the
   subject keeps expecting contact.

Both fit the existing Stateflow chart: the release delay is a parameter in
ROLLING, and a catch trial is a TP row with the contact force gain set to zero.
Neither touches the psychometric design.

**Implemented 2026-12-09 as `protocols/spidar_v3_ant.dtp`** (protocol only).
Corrections to the paragraph above: the existing release delay holds the ball
at the slope top *before* release (RELEASE_WAIT), so it does not change flight
time; flight time is varied instead through slope angle/length and track
length, with the angle solved for a constant contact speed. Catch trials use
the Load column `HapticsOn = 0`. The occluder distance is crossed with flight
time (5 or 12 cm hidden) to separate arrival-timed from vanish-triggered onset.

## 5. Measures to carry over

Per trial, all ending at CONTACT_START (or the expected arrival on catch trials):
onset from release and before (expected) contact, hand speed at contact,
pre-contact displacement, handle pre-load, time hidden. Outcome on contact
trials: knock-back from the position at contact, impulse, return time
(standard trials only). All signs normalised so positive = toward the ball;
the moving hand is detected per trial, so left and right subjects need no
special handling.

Open items inherited from the main design: which hand, and whether EMG is
recorded (`docs/experiment-design.md`, section 8).
