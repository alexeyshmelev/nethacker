# NetHackers rules and evaluation audit

Updated 2 December 2026. This is a source-backed design report, not a measured
claim of a stronger bot or a complete formalization of NetHack.

## 1. The target needs two separate success criteria

NetHackers progression and the probability of winning a game are different
quantities. Its scorer keeps the highest value reached in a lookup table over
dungeon depth, experience level, selected Quest locations, the Astral Plane,
and actual ascension. Each identity is evaluated by the mean over its required
episodes. The table descends from the BALROG metric, whose values were estimated
from human games. A value attached to an experience level therefore does not
estimate the chance that this bot, with its current inventory and policy, will
eventually win. Sources: [current scorer](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/progress.py),
[BALROG metric definition](https://balrog-ai.github.io/docs/envs/nle.html).

| Achievement | Credited progression |
|---|---:|
| Experience level 8 | 7.4536% |
| Experience level 14 | 49.4039% |
| Experience level 15 | 57.7882% |
| Experience level 16 | 62.6122% |
| Dungeon depth 28 | 60.1565% |
| Quest Home 2 | 54.6185% |
| Astral Plane | 87.4587% |
| Ascension | 100% |

These are lookup values, not results from an experiment in this project.
Experience level 16 alone crosses a 60% progression target even if the agent
has no functioning endgame. Conversely, a winning run can use a strategy that
delays experience gain. The engineering objective should therefore record both
mean progression and ascension rate, with explicit denominators and the full
identity grid. A human benchmark near 60% needs its original protocol before
it can support a direct human comparison.

The website's different sections also do not all measure the same thing.
Per-identity frontier values, role aggregates, historical impact, recent
improvements, and breakthrough size are distinct rankings. A top current bot
need not lead a historical accumulation of earlier advances. Live API data,
coverage, epoch and exact source commits are needed for a leadership claim.
Search-engine snippets of dynamically populated frontier values are insufficient.
Source: [NetHackers website](https://nethackers.dunnolab.ai/).

## 2. A version discrepancy was found

The website calls its environment NetHack 3.6.6. The inspected NetHackers
repository is version 0.37.9 at commit
`2461075b5b42dcd58da1dc0ebad6f674b50590aa` and pins `nle==1.3.0`. The NLE
`v1.3.0` release commit is
`70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655`. Its `include/patchlevel.h` defines
version 3, minor version 6, patch level 7. The source dependency is therefore
NetHack 3.6.7. Sources: [benchmark dependency](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/pyproject.toml),
[base-image build](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/nle-base/Dockerfile),
[release header](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/include/patchlevel.h).

This audit has not executed the official arena image to confirm its compiled
version. The image digest and the game's own version output must be recorded
before formal scoring. The mismatch is a concrete provenance issue. It does
not by itself prove that any published score is incorrect. The release header
also records a 3.6.7 engraving fix, so assuming all behavior is byte-identical
would be unjustified.

## 3. The actual benchmark contract

A submission is a directory containing `bot.py` and `make_agent()`. The returned
object receives `reset(initial_observation)` followed by `act(observation)`.
An action is an integer index into `nle.nethack.ACTIONS`, not its character code.
A fresh bot process is used for each episode. No runtime network is available.
The ordinary `random` and NumPy generators are seeded, and the Python hash seed
is fixed. Clock-dependent or system-random behavior would undermine replay.
Source: [bot contract](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/docs/harness.md).

| Contract element | Observed value |
|---|---|
| Character grid | 73 legal role, race, alignment and gender identities |
| Roles | 13 |
| Legal role, race and alignment triples | 38 |
| Public sample | 15 trajectory IDs per identity |
| Full public grid | 1,095 episodes |
| Private sample | Documented as 15 per identity, configured by the hub |
| Platform | Pinned `linux/amd64` arena image |
| Input-step limit | 1,000,000 |
| Stalled-world limit | 10,000 input steps without a turn-counter change |
| Local startup, reset and action hang guard | 120 seconds each |
| Whole-box limit | 3,600 seconds multiplied by its number of episode waves |
| Autopickup | Initially disabled by the benchmark wrapper |
| Bones | Disabled by the inherited NLE options |
| Wizard mode | Disabled by `NetHackChallenge` |
| Moon phase | Fixed by the benchmark wrapper |

The 73 identities follow the engine's compatibility rules. The 35 triples
outside Valkyrie allow both genders. Valkyrie's three triples allow female
characters only. Full identities are stored in `rules.json`. Sources:
[identity catalog](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/hub/objectives.py),
[environment](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/environment.py),
[NLE options](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/nethack/nethack.py),
[challenge implementation](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/env/tasks.py).

The policy receives map glyphs, characters, colors and specials, the 27-value
status array, messages, inventory glyphs, item strings, letters and classes,
terminal characters and colors, the cursor, and miscellaneous prompt state.
The game remains partially observed. Reading engine source does not make hidden
terrain, private RNG state, exact monster internals or hidden alignment counters
available to the policy.

An exception, invalid action, or bot timeout zeroes the entire episode's credited
progress, even after deep progress. A robust prompt parser and bounded execution
are consequently performance features. The no-turn timeout does not detect
endless loops that keep advancing world turns. Separate route-cycle and
objective-stagnation checks are needed. Source:
[trajectory failure handling](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/trajectory.py).

Public trajectory IDs are deterministically expanded into seeds. Private games
use a different secret and are run by the official verifier. A program is
evaluated over every identity, and partial coverage can appear before the full
grid is complete. Private results expose aggregates rather than seeds. Reusing
public seeds for every design choice is not independent validation. Source:
[verification protocol](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/docs/verification.md).

## 4. Complete input scope and its limits

The source-derived catalogue contains all 121 action indices, 118 distinct
keycodes, and 85 members of `Command`. The remaining indices comprise eight
ordinary directions, eight longer movements, upstairs, downstairs, wait,
message continuation, and sixteen text characters. Three keycodes appear in
both the command and text enums. The exact mapping is in `actions.json` and the
readable table in `actions.md`. Source:
[pinned action table](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/nethack/actions.py).

| Skill family | Operations that the controller must support |
|---|---|
| Movement | Eight-direction movement, cautious and repeated movement, forced fight, stairs, waiting, jumping, travel, teleport and riding |
| Terrain | Open and close doors, kick, force locks, search, untrap, dig through tool or wand use, move boulders and interact with features |
| Combat | Melee, thrown items, quivered missiles, spells, wands, form abilities, turning undead, dual wielding and weapon swapping |
| Inventory | Pick up, drop, select counts, reorganize letters, inspect, loot, tip, container transfers and quiver selection |
| Equipment | Wield, wear and remove armor, wear and remove accessories, change tools and inspect equipment |
| Consumables and tools | Eat, quaff, read, apply, dip, rub, engrave, invoke, wipe and dispatch object-specific uses |
| Character and religion | Talk, enhance skills, pray and offer sacrifices or the Amulet |
| Commerce | Pay bills and negotiate item-specific shop prompts, with ownership tracking |
| Information | Look, inspect a symbol or creature, inspect inventory and status, discover item types, inspect spells and map overview |
| Interface | Text entry, menu selection, counts, confirmations, pagination, cancellation, options and extended commands |

These are not independent one-key actions. `APPLY` dispatches on object type.
A key that means movement during normal play can select an inventory letter in
a menu or become a letter in a wish. A complete command table therefore solves
only the input-index problem. The next layer is a transactional skill executor
with recognized preconditions, expected prompts, interruption handling,
bounded retries, and observed completion conditions. A queued string of keys
cannot safely stand in for that executor.

`UnsafeActions` and `WizardCommand` are source enums outside the permitted tuple.
The shell command's key appears in the tuple but its shell behavior is disabled
in NLE. The catalogue records these distinctions. The parameter lists are a
curated interface guide, not a claim that every tool, spell, menu or text grammar
has been exhaustively modeled.

## 5. Rules that shape a viable winning controller

### Navigation is a changing graph

Main-dungeon depth does not uniquely identify a level. The same apparent depth
can occur in another branch. Maps need keys based on dungeon number and level
number, with persistent edges for stairs and portals. Diagonal legality depends
on terrain. Ordinary movement cannot enter an open door diagonally, and a
doorless opening is not the same object. Water, lava, boulders, traps, body form
and movement abilities change the graph. Every failed move should update a
belief and trigger replanning. Sources:
[dungeon definitions](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/dat/dungeon.def),
[official Guidebook](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/doc/Guidebook.txt).

### Survival requires more than expected melee damage

Special attacks, status deadlines, ranged lines of fire, speed, equipment-change
time, consumable access and retreat geometry all affect whether a turn is safe.
Combat planning should evaluate a short sequence through the next decision
point, with conservative bounds for unknown monster capabilities. The full
combat engine still requires a module-by-module audit. `rules.json` explicitly
marks that backlog rather than treating a short threat list as a complete model.

Elbereth is a particularly dangerous overgeneralization. The engine's
`onscary()` excludes several species and roles, including the Wizard, Riders,
humans and minotaurs, and handles sight, peacefulness, shopkeepers and priests.
It also disables engraving protection in Gehennom and the endgame. It is not a
universal shield against all attack modes. Attacking can erase the engraving.
Sources: [fear predicate](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/monmove.c#L135-L182),
[engraving](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/engrave.c),
[Guidebook](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/doc/Guidebook.txt).

### Inventory is a set of capabilities with constraints

An item can supply escape, a resistance, reflection, a cure, food, identification,
mobility, a ritual dependency or combat power. Its value depends on what the
hero lacks and what the next route needs. Identity, curse state, enchantment,
charge count and accessibility must remain separate beliefs. A bag can improve
carrying capacity while adding access time and destructive interactions.

The recursive `mbag_explodes()` check handles magic bags, charged cancellation
wands, charged bags of tricks, and their nested contents. An apparently harmless
outer container is not sufficient evidence that its contents are safe. Corpses
also have touch hazards, and manipulating a Rider corpse revives it. These are
reasons for explicit object-specific rules rather than generic item ranking.
Source: [pickup and container logic](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/pickup.c).

### Food and prayer have adverse cases

Eating is not monotonically helpful. Satiation can lead to choking. Corpse
effects depend on species, age, status and resistances. A cure for one condition
is not a cure for every condition. Sources:
[food and corpse effects](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/eat.c),
[Guidebook](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/doc/Guidebook.txt).

Prayer readiness depends on cooldown, luck, anger, alignment, trouble, altar
alignment and form. The hidden exact timer should be represented conservatively
from observed events. A low HP threshold alone is insufficient. Ordinary divine
rescue cannot be assumed in Gehennom. Source:
[prayer checks](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/pray.c#L1794-L1839).

### The Quest has explicit gates

The conventional leader admission requires experience level at least 14,
alignment record at least 20, and both current and underlying alignment
matching the original alignment. Acceptance by the leader is a separate state.
Permanent conversion can close the standard path. A planner must observe
acceptance and collect the actual Bell, not mark the Quest complete when it
merely enters the branch. Sources:
[Quest thresholds](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/include/quest.h#L42-L46),
[Quest eligibility and transitions](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/quest.c).

### Ascension requires an implemented late game

The conventional route obtains the Bell of Opening from the Quest, the
Candelabrum from Vlad's Tower, and the Book of the Dead from the Wizard. It
locates the invocation square, prepares the ritual, enters the Sanctum, acquires
the real Amulet, returns to the surface, and crosses Earth, Air, Fire and Water
before the Astral Plane. Mines, Sokoban and Castle are valuable resource routes,
but they should not be encoded as universally necessary completed tasks.
Sources: [branch structure](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/dat/dungeon.def),
[Wizard and artifact logic](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/wizard.c),
[ritual implementation](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/spell.c#L205-L267).

The ritual has narrow timing and item conditions. The Book must not be cursed.
The Candelabrum must have seven candles, be lit, and not be cursed. The
noncursed Bell must have been rung fewer than five moves before reading. The
hero must occupy the invocation square and not a staircase. A planner should
check these conditions immediately before the sequence and account for all
intervening world turns. Successful invocation also begins persistent
interference. Sources: [Book behavior](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/spell.c#L205-L267),
[Bell and Candelabrum use](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/apply.c).

On Astral, the real Amulet must be offered at the high altar matching the
hero's current alignment. Offering at the wrong high altar is not an ascension.
Actual terminal status must determine success. Neither a message mentioning
Astral nor the scorer's 87.4587% milestone constitutes a win. Source:
[final offering branches](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/src/pray.c#L1498-L1567).

## 6. What has been built and what remains

The action extractor reads AST nodes without executing the downloaded source,
checks the exact source Git blob, preserves action order and duplicate keycodes,
and generates a machine-readable catalogue. It rejects source drift. Six
standard-library tests passed, including arbitrary-code nonexecution,
unsupported-expression rejection, alias preservation, catalogue consistency and
acyclic dependency validation. These are infrastructure tests, not gameplay
evaluations.

The rule inventory contains 22 domains and 72 testable requirements, with review
status and primary-source pointers. Its conventional ascension graph has 21
nodes. These records are specifications for a policy and its validation.
They are not implementations of the 72 behaviors, and they are not a proof of
all NetHack rules.

The next work should establish an official runtime baseline, remove exceptions
and prompt desynchronization, turn high-frequency failure cases into guarded
skills, then implement the missing dependency path to a first repeatable
ascension. A practical architecture combines a belief state, a bounded
transactional executor, a short-horizon tactical planner, and a capability-based
strategic planner. Role-specific policies can share that machinery while
choosing different equipment, resource routes and combat tactics.

Formal methods become useful once a small subsystem has a precise model.
Candidate targets include action-index correctness, container insertion
invariants, the invocation timing guard, Sokoban deadlock checks, and planner
dependency invariants. A theorem about an abstract model is only as good as the
translation from game observations and engine semantics. Formalizing all of
NetHack before running a representative baseline would delay the evidence
needed to decide where correctness work has the highest value.

## 7. Evaluation needed for a credible improvement

Use the official pinned image for reported results. Hold a disjoint local
validation set aside before selecting changes. For each experiment, record the
candidate and baseline commits, identity, seed, outcome, milestone, turns,
input steps, failure status, cause of death, wall time and arena digest.
Separate improved survival from improved progression and actual wins.

An identity-macro mean gives each of the 73 identities equal weight. If every
identity has fifteen episodes, it equals the episode mean across the complete
grid. A role-macro mean would give thirteen roles equal weight and is a
different aggregate, since roles have different numbers of legal identities.
Neither aggregate should silently replace the other.

Use paired differences on common local seeds, report uncertainty, and avoid
selecting a winner from a single lucky seed. Check regressions per identity and
per failure category. Treat the official private verifier as a later external
generalization test. Its fifteen episodes per identity are still a small sample
for a strong per-identity win-rate claim. No ranking or human-superiority claim
is supported by the catalogue, static audit or unit tests alone.

## 8. Real-engine invocation validation

The native pinned NLE 1.3.0 runtime now reports `Unix NetHack Version 3.6.7`
through the game's ordinary version command. The official arena image still
needs its independent fingerprint check.

A development-only fixture exercised the new invocation controller in the
actual engine. The fixture used visible wizard UI commands to acquire and
identify the items and reach a genuine invocation square. It then supplied
only public observations and an authentic vibration message to a fresh normal
controller. The controller used fourteen ordinary action keys from world turn
3 through turn 7. It lit the Candelabrum, rang the Bell, read the Book, handled
the intervening messages and finished with a real staircase. Normal `LOOK`
reported the down staircase, and moving off it exposed `>` in the public map.
The complete trace is in `ritual_scenario_result.json`.

This test found a real protocol defect. NetHack prints the stairwell message
and can wait at More before creating the stairs. The executor now remembers
the observed effect and finishes the pending message input before returning
success. It also rechecks artifact curse state, candle count, candle light and
Bell freshness at the inventory selection prompt. Bell timing is measured
from the action's input turn rather than its later feedback turn.

The fixture uses `!implicit_uncursed` to make known uncursed item states
explicit. Under the default display option, an identified Bell can omit the
word `uncursed`, and Bell self-identification can expose its charges without
establishing its curse state. The parser keeps that ambiguous case unknown.
Production integration needs persistent item beliefs or an explicit display
setting. It must also create fresh evidence and a fresh controller on every
episode reset. A matching position and later turn do not prove episode identity.

Run the integration test with the pinned runtime and
`NETHACKER_RUN_NLE_SCENARIOS=1`. The fixture remains opt-in and separate from
normal evaluation. It validates one local late-game skill. It does not show
legal artifact acquisition, a complete ascension, generalization, or a score
improvement.
