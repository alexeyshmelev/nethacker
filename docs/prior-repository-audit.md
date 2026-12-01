# Prior repository audit

## Scope and version distinction

This document audits two immutable historical versions. The original 25-item audit below covers the default branch at `f0538925245a8d31e0841342f3b45d016737a74c`. The final section independently checks the stronger historical base, `cc37d9c58cb322ddca05844331a5d01a02e97db3`, used for the new development branch. Findings about one version must not be transferred to the other without evidence. In particular, the stronger base already includes broader spell handling, evaluation helpers, and a changelog of historical paired experiments.


Inspected on 2026-12-02. Repository: https://github.com/alexeyshmelev/nethacker.
Default branch `main`, commit `f0538925245a8d31e0841342f3b45d016737a74c`.
The GitHub API gives the commit timestamp 2026-09-28T21:41:19Z.
The local checkout is `/workspace/scratch/40c6ef8628ab/prior-audit`.

## Architecture and provenance

This is already a substantial symbolic portfolio. `bot.py` contains all 73 identity routes and dynamically imports one of ten adapters. Each adapter drives a vendored AutoAscend-family package in a background thread. The packages are `ddj`, `rog`, `pf_v35`, `pf_v36`, `pf_v37`, `pf_v38`, `pf_v41x`, `pf_vk_s23`, `pf_kef_d42161f`, and `pf_vlom_9ef4063`.

An AST-only inventory counted 466 Python files and 218,200 lines. The exact counts include repeated generated object/monster data and duplicated engines, not 218,200 lines of independent design.

`README.md` and `nethackers.solution.json` identify the parent as daglar-dragomirov/nethacker@bdf6eb25643df80b8fa2745ca727f1a445333e37. The latest patch substitutes two lawful human Archeologist routes with the `ddj` engine and two chaotic human Rogue routes with `rog`. The manifest credits 19 influences. The README explicitly says to evaluate before comparing leaderboard results and claims no ascension.

Direct third-party imports are `nethackers`, `nle`, `numpy`, `numba`, `nltk`, `cv2`, `scipy`, and `toolz`. There is no dependency manifest, test suite, evaluation result table, build-portfolio script, or experiment ledger in this commit. `bot.py` refers to `build_portfolio.py`, which is absent. Some historical experimental conclusions survive only as code comments.

Source links use the pinned commit below:

- [Router](https://github.com/alexeyshmelev/nethacker/blob/f0538925245a8d31e0841342f3b45d016737a74c/bot.py)
- [Manifest](https://github.com/alexeyshmelev/nethacker/blob/f0538925245a8d31e0841342f3b45d016737a74c/nethackers.solution.json)
- [Default engine's planning](https://github.com/alexeyshmelev/nethacker/blob/f0538925245a8d31e0841342f3b45d016737a74c/pf_v37/dive_logic.py)
- [Default engine's configuration and experimental comments](https://github.com/alexeyshmelev/nethacker/blob/f0538925245a8d31e0841342f3b45d016737a74c/pf_v37/jf_config.py)

## Confirmed limitations and defects

These are confirmed source observations. Their score impacts have not been measured in this audit. They are not an exhaustive list of every possible NetHack failure.

| # | Finding | Source evidence | Consequence |
|---|---|---|---|
| 1 | The principal objective is depth/progression, not ascension. | `pf_v37/dive_logic.py:1-17` explicitly describes best milestone and death costing nothing. | A good progression score can coexist with zero ability to win. |
| 2 | Quest completion is deliberately bypassed. | `pf_v37/dive_logic.py:1318-1320`, `4871+`: any Quest visit calls `leave_quest()`, whose docstring says the arrival score is banked. | The agent does not pursue the Bell and role artifact required by its normal ascension route. |
| 3 | No executable invocation or final ascent strategy was found in the default engine. | Bell, Candelabrum, Book and Amulet matches are object definitions or parser notes, not an invocation planner. | Tuning early survival cannot remove this architectural ceiling. |
| 4 | Elemental-plane identifier remains a placeholder. | `pf_v37/level.py:15` has `PLANE = 1000`, also in `ddj` and `rog`. | Level transitions and final-plane navigation are not finished. |
| 5 | The reusable level graph omits portals. | `pf_v37/level.py:64-75` accepts `portal=True` but adds only up/down staircase masks. | The general route planner cannot represent Quest/planes/Wizard-tower portal topology. |
| 6 | The graph traversal assumes every connection is an up/down staircase. | `pf_v37/exploration_logic.py:63-78` asserts a nonempty `<`/`>` direction. | Simply adding portal objects to the graph would still fail without transition types. |
| 7 | General branch discovery only knows Mines and Sokoban. | `pf_v37/exploration_logic.py:105-133` ends with `assert 0` for other unknown dungeons. | Special-purpose dive code compensates for selected cases, not the whole game. |
| 8 | Some tour branches require the nonexistent ninth Mines level in eight-level Mines. | `pf_v37/global_logic.py:759-763` tests exact `(GNOMISH_MINES, 9)`. The older `rog` branch explicitly documents and mitigates this at `rog/global_logic.py:638-642`. | Depending on route, a tour can wait until its stall timeout. A source-correct fix should detect the actual terminal level, rather than always skipping at level 8. |
| 9 | Wizard, Priest, Monk and other spellcasters lack general spell parsing in the default engine. | `pf_v37/character.py:428-435` only parses spells for Healers. | Important role abilities cannot enter a unified action choice. |
| 10 | Skill advancement selects the first available skill. | `pf_v37/character.py:478-481`. | Scarce skill slots are not allocated against role or intended weapon/casting plan. |
| 11 | Ranged range is hardcoded. | `pf_v37/character.py:615-617` returns 7. | Candidate attacks need not match strength, projectile weight, launcher and form. |
| 12 | Monster-specific melee modeling is absent. | `pf_v37/character.py:619-626` raises `NotImplementedError` when a monster is passed. Further comments omit target AC/state, luck, encumbrance, trapping, polymorph, and two-weapon/riding. | Weapon ranking and decisions use an incomplete combat model. |
| 13 | Speed classification uses name substrings. | `pf_v37/combat/monster_utils.py:21-26`. | Movement risk omits many fast species and hero speed/form conditions. |
| 14 | Immediate melee danger uses two fixed HP thresholds. | Same module, `imminent_death_on_melee`: 16 HP for selected names, otherwise 10 HP. | Actual attacks, speed, resistances, statuses and number of attackers are not the decision variable. |
| 15 | Passive-hazard protection varies by disabled configuration. | `pf_v37/combat/monster_utils.py:6-11`, `pf_v37/jf_config.py:HAZARD_FIXES=False`. | Spotted/ochre jelly and gelatinous-cube handling is not uniformly enabled in this variant. |
| 16 | Full HP can authorize melee against a cold passive monster without checking resistance. | `consider_melee_only_ranged_if_hp_full` allows brown mold/blue jelly at full HP or for Valkyries. | Full HP is not itself a guarantee that a passive attack is survivable. Exact outcome needs scenario tests. |
| 17 | Monks categorically refuse melee weapons and body armor. | `pf_v37/item/inventory.py:827-830`, `926+`. | The actual damage/armor penalty tradeoff cannot be evaluated dynamically. |
| 18 | Useful bags are never filled. | `pf_v37/global_logic.py:163-178` assigns `to_bag=False` after computing a safety predicate. | Inventory capacity and weight handling leave bag-of-holding value unused. A proper fix must also model cancellation/nested-bag explosion hazards. |
| 19 | Shopping is narrow. | `BUY_FOOD=True` and food-purchase helpers exist, but no general shop value/identification/protection purchasing planner was found. | Do not describe this fork as having no shopping. It buys food, but still misses broader shop strategy. |
| 20 | Portfolio selection uses public means, without preserved selection data. | `bot.py:19` comment, missing `build_portfolio.py` and raw results. | The table cannot be independently regenerated or checked for selection bias from this commit. |
| 21 | Critical fixes drift across ten copied packages. | Same algorithms and data repeated under ten package names, with meaningful behavior differences. | A patch to the default engine does not improve identities routed elsewhere. |
| 22 | Thread failures can become repeated ESC actions without a useful recorded diagnosis. | `adapter_rog.py:109-119`: after `_thread_error`, every action is fallback, with no recovery. | Runs may spend the stall budget doing nothing. The other adapters have a more capable restart layer. |
| 23 | Restart reconstructs an agent with only selected state. | `adapter_pf_v37.py:_start` copies character/prayer state, but creates new map, inventory and strategy state. | Recovery can lose exploration and item beliefs. This is a risk, not proof every restart fails. |
| 24 | Runtime behavior depends on wall-clock thresholds. | `adapter_pf_v37.py:WALL_BUDGET_SECONDS`, hang/compile thresholds, async exception injection. | Comparability requires a pinned architecture/image/resources, especially around cold compilation and recovery. |
| 25 | No project-local regression or scenario checks accompany rules claims. | Repository file inventory. | The sizeable source-derived prayer and survival additions are not currently guarded by a reproducible test suite. |

## Existing strengths to retain

- Observation-only, executable symbolic policy with identity routing.
- Exploration, item identification, equipment selection, Sokoban solvers and combat machinery inherited from AutoAscend.
- Restartable short tasks and state-derived replanning in the dive controller.
- Many concrete defenses against starvation, dangerous corpses, Elbereth misuse, drowning and stuck transitions.
- Source-derived `nhmodel/prayer.py`: discrete cooldown distributions, observed luck/alignment changes, major-trouble ordering, and a physical damage model. This should be reviewed and reused rather than replaced with a generic HP threshold.
- Dedicated Castle, Valley and Gehennom modules. It would be inaccurate to characterize the whole fork as ending at AutoAscend's original Mines TODO.
- Code comments do record negative experiments and rejected changes. They are useful leads, but are not independently reproducible evidence without raw episode records.

## First implementation priorities

1. Establish an evaluation contract before claiming improvements. Require a predeclared complete identity/dungeon panel, immutable runtime and seed metadata, failure-inclusive denominators, paired per-dungeon analysis, and independent train/validation/test data. Keep progression and ascension as distinct endpoints.
2. Test the environment/adapter boundary, including first observation, prompt state, stale action queues, reset/close, failure recording and deterministic action replay.
3. Add a shared rule-aware safety and state layer, then integrate it gradually into the actual selected routes. Preserve old behavior as the control until paired evaluation supports a replacement.
4. Build an ascension dependency planner with explicit missing capabilities. Quest, Castle wish acquisition, resistances, Invocation items, Sanctum, return path and the planes must all become executable tested skills.
5. Promote a change only after scenario validation and a fresh complete panel. A favorable average from 15 reused public dungeons is insufficient evidence of all-identity improvement or superhuman play.

## Caution about quoted scores

This audit did not execute full games. The repository has no machine-readable score artifact at the inspected head. Numeric improvement comments inside configuration files must be labeled historical developer reports, not current measured results. The latest README explicitly disclaims an ascension.


## Stronger historical base addendum

Checked on 2026-12-02 against `cc37d9c58cb322ddca05844331a5d01a02e97db3`. This section describes that frozen baseline, not the behavior of every new fix in the development branch. Source inspection establishes the code path or missing implementation. It does not establish how much any individual defect changes a score.

### Existing capabilities that change the diagnosis

The router uses the coherent `nhbot` engine for most identities. Gnome Healers, human Healers, and Samurai use `pf_hg`, `pf_hh`, and `pf_v35`, respectively. Two other packages remain in the tree but are not active default routes. The default parser handles Healer, Wizard, Monk, and Priest spells. The baseline also carries explicit lizard and acid-blob stoning cures, Castle treasury machinery, controlled level teleportation, and source-informed prayer logic. Sources: [router](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/bot.py), [spell parser](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/character.py), [emergency strategies](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/agent.py), and [Castle treasury](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/castle_treasury.py).

The baseline's [CHANGES.md](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/CHANGES.md) records successful and rejected paired experiments, with borrowed code credited. Its [tools directory](https://github.com/alexeyshmelev/nethacker/tree/cc37d9c58cb322ddca05844331a5d01a02e97db3/tools) includes development runners and comparisons. These historical reports are valuable evidence of development intent. Their quoted numerical effects have not been rerun here, and the raw historical episode ledger was not present in this checkout. The original audit's “no evaluation helpers” finding applies only to `f053892`, not to the repository's entire history.

### Confirmed limitations in the stronger base

| ID | Baseline observation | Source and implication |
|---|---|---|
| B1 | Quest entry is followed by an explicit departure strategy. | `nhbot/dive_logic.py` dispatches every Quest visit to `leave_quest()`, which banks the arrival milestone. The normal Bell and role-artifact acquisition route is therefore unfinished. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/dive_logic.py). |
| B2 | No complete Invocation, Sanctum, Amulet return, or elemental-plane policy was found. | `PLANE = 1000` remains a placeholder. The general graph's `get_stairs(portal=True)` still does not include portal edges. Specialized dive code does not constitute an executable ascension route. [Level representation](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/level.py). |
| B3 | The enabled wish route spends scarce wishes on deep progression. | `WISH_TELEPORT_ROUTE=True` obtains teleport control and cursed teleportation scrolls to reach deep Gehennom. This is deliberate score optimization. A winning policy needs a different resource objective, readiness conditions, and an acquired artifact plan. [Configuration](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/jf_config.py), [wish route](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/tele_route.py). |
| B4 | Unknown blessed/uncursed/cursed status is converted to uncursed. | `ItemManager.get_item()` unconditionally changes the remaining `UNKNOWN` status to `UNCURSED`. This destroys uncertainty that matters for cures, equipment and ritual objects. Display-derived inference for Priests is separate from this unconditional fallback. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/item/item_manager.py). |
| B5 | Several specific yes/no exceptions are followed by a generic “yes”. | `Agent.update()` detects `[yn]` anywhere in the terminal and answers yes after a small exception list. The response is not tied to an initiating operation, so unrelated prompts can authorize the wrong action. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/agent.py). |
| B6 | Cursor conversion subtracts before converting an unsigned byte to an integer. | `tty_cursor[0] - 1` can overflow or wrap at terminal row zero. The same code is copied into the specialist engines. Convert to a signed Python integer before subtracting. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/agent.py). |
| B7 | Full-HP sickness does not trigger the healing-potion branch. | The potion branch is gated by low HP. Food poisoning and terminal illness can therefore proceed while a suitable known potion is carried. The separate fatal-condition prayer branch does not make all such cases safe, especially in Gehennom. Source rules distinguish blessed healing from uncursed or blessed extra/full healing. [Baseline strategy](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/agent.py), [engine potion rules](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/potion.c). |
| B8 | The first stoning fallback can pray in Gehennom, and can select a corpse inside a bag for direct consumption. | The first `prop.stoned` branch has a five-turn prayer-gap check but no region guard. It scans `flatten_items(...)`, then calls `eat(..., smart=False)`, whose direct-item path requires immediate inventory membership. A later fatal-condition branch has a region guard and smart extraction, but the earlier branch can preempt it. [Strategy](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/agent.py), [consumption path](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/nhbot/item/inventory.py). |
| B9 | Development records can retain progression after a bot exception. | `tools/devrun.py` catches exceptions and then records `env.metrics().progress`. Official scoring zeroes bot-attributable failures. Comparing those unnormalized records can overstate the score of a crash-prone policy. [Runner](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/tools/devrun.py), [official trajectory handling](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/trajectory.py). |
| B10 | Development output does not preserve enough provenance to prove comparable runs. | The output omits the evaluation ID, complete runtime fingerprint, immutable source digest, and explicit ascension endpoint. Existing tags reuse a prior snapshot and skip existing rows without validating these settings, so reusing a tag can mix incompatible executions. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/tools/devrun.py). |
| B11 | The comparison helper silently overwrites duplicate keys and compares only the intersection of completed files. | `tools/devcmp.py` indexes rows by identity and integer seed, then takes the intersection. This does not establish a complete predeclared panel and can pair identical seed numbers from different derivation namespaces. Its row-wise standard error also does not preserve dependence between identities sharing a dungeon. [Source](https://github.com/alexeyshmelev/nethacker/blob/cc37d9c58cb322ddca05844331a5d01a02e97db3/tools/devcmp.py). |

The new `evaluation/` package addresses B9–B11 for new experiment records. It leaves the historical developer tools intact and labels native diagnostics separately from official leaderboard results. Its checks cannot prove that an operator supplied truthful seed provenance or never tuned on a test set. A complete experiment ledger and a genuinely fresh final panel remain necessary.
