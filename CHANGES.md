# Changes

## 2026-12-02: progression skills and controlled evaluation

- Recorded the accepted engineering target of 60% macro mean progression over
  all 73 legal identities. Ascension remains a separate metric.
- Recovered missing public identities through bounded ordinary attributes,
  restoring the intended Healer specialist routing. All 73 identities were
  checked with no world-turn cost.
- Connected observed Quest admission, ordinary stair traversal, Bell recovery,
  and bounded known-portal revisits to all five DiveLogic engines. Verified
  admission and actual descent for all 13 roles in prepared native fixtures.
- Preserved Quest original alignment, completed admission and retry/visit
  budgets across same-episode worker restarts. Pending UI and old observation
  revisions are discarded. Unknown recovery context blocks new admission.
- Added guarded known gain-level potion use at XL13 and XL15 in all six engines.
  Protected the three unique Invocation dependencies from ordinary shedding.
- Ran complete 73-identity exploratory ablations of an early-grind limit and
  a one-corpse food reserve. Neither was promoted. Raw records are retained.
- Proved a residual raw-clock dependency in the pinned native game. Added
  public input/action traces, a development-only C-time control, NLE binding
  evidence, and stricter clock/dependency/environment fingerprints.
- Completed a 146-pair controlled comparison. Both policies scored 35.2418%
  mean progression. All paired progression outcomes matched, so no strength
  improvement is claimed. The 60% target remains unmet.
- Started an isolated temporary-stash prototype for lycanthropic overload.
  Twenty separate tests, including a real drop/recovery fixture, pass. It is
  not imported by the candidate and has no measured score gain.

## 2026-12-02: ascension foundation over cc37d9c

- Retained the stronger historical `cc37d9c` engine portfolio and identity router.
  No new leaderboard result is claimed for this development branch.
- Added an exact, source-verified catalogue of 121 action indices and a partial
  rule inventory with 72 requirements, provenance and explicit audit gaps.
- Added guarded public-observation skill execution and a conventional ascension
  dependency planner. Executor return values cannot manufacture successful
  postconditions. Missing executors are visible.
- Implemented and tested Invocation after its prerequisites have been supplied.
  The real-engine fixture verifies the staircase after all More prompts finish.
  Wizard mode arranges this development fixture only. The controller itself uses
  public observations and ordinary actions. It is not connected to the bot router.
- Fixed unsigned terminal cursor underflow in all six vendored engines.
- Added observed, explicitly noncursed sickness potion selection at full HP in
  all six engines, guarded quaff prompts and bounded failed-attempt retry.
- Fixed two main-engine petrification fallbacks: no prayer rescue in Gehennom,
  and no direct eating call for a corpse inside a bag.
- Added complete-panel evaluation, immutable runtime provenance, clustered paired
  comparisons and separate progression and ascension metrics. Small smoke tests
  are labeled as integration checks, with no leaderboard extrapolation.
- Added source audits, saved public leaderboard evidence and a staged roadmap.

## Inherited changes over the parent engine (pf_s25p)

- **eL1fe's fixes** (ported from eL1fe/nethacker@cfc3828, its `dag25` engine = this same base): the spell-direction fix
  (`Agent.cast` sent the compass string as keys: every aimed cast was wasted), force bolt for Wizards (from
  CleverShovel 0d1fb22: never into shops, never flying on into a pet), healing spells for any role that knows them,
  stoning cures, a known teleport scroll as a last resort, no throwing where the pet may stand unseen, Wizards and
  Healers keep off metal body armor/gloves/heavy shields (spell failure), Archeologists dig out of shops, magic
  mapping from Dlvl 3, trees unwalkable, Sokoban/altar robustness. Wizards grind on Dlvl 1-3 as in eL1fe's engine;
  Rogues, Knights, Tourists and Priests keep the Dlvl-1-only grind (`ROLE_GRIND_LEVELS`).
  (I found the cast bug independently; eL1fe's version is used.)
- **Identity router** as in daglar-dragomirov/nethacker@e29eb82 (the verified-tier leader): Healers (pf_hg, pf_hh)
  and Samurai (pf_v35) play specialist engines; everyone else plays nhbot with DIVE_XL 8
  (nhbot is then identical to e29eb82's pf_base apart from the changes listed here).
- `roles.py`: per-identity overrides of engine settings (only for nhbot identities).
- `MEDUSA_HOP` (off pending A/B): on Medusa's level with no dry square on our islet, step into a one-square moat
  channel toward land that has one (trap.c drown(): the hero crawls out at once to a random free land square).
- `MINES_TOOL_TRIP` (on; +0.018 +- 0.007 per game over 272 paired held-out games): a tool-less planned dive takes the Mines route for any race (it was for
  dwarves and gnomes only), so humans, elves and orcs go and take a dwarf's pick-axe.
- DT6A's two-page `#enhance` fix (DT6A/nethacker@c9a42ac): tty menus restart item letters on each page; the parser's
  assert then fired on every fight start.
- CleverShovel's ring/amulet/scroll module (CleverShovel/nethacker@9dc0822 V1, @29ab0a7 V2), Wizards only, behind
  `RING_MODULE` (A/B pending): wears identified useful rings (slow digestion, free action, poison resistance...),
  combat-only rings in fights, sheds rings when Hungry, reads scrolls at safe moments to identify rings/amulets.
- Archeologists dig-dive from XL 5 instead of 3 (`ARC_DIG_DIVE_XL`): +0.024 +- 0.013 over 236 paired held-out games.
- Small fixes found by log analysis: the panic-loop breaker now also forbids a square a monster keeps blocking
  (`PANIC_TILE_FIX`; one grind sat 38k turns), divers keep fighting with the wielded pick-axe/mattock unless the best
  weapon is clearly better (`DIG_TOOL_MELEE`), a timed-out pet ditch is retried (`DITCH_RETRY`), a trapping gas spore is
  only hit when its blast can't kill (`SPORE_TRAP_FIX`).
- Known cold/fire wands are zapped only with a free run of squares behind the target (`RAY_BOUNCE_FIX`): seven logged
  deaths came from the bot's own bounced ray.
- `AT_THREAT_AVOID` (off pending A/B): while an elf, soldier or other Elbereth-ignoring meleer comes for a pick-axe
  digger above Medusa's level, no pit is started (every attack stops the dig; in the pit the fight is at -3 to-hit): a
  known wand of digging holes the floor at once, else the @ is fought on level ground first.
- **v3:** human Priests play nhbot instead of pf_pa (+0.053 +- 0.022 per game over 113 paired held-out games); bug fixes
  from a log study of the games that end above Dlvl 10 (`research` notes in the workspace): a prayer interrupted by a
  strategy switch is still recorded (`PRAYER_RECORD_FIX`), the prayer model's alignment record follows pray.c (+1 only
  for prayers without major trouble, `RECORD_MODEL_FIX`), fight2 charges a ray's bounce through us its real cost
  (`SELF_ZAP_FIX`), no pickup that leaves us Stressed and a lycanthrope's corpse weighs what its human form does
  (`HEAVY_LIFT_GUARD`); a garbled Elbereth is rewritten after a mid-dig faint (`ELBERETH_REWRITE_FIX`).
- Tried and left off (flags kept for reference): `AT_THREAT_AVOID` (no pit while an elf/soldier comes: -0.004 +- 0.003
  over 235 deterministic pairs), `MEDUSA_HOLE_CYCLE` (skip Medusa's level through our own hole from above: the skip works
  1 time in 4-6, but the extra landings cost more, -0.015 +- 0.005 per Medusa game), Wizards on the Dlvl-1 grind
  (-0.058 +- 0.026 over 101 pairs).

