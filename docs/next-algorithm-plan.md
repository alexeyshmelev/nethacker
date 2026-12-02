# Next algorithm plan toward 60% mean progression

Updated 2 December 2026, Europe/Moscow.

## Target and evidence boundary

The engineering target is **60% macro mean progression**. For each of the 73
legal identities, average progression across every declared episode, then
average those 73 identity means equally. Bot failures remain in the denominator
with zero credit. Ascension rate is a separate outcome. The target and required
evidence are recorded in [engineering-target.json](../experiments/engineering-target.json).

This document proposes the next runtime changes and records isolated prototype
work. It does not change the frozen runtime or predict score gains. The current two-dungeon, 146-episode
[controlled validation panel](../experiments/panels/all-identities-controlled-validation-v3.json)
is a local comparison, not an official leaderboard result. The earlier
single-dungeon comparisons had an uncontrolled raw birth timestamp. Use their
deaths to identify mechanisms, not to attribute score differences to a flag.
Neither the shorter grind cap nor the lichen reserve showed a positive complete
panel signal, and neither was promoted. See the
[descriptive experiment record](../experiments/development-v2-descriptive.json).

The implementation order is early survival, preparation for dangerous
transitions, productive experience acquisition and Quest completion, then the
remaining ascension route. Work should add one independently switchable policy
at a time. Character-specific decisions may use public role, equipment and
observed hazards. They must not identify a public dungeon or choose a policy
from an initial-observation fingerprint.

## Design before implementation and bounded use of compute

Plan from the pinned rules and existing evidence before changing runtime code.
Full-game panels are conditional measurement stages. They are not the default
way to discover a parser error, an inactive feature, or an incomplete design.
The eight-dungeon development panel and twenty-dungeon holdout below are
deferred until the earlier gates justify them. This section changes the work
sequence and does not change the frozen candidate or its measured results.

Before implementing a policy, complete this design record:

| Design question | Required output |
|---|---|
| What failure does this address? | Existing trace evidence, its scope, and the specific state/action sequence to change. |
| What does the game actually permit? | Pinned rule sources, prerequisites, effects, and exceptions. Keep source facts separate from policy choices. |
| What can the bot know? | Exact production parser for every required observation, freshness rules, and explicit unknown values. |
| What does the controller do? | State and transition table with entry conditions, emitted action, expected next observation, and fallback. |
| Who owns an interactive command? | Priority relative to prompts, emergencies, combat and navigation, with a single command owner. |
| What survives interruption? | Episode-scoped ledger and budgets, restart reconciliation, and state that must be discarded. |
| When does it stop? | Attempt, input-action, world-turn and route budgets, with a bounded exit for each failure. |
| What proves success? | Observed effects and telemetry, not merely an issued key or completed function. |
| What remains uncertain? | The smallest check that can resolve each uncertainty and the decision its result would change. |

Walk through the ordinary path and the relevant failure paths on paper. Include
missing evidence, an unexpected prompt, a new hostile, a changed form or level,
and a same-episode restart when those events can affect the policy. Review the
design and source diff for contradictions before execution. Do not copy a
prototype into production while its required observation fields have no
verified parser or its command ownership is unresolved.

### Validation ladder

1. **Static review.** Reuse the rule catalogue, source, prior traces and recorded
   fixture evidence. Resolve contradictions without running games.
2. **Affected correctness checks.** After a small implementation change, run
   the existing checks it can invalidate and new cases for genuinely new
   transitions. Do not rerun unrelated full suites after documentation edits.
3. **Targeted engine checks.** Use a prepared scenario only when an ordinary
   command, parser boundary or engine effect remains uncertain. Reuse unchanged
   fixtures and results where their code and runtime dependencies still match.
4. **Activation diagnosis.** If necessary, predeclare a small legal-game
   diagnostic to establish that the policy activates and interacts correctly
   with the scheduler. Selected games do not estimate all-identity progression.
5. **Performance comparison.** Launch an all-73-identity panel only after the
   mechanism and integration have passed their gates. Use a frozen candidate,
   matched protocol and a declared stopping rule. Reserve a separate holdout
   for the selected policy.

Before any execution batch, record its question, decision alternatives, reason
existing evidence is insufficient, maximum episodes, per-episode action and
timeout limits, worker count, and expected cost from available measurements.
Keep CPU time separate from elapsed time. More workers can shorten a run
without reducing its total CPU demand. If throughput is unknown, obtain timing
from the first already-necessary narrow check instead of launching a large
pilot solely to estimate speed. Reuse a baseline only when both the measured
policy and evaluation protocol match exactly.

A correctness failure can stop a diagnostic or invalidate a comparison.
Preserve all resulting records and label an interrupted panel incomplete.
Do not stop, extend, or selectively report a performance panel because its
interim score is favorable. Additional runs need a named remaining uncertainty
or a declared promotion gate. Avoid blind parameter sweeps and repeated runs
that cannot change the implementation or evaluation decision.

Planning can establish dependency consistency and make boundedness and
protected-item invariants reviewable. It cannot establish the frequency of a
rare event or a 60% expected progression score without full-game evidence.
Lean is an option for a small, valuable state-machine invariant if its
formalization cost is justified. A proof about that model would not validate
the production parser, the complete engine, or the policy's progression score.

## 1. Recoverable temporary stash during lycanthropic overload

### Observed problem

The selected neutral gnome Caveman replay transformed into a wererat at T7948,
reported that its load prevented movement, waited through much of the form,
and starved at T8753 after a failed deadline prayer. This reproduces a concrete
failure, not its population frequency. The engine adds hunger consumption on
odd turns above Slight encumbrance. Current `were_unload` requires carried food
unless `LYCAN_UNLOAD_ALWAYS` is enabled. The inherited comment records that the
broader flag was disabled after dropping equipment and failing to recover it.
Sources: [diagnostic](evidence/lycanthropy_starvation_diagnostic.json),
[current unload policy](../nhbot/agent.py),
[flag history](../nhbot/jf_config.py),
[engine hunger rule](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/eat.c).

### Policy and state

Implement a transaction with `stashing`, `foraging`, `recovering`, `complete`
and `blocked` states. Trigger on an observed lycanthropic form and severe
encumbrance. Record the episode, level and square, dropped item descriptions and
counts, observed load before and after each drop, and the recovery deadline.

For the first integration, preserve the prototype's explicit objective:
bounded unloading while observed burden is severe, with a ledger that supports
recovery. Select the heaviest eligible item, one transaction at a time, and stop
dropping when observed burden falls below rank 4. This policy may reduce the
number of drop commands, but it does not minimize dropped value or weight and
does not ensure Slight encumbrance or better. Reducing the remaining hunger
cost or optimizing the drop set is a separate policy change, requiring its own
design and evidence. Do not describe the current policy as an optimal or
minimum-loss drop set.

Keep objective artifacts, useful food and cures, and the means needed for the
current escape. Never assume an equipped or cursed object can be dropped.
Weight estimates only propose a drop. The resulting public inventory and
encumbrance must confirm that it worked. Container weight estimates already
have explicit limitations in [Item.weight](../nhbot/item/item.py).

Allow appropriate nearby food collection after mobility returns. When the
original form returns, revisit the recorded stash only along an observed,
currently acceptable route. Refresh floor evidence before pickup. A vanished
item, changed level, dangerous return route, or failed prompt ends or defers
recovery instead of causing an endless loop. Preserve the transaction across a
same-episode worker restart. Do not copy stale inventory letters.

### Integration contracts to settle before runtime edits

The isolated transaction is not yet a complete integration design. Resolve
these interfaces through source inspection before wiring it into an engine:

- **Public evidence adapter.** Map each `StashObservation` field to the exact
  production parser. Ownership, form, a non-shop safe floor, complete inventory,
  floor entries, and pickup selections need explicit evidence. Unknown must not
  become false. Define how an ordinary floor inspection produces evidence for
  the current observation revision.
- **Command ownership.** Specify the sole owner of each drop, More, pickup and
  confirmation phase. Emergency and combat priority must be able to interrupt
  the transaction without a competing handler sending a second key. Advance
  at most once per fresh observation and reconcile the next frame before
  allowing another command owner to act.
- **Episode lifecycle.** The first integration keeps one stash location and
  the existing finite attempt budgets for the entire episode. A later infection
  does not reset them. A new game clears the ledger. A same-episode restart
  preserves it and the spent budgets while discarding pending keys and stale
  observation revisions. Any broader lifecycle is a separate design change.
- **Return and foraging.** Specify their schedulers, route evidence, danger
  conditions, absolute budgets, and termination rules separately from the drop
  transaction. Return requires an observed acceptable route and a fresh floor
  inspection on arrival. The prototype currently implements neither navigation
  nor food search, so neither may be credited as complete.
- **Activation evidence.** Define compact events for eligibility, refusal
  reason, command issued, observed effect, interruption, recovery, and equipment
  still missing. Existing identical episode scores do not show whether a skill
  was eligible, invoked, or blocked. Establish activation before broad scoring.

### Reuse, fixtures and decision gate

Reuse lycanthropy detection, `were_unload` item exclusions, inventory drop and
pickup commands, BFS navigation, public observation parsing, and the explicit
restart-checkpoint pattern. Add the transaction and recovery scheduling.

Prepared NLE fixtures must cover an overloaded wererat with and without food,
partial-stack drops, an undroppable item, interrupted menus, an approaching
hostile, early rehumanization, a moved or missing stash item, and restart during
recovery. Verify load reduction and actual recovery, not merely issued keys.

Apply the full-panel gate below. Additionally reject a version that gains
mobility by persistently abandoning necessary equipment, or that introduces
unbounded drop/pickup loops. Report activation count, turns immobilized,
stash recovery, hunger deaths and later progression for all triggered games.

A limited [experimental prototype](../experiments/prototypes/temporary_stash.py)
now implements one unstacked mundane-item drop and recovery at the recorded
square. Its separate suite passed 20 tests: 19 focused observation and checkpoint
tests, including fixes from independent review, and one
[prepared NLE fixture](../experiments/prototypes/stash_nle_evidence.json).
The fixture observed an identified plate-mail drop reduce encumbrance from 5 to 0 while
preserving food and cure, followed by ordinary pickup after returning to the
natural form. Wizard setup created the infecting wererat encounter and forced form changes.
The fixture does not test return navigation or food search. The prototype is
not imported by the candidate, and it has no full-game score evidence.
**The integrated stash, foraging and return-navigation policy remains unfinished.**

## 2. Prepare resources and an exit before Medusa, Castle and Valley

### Observed problem

Many episodes in the earlier complete development panel ended with maximum
depth 24–25 or 29. Recorded causes included ravens, drowning, minotaurs, dragons
and liches. Maximum depth does not identify the death location or explain the
failure. These are triage observations from one shared dungeon, not independent
estimates of hazard frequency. In the lichen diagnostic, the surviving Caveman reached
Medusa's level and died to ravens while blind and repeatedly attempting an
Elbereth-based escape. Sources:
[baseline episodes](../experiments/baseline-development-v2.json),
[selected diagnostic](evidence/lichen_reserve_diagnostic.json).

### Policy and state

Add a preparation checkpoint before a dangerous crossing or descent. Its state
contains fresh equipment and BUC evidence, known consumable availability,
health and food, observed threats, the intended route, and a verified return
edge or other escape. An attempted action does not establish a capability.
Unknown resistance, charges or curse state must remain unknown.

- **Medusa:** require protection appropriate to the chosen gaze and movement
  plan. Check water traversal, landing and return squares separately. Blindness
  changes navigation and engraving assumptions, so it needs an explicit policy.
- **Castle:** separate reaching an entrance, surviving the crossing, acquiring
  resources, and leaving with them. Use known wishes to fill an observed missing
  capability rather than a fixed dungeon-specific shopping list. Track the
  actual wishing and charging outcomes and protect the remaining escape tools.
- **Valley and Gehennom:** plan healing, food and escape without counting on an
  ordinary prayer rescue there. Obtain or verify protection relevant to the
  intended route before committing further consumables.

The checkpoint can choose a bounded preparation detour, a retreat, or a
crossing. It must not replace a dangerous advance with unlimited camping.
Record why it deferred, what resource it sought, and whether that resource was
obtained. Requirements are route-specific disjunctions, not one universal HP or
armor threshold. The relevant engine rules are in
[gaze and melee](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/mhitu.c),
[prayer](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/pray.c),
and the [Castle layout](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/dat/castle.des).

### Reuse, fixtures and decision gate

Reuse existing [crossing](../nhbot/castle_cross.py),
[resource actions](../nhbot/castle_power.py), [wishing knowledge](../nhbot/power.py),
[preparation telemetry](../nhbot/prep_log.py), and combat/escape executors.
Use `StrategicPlanner` and `DirectedWorldGraph` from
[planning.py](../nethacker_core/planning.py) to represent requirements and observed
transitions. Integrating these components into one preparation/retreat policy
remains new work.

Fixtures must include an unprotected gaze encounter, a blind raven encounter,
temporary levitation expiring during a crossing, a reachable and an obstructed
retreat, a failed or empty consumable, dangerous drawbridge geometry, and a
Gehennom state where prayer must not be treated as healing. Verify the resulting
position, resources and survival through the local hazard.

Apply the full-panel gate. Also compare checkpoint arrival, successful crossing,
departure with resources, and subsequent progress, with all eligible arrivals
in the denominator. Reject policies that improve crossing survival by stalling
without gaining progress, or consume the only exit without a checked alternative.
**The integrated preparation and retreat controller is not implemented.**

## 3. Attain XL14 and retrieve the Bell through legal Quest progression

### Observed problem

Among older-panel rows whose single credited milestone was an experience level,
the largest label was `Xp:8`. A row credited with a higher-scoring depth milestone
could still have reached a higher experience level. This field therefore does
not establish maximum XL across all episodes or count activations of the new
XL13/15 potion policy. Add explicit maximum-XL and skill-invocation telemetry
before estimating that coverage. XL14 is a necessary admission condition,
alongside alignment requirements. Quest assignment must be observed. XL16
credits 62.6122% progression, while deeper Quest locations alone do not reach
60%. Sources: [baseline episodes](../experiments/baseline-development-v2.json),
[Quest rules](../nethacker_core/quest.py),
[official milestone table](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/progress.py).

### Policy and state

Replace indefinite experience farming with a bounded experience objective.
Track observed XP gained per turn, damage, food consumption, available escape,
and the remaining XP to the next gate. Select a region or return to preparation
from this state. Stop a low-yield or unsustainable loop using limits declared
before evaluation, not identity/seed-specific exceptions. Higher experience
also affects monster generation, so test its survival cost as well as its score.

Keep the existing guarded gain-level action at XL13→14 and XL15→16 as the
initial allocation policy. Changing allocation or adding safe, observed wraith
corpse consumption is a separate experiment. Source mechanics:
[experience](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/exper.c),
[potions](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/potion.c),
[corpses](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/eat.c).

Once eligible, route through a known Quest portal, approach the peaceful leader,
verify assignment through ordinary overview, and descend using observed stairs.
Plan for the role's nemesis with the preparation policy. Recover the actual Bell,
verify it in fresh inventory, and leave. Preserve admission limits, original
alignment and absolute visit budgets through interruptions and restarts.

### Reuse, fixtures and decision gate

The [gain-level skill](../nethacker_core/gain_level.py),
[Quest executor](../nethacker_core/legacy_quest.py),
[Quest checkpoint](../nethacker_core/quest_checkpoint.py) and unique ritual-item
retention already exist. Prepared fixtures demonstrate potion effects and Quest
admission/command transactions. They do not demonstrate autonomous experience
acquisition, complete navigation, all nemesis fights or reliable Bell recovery.

Extend fixtures to actual navigated paths for all 13 roles, interrupted or
rejected admission, retreat from the nemesis, Bell pickup under changing floor
evidence, and return after a restart. Full-game telemetry must count XL14 arrival,
Quest entry, verified assignment, Bell acquisition and safe return separately.

Apply the full-panel gate. Reject an XP policy that increases XL14 arrivals but
reduces total macro progression through early deaths or resource exhaustion.
Accepting a Quest command is never sufficient evidence of assignment or retrieval.
**The bounded XP objective and complete role-specific Quest campaign remain
unimplemented. Existing guarded components are capability-ready within their
documented fixtures, not a demonstrated strong campaign.**

## 4. Connect Invocation to acquisition and the endgame

The [Invocation controller](../nethacker_core/invocation.py) has a prepared
real-engine success case. Artifact acquisition, route integration and ascension
are still incomplete. Reuse its transaction checks and the ascension skill
catalog, then implement the Bell/Book/Candelabrum acquisition dependencies,
charging and curse resolution, seven lit candles, and ritual execution at an
observed valid site. Follow with the genuine Amulet, return route, planes and
the correct Astral altar. See [Invocation evidence](../knowledge/ritual_scenario_result.json)
and [skill catalog](../nethacker_core/planning.py).

Test each acquisition and transition separately, including stale charges,
interrupted ritual timing, missing candles, false Amulet evidence and a wrong
altar. Then require full legal episodes reaching the downstream milestones.
Apply the same full-panel gate and report actual ascensions. Prepared wizard
setup is a mechanic test and cannot supply an item or location in a scored game.
**The end-to-end ascender is not implemented.**

## Common full-panel promotion rule

These are conditional later stages, not work scheduled for the next edit.
First complete the design record and validation ladder above. The proposed
eight- and twenty-dungeon counts are planning choices, not a proof of adequate
statistical power. Reassess feasibility and the required precision using
development evidence before declaring a new performance experiment. If the
required evidence is too expensive, report the uncertainty and leave the
performance claim unestablished.

1. Establish legal activation and pass the stage's relevant positive and
   negative engine fixtures. Freeze source,
   feature settings, runtime, clock setup, resource limits and panel membership
   before launching either arm. Repeatability checks precede causal comparisons.
2. Use all 73 identities on every declared dungeon. The current two-dungeon
   validation is an initial screen. Once a development comparison is justified,
   the provisional design is to predeclare
   eight fresh dungeon indices per arm, 584 episodes, and a fixed set of policy
   alternatives. Reuse only results with identical protocol metadata.
3. Choose one complete candidate using development evidence. Once a holdout
   comparison is justified, the provisional design is to compare it with the
   frozen baseline on a separately declared 20-dungeon holdout, 1,460 episodes
   per arm. Do not inspect part of the holdout and then change the policy,
   select identities, or extend the run until a favorable result appears.
4. Promote a performance candidate only if the complete holdout macro delta is
   positive, the exploratory paired dungeon-bootstrap 95% interval excludes
   zero, the stage-specific gate passes, and no new action-contract failure is
   accepted without correction. Otherwise retain it as an unproven capability,
   reject it, or start a newly declared experiment. Cluster by dungeon because
   identities sharing a dungeon are correlated. Preserve every result row and
   report failures, activation counts, identity regressions and ascensions.
5. Keep the evaluator's simultaneous bounds in the report. An exploratory
   bootstrap result does not establish all-identity noninferiority or top rank.
   Two dungeon clusters cannot settle those claims. A measured 60% local mean
   is progress toward the engineering target. Benchmark success requires the
   official pinned evaluation and a verified result under its actual protocol.

These are prospective experimental choices, not tests already run. Local
fixed-clock controls address the discovered confound. Generalization still
needs separately declared birth-time conditions and the unchanged official
environment. The policy itself receives only permitted public observations.
