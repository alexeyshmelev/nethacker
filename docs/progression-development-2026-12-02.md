# Progression development update

Updated 2 December 2026, Europe/Moscow.

The engineering target is **60% macro mean progression across all 73 legal
identities**. This branch adds tested progression capabilities and a more
reliable development evaluation procedure. It has not established the 60%
target, an ascension, or first place on the official board.

The accepted metric is recorded in
[engineering-target.json](../experiments/engineering-target.json). For each
identity, average progression across every required episode, then average the
73 identity means equally. Bot failures receive zero credit. Ascension rate is
reported separately. The metric is a maximum attained milestone, not a fraction
of the dungeon cleared or a measured probability that this policy will win.

## What changed in the running bot

### Public identity recovery

The old dispatcher relied on the initial welcome text. On the inspected
development dungeon, all 73 reset observations supplied only enough information
to identify the role. A full-moon notice or an item underfoot had replaced the
welcome line. All four Healer identities therefore fell through to `nhbot`,
even though the source configured separate human and gnome specialists.

`bot.py` now requests ordinary attributes when the identity is incomplete.
`roles.py` parses the public role, race, alignment and gender. The dispatcher
dismisses the menu before starting the selected engine. It preserves the
original calendar notice because the prayer model uses that notice. Complete
welcome observations retain their immediate path. The probe has a six-action
recovery bound.

The [actual startup fixture](evidence/identity_routing_nle.json) verifies all
73 identities, zero world-turn cost, closed menus and the expected instantiated
driver. The resulting routing is 67 main-engine identities, two gnome Healers,
two human Healers and two Samurai. Restoring intended routing is a correctness
result. It does not establish that the inherited specialist choices improve
mean progression on new dungeons.

### Quest admission, progress and recovery

The five inherited engines with `DiveLogic` now use the shared
`nethacker_core.legacy_quest.QuestRoute`. Inactive `pf_v25` has no corresponding
DiveLogic route. The new route has the following sequence:

1. Retain the original public alignment from the beginning of the episode.
2. Leave an underlevel visit without asking the leader for admission.
3. At XL14 or above, inspect the ordinary dungeon overview for an assignment
   that automatic leader speech may already have granted.
4. If necessary, find the correct peaceful leader and issue one guarded chat.
5. Accept admission only after a fresh, completely drained overview supplies
   the exact role-specific assignment or completion line.
6. Follow observed stairs, defer to the inherited emergency/combat policy,
   and recover an observed Bell of Opening.
7. Ascend and leave after the Bell appears in directly carried inventory.

XL14 alone is insufficient. The [pinned Quest implementation](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/quest.c) also checks alignment history, including state not directly visible to the bot. Repeated impure admission requests can
permanently close access. The controller therefore limits explicit admission
attempts to two per episode, requires more experience and a 2,000-turn gap for a
retry, and stops planning further portal visits after the third visit. It never substitutes elapsed time or
an estimated alignment record for observed acceptance. A later source-defined
descent refusal invalidates earlier admission evidence.

Known-portal revisits now receive one fresh sweep budget per visit, instead of
being permanently disabled by the first underlevel entry or an expired earlier
sweep. This is not yet a general return planner. The bot must reach the known
portal level through its existing route before the revisit can activate.

The prepared real-engine fixtures cover all 13 roles through both the pure
controller and the actual production bridge. These tests exposed a genuine
terminal-layout problem: small overview windows can overlay map text. Cropping
at the observed pager boundary fixes the exact admission-line parser.

The [Quest evidence](evidence/quest_nle.json) contains 29 scenarios: 13 direct
admission/descent cases, 13 bridge cases, two XL13 rejection cases and one
unidentified Bell pickup case. Wizard mode supplies the initial situation. The
policy uses public observations and ordinary actions. The bridge fixture uses
the production command transaction and inherited popup parser, but a fixture
adapter supplies observation-derived state. These tests do not establish
legal preparation, complete navigation, nemesis victory or Bell acquisition
in an ordinary full game.

The 1,800-turn home-search and 6,000-turn Quest budgets govern when the
controller chooses to leave. They do not bound every subsequent turn in the
branch. Combat and emergency handling take priority, and inherited exit
navigation can require additional exploration.

### Same-episode restart continuity

The adapters can recreate an Agent after an internal error or hang. Review
found that a new Agent would otherwise forget the Quest admission counter and
original alignment. This would make a supposed per-episode limit a per-worker
limit.

`quest_checkpoint.py` now transfers completed admission evidence, original
alignment, attempt history, absolute visit budgets and observed portal context
before the replacement worker starts. It does not copy old observation
revisions, pending prompts, partial overview evidence, inventory or interrupted
strategy generators. The first fresh observation resolves whether the same
visit continues or a portal transition occurred during recovery. Missing
context blocks new admission and follows an exit policy while retaining
prompt, combat and emergency priority.

Ten checkpoint tests exercise the history rules and the actual `_start` methods
of all five relevant adapters with real Agent constructors. Independent review
also caught and corrected a missing emergency check in the unknown-context
exit path.

### Experience gates and essential inventory

All six engines can now use a known, directly carried, explicitly uncursed or
blessed gain-level potion immediately below XL14 or XL16. This is a conservative
initial policy. It avoids spending such a potion on cheap early levels. It
requires a calm state, adequate HP, no encumbrance, no polymorph, no impairment,
no nearby combat and hunger below Weak. Milky and smoky appearances are
excluded. The actual quaff prompt is guarded, the current item letter and BUC
are checked again, and the resulting one-level gain must be observed.

The [gain-level fixtures](evidence/gain_level_nle.json) verify four positive
cases and one cursed-potion rejection. The positive cases use two ordinary
keys and one world turn. Their aggregate game value is not yet established.

The target levels have distinct purposes. XL14 enables a Quest eligibility
check. In the [pinned scoring table](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/progress.py), XL16 has progression 62.6122%. Quest Home 2
has 54.6185%, and Home 5 has 56.5573%. Quest depth alone therefore does not meet
the 60% target. The Bell is also a dependency for eventual Invocation.

All six inventory-priority implementations now retain the three unique
Invocation dependencies ahead of generic loot. A full-weight-budget regression
checks the actual implementations and verifies that renaming an ordinary bell
does not grant protected status.

## Experiments and selection

### Initial exploratory panel

Four complete native runs used all 73 identities and one development dungeon,
with a 100,000-input cap per episode. All rows completed through the evaluator,
with no bot errors or ascensions. Completion is not a win. The raw birth clock
was not controlled in these runs.

| Policy | Mean progression | Descriptive difference from baseline |
|---|---:|---:|
| Frozen `c3352dd` baseline | 36.1102% | Reference |
| Only the 15,000-turn grinding cap | 33.7625% | −2.3477 percentage points |
| Only one nonrotting corpse in reserve | 28.6256% | −7.4846 percentage points |
| Progression v2, before restart continuity | 33.8302% | −2.2800 percentage points |

These are exploratory observations, not clean estimates of each change's
causal effect. Some games diverged before the grinding cap could act. The
subsequent audit proved that the native engine has an unseeded clock input.
The original episode birthdays were not recorded, so their individual
differences cannot be assigned retrospectively to either the policy change or
the clock.

Neither the grinding cap nor the food-reserve flag was promoted. The food
experiment illustrates why one attractive replay is insufficient. The
[selected Caveman pair](evidence/lichen_reserve_diagnostic.json) returned
2.0812% for the baseline and 44.5181% for the food-reserve policy, but the complete
panel did not show a positive aggregate signal. This pair also had an uncontrolled
birth clock. The diagnostic also exposed an initially
inactive per-identity override, which is retained separately from the correctly
applied intervention.

The [descriptive comparison](../experiments/development-v2-descriptive.json)
links all four raw result sets and records the decisions. There is only one
dungeon cluster in this panel. The statistical evaluator correctly refused to
produce a clustered uncertainty estimate from it.

### Controlled comparison

The complete fixed-clock comparison produced **35.2418% mean progression for
both policies**, with a paired difference of **0.0000 percentage points**.
The 60% target remains unmet, with an observed gap of 24.7582 percentage points
on this local panel.

| Setting or outcome | Frozen `c3352dd` | Progression v3 |
|---|---:|---:|
| Identities | 73 | 73 |
| Fresh dungeon seeds | 2 | 2 |
| Episodes | 146 | 146 |
| Input cap per episode | 100,000 | 100,000 |
| Mean progression | 35.2418% | 35.2418% |
| Ascensions | 0 | 0 |
| Bot errors, bot timeouts or invalid actions | 0 | 0 |

Every one of the 146 paired rows agrees on progression, world turns, maximum
depth, credited milestone, cause of death, completion status and ascension.
Twelve candidate episodes use two additional input actions, consistent with
the zero-turn identity probe. The other 134 have identical input counts.
This establishes no measured strength gain in the tested panel. It also does
not establish that every new skill activated or that the policies are
population-equivalent.

The two dungeon means are 35.2003% and 35.2834% for each policy. The paired
bootstrap is degenerate because every observed score difference is zero.
Its zero-width interval is not evidence of precise generalization. The
conservative simultaneous identity bounds do not certify noninferiority.

Evidence: [baseline results](../experiments/baseline-controlled-v3.json),
[candidate results](../experiments/candidate-controlled-v3.json),
[complete paired analysis](../experiments/controlled-v3-comparison.json), and
[predeclared panel](../experiments/panels/all-identities-controlled-validation-v3.json).
The candidate runtime digest is
`88acbe572f34d2ad582da57a5d6353fd3a4a04acdc04821dd8aae9f858c0e292`.
The working runtime was checked against that exact frozen snapshot.

The candidate definition was declared before the controlled panel. Final
restart review and the byte-level snapshot finished while the baseline arm was
running, and some baseline progress logs were visible. No policy selection or
tuning used those logs. The candidate was frozen before its own execution.
This is preliminary engineering validation, not a fully blinded final test.

Two distinct dungeon seeds provide two independent dungeon clusters, even
though there are 146 episode rows in each arm. The report does not treat the
identities sharing a dungeon as 146 independent tests of generalization.
Both policies use the same fixed birth timestamp. Transfer to other timestamps,
additional dungeons and the official container remains necessary.

## Why fixed RNG seeds were insufficient

The pinned native source fixes calendar effects such as moon phase but still
[sets `ubirthday` with C `time()`](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/u_init.c). Other rules use that value in ant selection,
shopkeeper selection, glass-gem prices and some written-text effects.

The [repeatability audit](clock-repeatability.md) records a controlled
intervention on the unchanged baseline policy. At epoch 1700000000, direct and
forked execution matched all 7,643 public observation/action records. Changing
only the timestamp changed later public maps and the final death. In the
changed runs, the environment observation changed before the policy chose a
different action. This establishes a real clock-dependent gameplay effect in
the inspected native stack. It does not establish which individual branch
caused every historical difference.

`tools/with_frozen_time.py` compiles a small local interposer for C `time()`.
It leaves `clock_gettime`, `gettimeofday` and monotonic deadline clocks alone.
The actual engine-written terminal `starttime` confirms that the intended
birth timestamp is used. The policy receives its normal observation contract.
The upstream harness and submitted bot are not patched by this tool.

This is an altered local evaluation protocol, explicitly marked as unofficial.
The runner records the actual bound epoch, shim source/binary hashes, NLE Python
and data hashes, behavior-affecting environment settings and effective worker
count. It rejects a declared fixed-clock panel if that epoch is not actually
bound. The [binding evidence](evidence/frozen_time_binding.json) and
[startup probe](evidence/nle_startup_repeatability.json) record their respective
scopes and limitations.

## Validation

The final main suites passed **202 tests with no skips**: 196 tests in `tests/`
and six action-catalogue tests in `knowledge/`. Ten real-engine methods within
those suites cover 112 scenarios. Most are narrow mechanic or startup cases,
not full games.

| Real-engine coverage | Scenarios |
|---|---:|
| Existing sickness cures | 4 |
| Existing prepared Invocation | 1 |
| Guarded gain-level use and rejection | 5 |
| Quest admission, bridge, refusal and Bell pickup | 29 |
| Ordinary identity recovery | 73 |
| Total | 112 |

The executed clock-binding probes and whole-policy trace interventions are
additional diagnostics documented separately. Those probe executions are not
added to the 202-test count. Unit tests for their utilities are already included
in the 196-test main suite.

Reproduce the main checks in the pinned environment described in
[validation.md](validation.md):

```bash
PYTHONHASHSEED=0 NETHACKER_TEST_NLE=1 NETHACKER_RUN_NLE_SCENARIOS=1 \
  ../nethack-pinned-venv/bin/python -m unittest discover -s tests -v
../nethack-pinned-venv/bin/python -m unittest discover -s knowledge -v
```

For a new controlled comparison, use a frozen solution checkout and new output
paths. The runner refuses to overwrite a declaration or result:

```bash
PYTHONHASHSEED=0 ../nethack-pinned-venv/bin/python tools/with_frozen_time.py \
  --epoch 1700000000 --build-dir /absolute/path/to/clock-build \
  --manifest /absolute/path/to/new-clock-manifest.json -- \
  ../nethack-pinned-venv/bin/python tools/run_native_panel.py \
  --solution /absolute/path/to/frozen-solution \
  --harness-root /absolute/path/to/nethackers-harness \
  --panel experiments/panels/all-identities-controlled-validation-v3.json \
  --out /absolute/path/to/new-results.json
```

## Next algorithm work

The [implementation plan](next-algorithm-plan.md) prioritizes survival mechanisms
before broader Quest investment. The initial baseline had 23/73 results at or
below 10%, 23 ending with maximum depth 24–25 and 17 with maximum depth 29.
These endpoint counts select debugging targets. Maximum depth does not identify
the death location, and the counts do not explain the cause of each death.

The full public-message replay documents one actionable failure sequence: a gnome Caveman
became a wererat, became immobile under its inventory weight, waited for
hundreds of turns, failed a later prayer and starved. The inherited comment
reports that the broad unload flag was disabled after losing dropped equipment.
The next design is a
recoverable temporary stash, with minimal dropping, observed inventory effects,
a remembered location and verified recovery after rehumanization. Its
[diagnostic evidence](evidence/lycanthropy_starvation_diagnostic.json) separates
the observed failure from the proposed remedy.

An [isolated prototype](../experiments/prototypes/temporary_stash.py) now handles
one unstacked mundane-item drop and recovery at the same recorded square.
Its separate suite passed 20 tests: 19 focused observation and checkpoint tests
after independent review and correction, and one
[prepared real-engine case](../experiments/prototypes/stash_nle_evidence.json).
The prepared case observed encumbrance decrease from 5 to 0 after dropping an identified plate
mail, preservation of food and cure, and ordinary pickup after a forced return
to natural form. Wizard setup created the infecting wererat encounter and forced form changes. These
are separate prototype checks, not additions to the 202-test main-suite count.
The candidate does not import this code. Return navigation, food search,
production integration and score evaluation remain unfinished.

Subsequent stages require resource preparation and retreat before the
Medusa/Castle/Valley bottleneck, bounded productive experience acquisition,
deliberate return to a known Quest portal, legal Bell acquisition and the
remaining Invocation/endgame executors. The existing Invocation fixture and
new admission fixtures provide reusable components. They do not yet constitute
a complete winning policy.

## Pinned primary sources

- [Scoring table and maximum-milestone calculation](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/progress.py).
- [Quest admission and assignment](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/quest.c).
- [Ordinary overview assignment evidence](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/dungeon.c).
- [Gain-level potion effects](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/potion.c).
- [Raw birth timestamp assignment](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/u_init.c).
- [Birthday-dependent ant selection](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/mkroom.c).
- [Birthday-dependent shopkeeper selection](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/shknam.c).
- [Encumbrance and hunger](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/eat.c).
