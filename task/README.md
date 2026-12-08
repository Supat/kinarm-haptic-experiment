# Kinarm task: ball_impact

`ball_impact.mdl` is the Dexterit-E 3.5 Task Program (MATLAB R2013a + TDK 3.5)
implementing the full experiment (built 2026-11-24, after the smoke test of the
parameter tables passed at the lab):

- **Trial_Control chart** (14 states, 25 transitions): WAIT_HOME -> HOLD ->
  RELEASE_WAIT -> ROLLING -> IMPACT -> RINGDOWN -> EndOfTrial, plus ABORT
  and the question subgraph (below).
  Hand must stay in the home target until impact: leaving during ROLLING
  enters ABORT, whose entry stamps the HAND_LEFT_HOME error event, raises
  the repeat_trial output (-> GUI Control's Repeat_Trial_Flag inport, so
  the TP re-queues at the END of the block when the protocol sets
  use_repeat_trial_flag = 1) and holds 50 ms before EndOfTrial. IMPACT stamps CONTACT_START once at first
  contact; RINGDOWN's entry stamps CONTACT_END once when that first contact
  episode ends. Both stamps happen in state ENTRIES while logging is still
  on - an event stamped on a transition into EndOfTrial races the same-tick
  logging-off and never reaches the data (this bit CONTACT_END in the 2026-11-26
  exams and HAND_LEFT_HOME in the 2026-11-27 dodge test). There is no
  transition back from RINGDOWN, so bounces re-fire nothing; per-bounce
  timing is recovered from the 1 kHz analog log (pen/Fx/Fy). Timeouts: TP
  TrialTimeout (0 means 10 s); RINGDOWN ends when settled (>=300 ms after
  contact end, |v| < 2 cm/s, no contact) or a hard 2.5 s cap; a contact
  that never releases caps at 2.5 s in IMPACT and routes through RINGDOWN
  (race-free CONTACT_END). **Question subgraph** (2026-11-30): when the TP's
  AskQuestion column is 1 (ask_fb, read by Ball_Engine like the other TP
  columns), RINGDOWN's exits divert to QUESTION (phase 3, stamps
  QUESTION_ON) instead of EndOfTrial. The subject dwells 700 ms in response
  zone row 3 (FIRST) or 4 (SECOND) — rows hardcoded in the chart, drawn by
  Ball_Engine — via DWELL_FIRST/SECOND; leaving a zone returns to QUESTION
  and restarts the dwell. RESP_FIRST/SECOND/NONE stamp
  RESPONSE_FIRST/SECOND/NONE on state ENTRY and hold 50 ms before
  EndOfTrial (same race rule as ABORT); RESP_NONE fires after 20 s without
  a confirmed answer (error event, no re-queue). Gotcha: the chart is C action language -
  if-statements in state actions are a tlc_c parse error, so conditional
  event logic must be states or transition actions.
- **Ball_Engine** (MATLAB Function, source `ball_engine_eml.m`, 1 kHz):
  rolls the ball from the BallTarget row toward the HomeTarget row —
  a = (5/7)·g·sin(SlopeAngle) on the slope, −RollRes·g on the flat; penalty
  contact `clamp(Kc·pen + Bc·dpen, 0, min(Fmax,45))` plus a decaying
  TransientFreq burst per new contact; full bounce (reaction decelerates the
  ball). Draws the slope line + ball circle as hand-built VCODEs. An all-zero
  Load row falls back to safe defaults with **HapticsOn=0** (visual only).
  **DrawRadius** (Load col 13) draws the ball at a different size than the
  contact radius (0 = draw at BallRadius) — visuo-haptic decoupling for the
  SPIDAR port; physics always uses BallRadius. **OccludeDist** (Load col 14)
  hides the ball (and highlight) once its travel reaches that distance from
  the slope top (0 = never) — the drawn version of SPIDAR's paper occluder;
  physics and events are unaffected, contact simply happens unseen. The hide
  is LATCHED (2026-12-01 build): a rebound back past the threshold does not
  redisplay the ball — bounce speed covaries with the condition and would
  be a visual cue before the 2AFC question; the latch clears on the phase
  reset, so every trial starts unoccluded. **One impact per trial**
  (2026-12-08 build): after the ball has struck the hand and rebounded, the
  first time it stops (on the flat, or at the apex of its climb back up the
  slope) it is parked — held still and inert until the phase reset — so it
  can never roll back for a second hit (spidar_v3 pilot: 16 of 18 trials on
  the fastest rung had an unseen ~5 N second impact at 0.6 s). During
  phase 3 Ball_Engine draws the two question zones (Target Table rows 3/4,
  VisRadius column = drawn size) with bar-segment digits 1 and 2, green
  while the hand is inside. The established visual design
  (gradient slope, run-out, foot tick, green-when-home ring, yellow ball +
  highlight, white contact flash) is unchanged.
- **Forces** go out through BOTH loads chains so the task runs on either
  robot type (only the chain matching the robot engages; the other is
  ramp-gated to zero): `hand_forces -> KINARM_EP_Apply_Loads` (End-Point —
  **the lab's robot**; force limit 30 N, 500 ms ramps) and `hand_forces ->
  Forces_to_Torques -> KINARM_Apply_Loads` (Exoskeleton; 12 Nm, 500 ms).
- **Events** (defined in the PTD events tab): BALL_RELEASE, CONTACT_START,
  CONTACT_END, HAND_LEFT_HOME (error), QUESTION_ON, RESPONSE_FIRST,
  RESPONSE_SECOND, RESPONSE_NONE (error). **Analog channels** logged per
  trial: ball x, y, v, pen, Fx, Fy, phase, s (phase 3 = question period).

Scripts, in build order (all rerunnable; run from `task/`):
`build_task_model.m` (original skeleton — retired), then
`define_param_tables.m` (embeds tables/buttons/events into Parameter Table
Defn), then `build_trial_logic.m` (installs chart + Ball_Engine + Exo loads
chain + wiring), then `add_debug_taps.m` (logs the torque-gate signals as
analog channels 9-16), then `add_ep_loads.m` (adds the End-Point loads chain
— required for the lab robot), then `buildxpc('ball_impact.mdl')`.

## First haptic test protocol (suggested `impact_v1`)

Target 1 = home (0, 10, 1, 1.5, white); Target 2 = slope top, e.g. (0, 40).
Load 1: BallMass 0.2, BallRadius 3, SlopeAngle 25, SlopeLength 20,
FlatLength 10, RollRes 0.01, Kc 2000, Bc 10, Fmax 20, **HapticsOn 0 first**,
TransientAmp 0, TransientFreq 150. TP 1: HomeTarget 1, BallTarget 2, Load 1,
HoldTime 1000, ReleaseDelay 500–1500, TrialTimeout 8000. Watch a few visual
trials, then set HapticsOn 1 (Fmax 20 keeps it gentle; safety ladder in
`docs/lab-deployment.md`). Do NOT set BallTarget = HomeTarget — the ball
would spawn on the hand.

## Building the .dlm (on this build machine)

In MATLAB (launched from **E:\matlabR2013a**, see gotchas):

```matlab
cd C:\Users\Supat\Documents\kinarm-haptic-experiment\task
buildxpc('ball_impact.mdl')      % note: WITH the .mdl extension
```

Output: `ball_impact.dlm` — copy it plus the matching `.dtp` protocol files to
the Dexterit-E custom tasks folder on the lab PC. Do not rename the `.dlm`.

## Build-machine gotchas (learned 2026-11-20, the hard way)

1. **MATLAB must run from a path without spaces.** The xPC makefiles put
   `matlabroot` unquoted into nmake rules; `E:\Program Files\...` dies with
   `NMAKE U1073: don't know how to make 'E:\Program'`. 8.3 short names are
   disabled on E:, and a junction does not help (the launcher canonicalizes
   it). Hence the full copy at `E:\matlabR2013a` — use that one for builds.
   The original install at `E:\Program Files\MATLAB\R2013a` still works for
   everything except xPC builds.
2. **The TDK must also be on a space-free path**: working copy at
   `E:\kinarm\TDK-3.5` (on the MATLAB path; pristine archive stays in
   `E:\Supat\Kinarm PC`).
3. **`buildxpc` must be called with the `.mdl` extension** when passing a
   model name; `buildxpc('ball_impact')` mangles the name to `ball_im`
   (cell-array handling bug in the TDK script).
4. **One-time setups already done**: `mex -setup` (SDK 7.1) and
   `xpcsetCC('VisualC','C:\Program Files (x86)\Microsoft Visual Studio 10.0')`
   — xPC keeps its own compiler registration separate from mex.
5. **Headless builds from Claude Code**: clear the environment variable
   `NoDefaultCurrentDirectoryInExePath` before launching MATLAB, or Stateflow
   sfun builds fail with `'General_sfun.bat' is not recognized`. Interactive
   desktop MATLAB is unaffected.
6. The Parameter Table Defn block keeps its definition in block `UserData`
   with an `apply` flag; headless diagram updates need `apply=false` first
   (see `build_task_model.m`).
7. **How the definitions embed** (learned 2026-11-21): the mask init, when
   `apply` is set, materializes each parameter as a Constant block inside the
   masked subsystem whose NAME is the serialized definition
   (`constant;label;type;desc;enable;disable;option;group;`) and whose VALUE
   is the column number — that is what Dexterit-E reads out of the `.dlm`.
   The mask init never fires under `-nodesktop` (`load_system` draws nothing)
   and structural edits are locked during compile, so `define_param_tables.m`
   replicates the apply branch directly. The block must NOT be a library link
   (`set_param(...,'LinkStatus','none')` first) — a linked block is why the
   skeleton shipped with only X/Y columns. Column types verified in use on
   the lab robot: `float`, `int`, `integer`, `colour`, `label`, `target`,
   `load`. Labels/descriptions must avoid `/` (block-name separator) and `;`
   (field delimiter).
8. **Chart indexing**: the chart is C-action-language, so array indexing is
   zero-based by default — but the BKIN convention `Trial_Protocol[COL]` uses
   1-based column constants. Set `Props.Array.FirstIndex = '1'` on the
   `Trial_Protocol` and `HandInTarget` chart inputs (BKIN's own library
   charts do the same).
9. **Serialization verified against Dexterit-E's own parser** (2026-11-22):
   `library.zip` in the lab's Dexterit-E 3.5 install is Python 2.7 bytecode;
   `UI_Data_Management.pyo` decompiles cleanly (saved to
   `E:\Supat\Kinarm PC\Dexterit-E 3.5 decompiled\` — proprietary, keep out of
   git). Its `load_cfg_from_model` reads block paths starting
   `parameter table defn/` from the running target and splits the last path
   segment on `;`: parts[1]=name, [2]=type (`integer`→`int`), [3]=desc;
   buttons additionally use [4]/[5]=comma-separated enable/disable event
   codes and [7]=group (`groupID,RxC,gridLocation`; empty = plain button),
   with the Constant's value as Btn#. Our button rows match exactly — no
   longer inferred. Full editor type vocabulary (exact, lowercase):
   `float`, `int`/`integer`, `target`, `load`, `colour`/`color`, `bool`,
   `string`, `label`; anything else raises "An invalid column type".
   Colour cells hold a 9-digit `RRRGGGBBB` string (e.g. `255255255` white).
   Optional extras supported: `task_definition/INSTRUCTIONS=...` and
   `task_definition/LOAD_FOR=right|left` blocks.
10. **R2013a chart codegen crashes on rand() and boolean arithmetic**
    (2026-11-24): `rand()/RAND_MAX` (the guide 7.17 pattern) and expressions
    like `x + 10000*(y == 0)` in state entry actions abort the xPC build with
    a CGIR assertion (`FixptType::createFxpDtpProp ... wrong number of
    bits`). Compute such values in a MATLAB Function block instead and let
    the chart sample them at state entry (Ball_Engine outputs
    `delay_ms`/`timeout_ms`; its LCG is seeded from the `seed` From tag so
    the protocol's seed option still applies). Also: `Stateflow.EMChart` has
    no sample-time property in R2013a — the block inherits its rate; the
    generated `ball_impact.c` confirmed Ball_Engine runs in the 0.001 s
    section (`TaskCounters.TID[2]`), so `dt = 0.001` is correct. Useful From
    tags (guide 10.9): `KINdata` (hand pos m, global, row=arm, cols 23/24),
    `Load_Table`, `Target_Table` (global cm!), `Task_Wide_Parameters`,
    `TP_Table`, `TP_row`, `seed`, `task_control_button`. VCODE format (70
    doubles per target) documented in the Show_Target EML source.
11. **Adding KINARM_Apply_Loads headlessly does NOT connect the motors**
    (found via lab data 2026-11-24): the torque write lives in
    `DataLogging/Poll KINARM`, whose mask init swaps an internal
    `ZeroTorque` constant `[0 0 0 0]` for a `From KINARMTorqueCMD` only
    when it runs — which it never does under `-nodesktop`. Symptom: task
    physics and events perfect, `Fx/Fy` commanded (−17 N at impact), but
    `M1/M2TorCMD` flat zero and no felt force. `build_trial_logic.m` now
    replicates the mask branch (break the DataLogging link, delete
    ZeroTorque, add the From). Also: Dexterit-E auto-names a task's first
    four analog channels as measured motor torques — rename them in the
    protocol's Analog Inputs tab and tick Save? on every channel, or they
    are dropped from the .c3d.
12. **THE LAB ROBOT IS A KINARM END-POINT, NOT AN EXOSKELETON** (found
    2026-11-25 after three lab sessions of "no haptic feedback"). Dexterit-E
    writes `a1_robot_type = 1` (EP) at task load, and the Exo
    `KINARM_Apply_Loads` ramp chart only engages for robot_type 0 (Exo) or
    2 (NHP) — on an EP robot it silently multiplies every torque by 0, with
    no warning anywhere. Symptom: physics/events perfect, forces commanded,
    `KINARMScalingRobot1/2 = 0` forever, `TorCMD = 0`, no felt force,
    while Monitor_status, Run_Status and the motor-status bits all look
    healthy. Fix: `add_ep_loads.m` — feed `hand_forces` (already the EP
    format, 1x4 `[a1Fx a1Fy a2Fx a2Fy]` N at the handle) into
    `KINARM_EP_Apply_Loads` and swap `ZeroEPTorque -> From
    KINARMEPTorqueCMD` on AddTorques port 2 (the EP mirror of gotcha 11).
    Keep both chains in the model — Victor's working task does — so the
    task runs on either robot type. EP tells, for the record: FT sensors in
    the handle (zeroing dialog at exam start), the grip sensor that keeps
    motors disabled until the handle is fully grasped (KINdata col 37 goes
    3 -> 0), and the subject holding a handle rather than wearing troughs.
