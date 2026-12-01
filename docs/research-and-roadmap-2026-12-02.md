# A path to a winning NetHackers agent

Updated 2 December 2026, Europe/Amsterdam.

## Outcome and scope

The most promising starting point is the user's historical `cc37d9c` submission,
combined with a new layer of guarded actions, observed skill outcomes and
explicit ascension planning. That is the base of this development branch.
The current public leaders are strong at gaining intermediate progression.
The audited routes still omit major parts of the ordinary winning path.

This work delivers a complete extraction of the permitted input table, a partial
source-backed rule specification, audits of the old repository and leading
public code, live score evidence, concrete survival fixes, a working Invocation
skill in a controlled real-engine scenario, and evaluation tools. It does not
deliver a complete autonomous ascender, an exhaustive proof of the game rules,
or a measured improvement on the official board. The remaining implementation
steps and their acceptance criteria are specified below.

### Evidence index

| Evidence | Scope |
|---|---|
| [Scoreboard snapshot](evidence/scoreboard_snapshot.json) | Live public API responses, source timestamps, SHA-256 hashes, ranks and aggregation caveats |
| [Prior repository audit](prior-repository-audit.md) | 25 findings in current main, plus a separately scoped audit of the stronger historical base |
| [Public solution audit](public-solutions-research.md) | Current verified leader, public-seed router and source-level limitations |
| [Rules research](../knowledge/research_report.md) | Benchmark contract, source versions and important game interactions |
| [Actions](../knowledge/actions.md) | Every allowed action index, keycode, aliases and parameter family |
| [Rules](../knowledge/rules.json) | 22 domains, 72 testable requirements, provenance and explicit incomplete coverage |
| [Validation](validation.md) | Tests, native paired smoke panel and limits of the evidence |

## 1. Choose the right target before optimizing

NetHackers progression is the maximum credited milestone reached in an episode.
Its table includes experience level, dungeon depth, selected Quest locations,
Astral arrival and ascension. A dead character can retain high progression.
Bot errors, bot-action timeouts and invalid actions zero the episode. A
trajectory timeout retains the progress credited by the harness. The
score does not estimate the current bot's probability of winning.
Sources: [scorer](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/progress.py),
[trajectory handling](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/src/nethackers/arena/trajectory.py),
[BALROG metric](https://balrog-ai.github.io/docs/envs/nle.html).

| Milestone | Credited progression |
|---|---:|
| Experience level 15 | 57.7882% |
| Experience level 16 | 62.6122% |
| Dungeon level 28 | 60.1565% |
| Dungeon level 50 | 80.6796% |
| Astral Plane | 87.4587% |
| Ascension | 100% |

These are lookup-table entries, not measured outcomes from this branch. Reaching
experience level 16 crosses 60% progression without solving the late game.
Therefore the project should track two objectives in parallel.

1. **Benchmark strength.** Mean progression over every one of the 73 legal
   role, race, alignment and gender identities, plus every identity's score.
2. **Game mastery.** Fraction of games that actually ascend, reported overall
   and by identity, with death causes and failure stages.

The claimed human reference near 60% needs its original metric, identities,
game version, episode selection and resource limits before a human comparison
is defensible. Until then, exceeding 60% mean progression is a useful explicit
engineering target. It is not evidence of a 60% win rate or superhuman play.

### The live frontier

The following values come from saved API responses generated around
00:27–00:39 CET on 2 December 2026. They can change. The verified generalist
snapshot contains 2,186 entries, of which 1,877 cover all 73 identities.
Sources: [verified board](https://nethackers.dunnolab.ai/board?scope=generalist&tier=verified),
[saved evidence](evidence/scoreboard_snapshot.json).

| Entry | Mean progression | Identity coverage | Recorded ascensions | Interpretation |
|---|---:|---:|---:|---|
| daglar-dragomirov, `50cd6ea` | 33.0607% | 73 | 0 | Rank 1 verified single submission |
| User's `cc37d9c` | 29.9996% | 73 | 0 | Rank 118, strongest user submission found |
| User's current main, `f053892` | 25.5846% | 73 | 0 | Rank 877 |
| Best verified entry separately chosen for each identity | 42.2965% | 73 | 0 in the verified board | Retrospective union, not an executed single policy |
| Best public entry separately chosen for each identity | 60.0951% | 73 | Not used as a win estimate | Public union, not an unseen-seed generalist result |

The leader exceeds the user's best by 3.0610 percentage points. The user's
best historical submission exceeds current main by 4.4150 points. This is why
development starts from `cc37d9c` rather than main. It already contains broader
spell support and useful experiment history.

The documented canonical public panel is 15 games per identity, or 1,095 games,
followed by a separate private panel. A board row's coverage field only proves
that each identity has a contributing aggregate. It does not independently
prove a 15-game denominator in every row. The audit did not obtain private
episode-level trajectories. See the [verification protocol](https://github.com/dunnolab/nethackers/blob/2461075b5b42dcd58da1dc0ebad6f674b50590aa/docs/verification.md).

Top rank across all present identities is a valid target. Historical impact,
recent improvement and breakthrough rankings have different definitions.
One new policy cannot guarantee leadership in every historical accumulation.
We should optimize current generalist and identity performance first, then
report whichever recognition metrics the official service actually awards.

## 2. Public solutions and what can be borrowed

### Current verified leader

The inspected top submission `50cd6ea` routes identities to a large portfolio.
Its dispatcher has 37 overrides and references 24 component copies, with
`a368786` as the default lineage. The repository tree contains about 10,012
files. This audit reviewed the dispatcher and selected active inherited paths,
not every file. Sources and exact revisions are in the
[public solution audit](public-solutions-research.md).

Portfolio reuse is sensible because characters have different starting tools,
skill limits and vulnerabilities. The weakness is selection without independent
evaluation and the cost of maintaining many diverging implementations. The
inspected default still exits the Quest early, optimizes descent, collapses
unknown curse state into uncursed, and contains broad automatic confirmation
handling. Selecting more variants does not supply missing endgame skills.

The strongest public-seed router found, `61fcfcc`, hashes initial observations
and selects a component plus random seed salt for known public starts. Its
own change notes explicitly describe public-seed fitting and do not claim
unseen-seed generalization. This is useful evidence about what is possible on
known instances. It is not the design to use for a reliable new generalist.

### Broader research

| Approach | Useful contribution | Limit for this project |
|---|---|---|
| AutoAscend lineage | Mature symbolic exploration, combat, inventory and task decomposition | Preserve useful components, but audit inherited assumptions and add the missing winning route |
| CodeHack | 78 reusable skills with interruption and primitive-action fallback | Its reported gains concern a different evaluation and remain early-game results |
| Astra's public-server ascension | Persistent memory, checked movement and adaptable tools | One successful third attempt with human session management is not an all-identity repeated-trial bot |
| Antithesis search | Offline search and counterexample generation | Its reported 379/480 stock-RNG successes use branching, rewinds and privileged observations, outside this benchmark's playable-policy contract |
| Learned policies | Fast local decisions and useful learned representations | Published numbers use different seeds and budgets and do not demonstrate a complete ascender here |

Primary sources: [CodeHack project](https://bartekcupial.github.io/abstraction-ladder/),
[CodeHack code](https://github.com/BartekCupial/codehack),
[Astra account](https://kenforthewin.github.io/blog/posts/llm-nethack-ascension/),
[Astra harness](https://github.com/kenforthewin/nethack_astra),
[Antithesis account](https://antithesis.com/blog/2026/nethack/),
[fast-nle](https://github.com/FinlaySanders/fast-nle),
[AutoAscend research](https://papers.nips.cc/paper_files/paper/2023/file/764ba7236fb63743014fafbd87dd4f0e-Paper-Conference.pdf).

The proposed design combines mature symbolic skills with verified outcomes and
a planner for the winning route. Learning and offline search can improve
specific decisions after they have stable interfaces and reliable data. A live
LLM should not be a required dependency of this benchmark submission because
runtime network access is unavailable.

## 3. Complete action interface and incomplete rule coverage

The pinned NLE action table has 121 indices, 118 distinct keycodes and 85
`Command` members. An input is an index into that tuple. It is not an ASCII
value. The same key can mean movement, an inventory choice, a menu answer or a
character in a wish, depending on the current prompt. Source:
[NLE actions](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/nethack/actions.py).

| Action family | Required capabilities |
|---|---|
| Movement and transitions | Eight directions, longer movement, stairs, wait, jump, travel, riding and teleport-related decisions |
| Terrain | Doors, locks, searching, traps, digging, boulders and terrain-dependent routes |
| Combat | Melee, throwing, firing, zapping, casting, special form abilities and weapon changes |
| Inventory and equipment | Pickup, drop, counts, loot, tip, containers, wield, wear, remove and quiver |
| Consumables and tools | Eat, drink, read, apply, dip, rub, engrave, invoke and wipe |
| Religion and character | Prayer, sacrifice, conversation, skill advancement and final offering |
| Commerce | Payment, ownership, shop-specific prompts and services |
| Information and interface | Look, inspect, discoveries, spells, status, text, menus, pagination and cancellation |

The complete mapping is in [actions.md](../knowledge/actions.md). The extractor
reads the pinned Python source as an abstract syntax tree. It does not execute
the downloaded source. A source blob mismatch is rejected.

The 22 rule domains cover protocol, memory, time, movement, combat, engraving,
equipment, containers, identification, food, statuses, religion, shops, pets,
magic, branches, Quest, midgame, Gehennom, Invocation, Amulet return and planes.
Every requirement records source files and a test obligation. Identification,
shops, pets and midgame planning remain module inventories requiring deeper
audit. Several combat and item domains have partial review. A catalogue entry
must never be read as a claim that its rule is already enforced.

### Rules with the largest consequences for the design

- **Unknown remains unknown.** Hidden prayer timers, curse state and unidentified
  objects require explicit beliefs. An optimistic default can turn a safe-looking
  plan into an irreversible mistake.
- **Menus are part of the state.** Validate the actual inventory or direction
  prompt before sending a parameter. Re-resolve item letters after each new
  observation and drain message pages before assuming the action finished.
- **Time is measured in world turns.** A dozen menu inputs may cost one turn.
  Removing armor or opening a bag can create a lethal delay. Budget both input
  steps and world turns.
- **A level is a branch plus a level number.** Portals and one-way transitions
  need explicit edges. A reverse path cannot be inferred from arrival alone.
- **Prayer and Elbereth have restrictions.** Neither is a universal emergency
  shield. Region, species, senses, alignment and the current action matter.
- **Cures are condition-specific.** Full HP does not prevent fatal sickness.
  A known potion can still be an unsuitable cure because of curse state or
  bottle occupancy. A bagged item is not immediately accessible.
- **Winning has dependencies.** Entering the Quest is not completing it. A
  conventional route needs the Bell, Candelabrum, Book, Invocation, Amulet,
  return path and plane objectives with observed completion of each.

Source-specific details are linked next to the requirements in
[rules.json](../knowledge/rules.json) and explained in
[the rules report](../knowledge/research_report.md). The installed native
engine reports 3.6.7. The official arena image was not run in this environment,
so that compiled version remains a verification gate.

## 4. Critical flaws found and their scope

This is an inventory of findings from the inspected paths. It is not a claim
that every bug in either large repository has been found. The detailed audits
retain exact file references and distinguish main `f053892` from `cc37d9c`.

| Area | Finding and consequence | Status in this branch |
|---|---|---|
| Objective | Depth and experience rewards can be pursued without acquiring victory prerequisites | Ascension dependency model added, executor integration remains |
| Quest | Audited paths leave the Quest after its entrance reward instead of obtaining the Bell | Open, first strategic implementation priority |
| Endgame | No complete Invocation-to-Sanctum-to-Amulet-to-planes controller in inherited bot | Invocation leaf implemented and tested, remainder open |
| Plane modeling | Placeholder branch handling cannot support an actual plane campaign | Directed graph foundation added, plane observers and skills missing |
| Graph | Stairs assumptions and incomplete portal discovery can lose valid routes | Directed transitions tested, legacy graph migration open |
| Branch bounds | Main has brittle exact Mines-depth logic | Documented in main audit, review each active base before porting |
| Knowledge | Legacy UNKNOWN curse state becomes UNCURSED | New core and cure selection preserve unknown, legacy migration open |
| Prompt handling | Broad yes/no replies and queued keys can target the wrong interaction | New bounded transactions added, global migration open |
| Cursor | Unsigned row subtraction can wrap 0 to 255 | Fixed in six vendored engines |
| Sickness | Fatal sickness may need treatment at full HP | Fixed for known immediately carried eligible potions in six engines |
| Potion context | Fountain, sink or water prompts can consume an inventory letter incorrectly | Guarded cure transaction, unknown prompts cancel |
| Repeated refusal | A no-turn refused cure can repeat indefinitely | Same-turn failed-attempt suppression added |
| Petrification | Main engine may rely on prayer in Gehennom | Region guard fixed in `nhbot` |
| Cure access | Main engine can pass a bag-contained corpse to direct-only eating | Direct inventory guard fixed in `nhbot` |
| Damage model | Incomplete special attacks, resistance, speed and passive effects make HP thresholds unreliable | Open tactical model work |
| Ranged combat | Fixed range assumptions and coarse target checks miss item-specific behavior | Open, preserve previous bounce and friendly-fire fixes |
| Spell coverage | Current main's default spell parser is limited | Stronger `cc37d9c` already supports multiple spellcasting roles |
| Skill choice | First available enhancement may waste scarce skill slots | Open role-aware advancement policy |
| Monk equipment | Blanket equipment exclusions can reject rational survival tradeoffs | Open role-aware comparison |
| Resource management | Disabled bag filling and food-focused shopping miss capability acquisition | Open, use capability deficits rather than generic loot value |
| Castle wishes | Existing depth-oriented use may spend powerful resources without completing a winning kit | Open wish planner with verified item outcomes |
| Recovery | Some inherited restart paths discard most world knowledge | Open checkpoint and observer reconstruction work |
| Determinism | Clock-driven policy variation undermines paired replay | Runtime provenance added, remaining policies need isolation |
| Duplication | Multiple copied engines let fixes drift | Shared cure/protocol core added, gradual consolidation open |
| Old evaluation | Error handling, reused output tags and intersection comparisons can conceal invalid comparisons | New strict evaluator added, old helper limitations documented |
| Selection | Public start memorization and repeated private-board tuning weaken generalization evidence | Disjoint local train, validation and fresh test protocol added |

The old repository also contains valuable fixes and negative experiments.
`cc37d9c` supports broader spells, lizard and acid-blob cures, and paired
historical evaluations. Those strengths are retained. Findings limited to
`f053892` must not be generalized to every historical version.

## 5. Architecture for the next policy

### Public observations become explicit beliefs

The observation adapter should produce a persistent state with current prompt,
world turn, branch and coordinates, identified and unidentified inventory,
equipment, visible threats, remembered terrain and objective evidence. Facts
carry their observation revision and supporting evidence. When an item is
lost, cursed or consumed, dependent capabilities must be invalidated.

Beliefs are true, false or unknown. Safety decisions may require a confirmed
fact or a conservative bound. The initial implementation supplies this
distinction and protects snapshots from mutation. It does not yet implement
the complete observer for every game event.

### Skills are interruptible contracts

Each skill has preconditions, an executor, expected prompts, input and turn
budgets, retry limits, and observable effects. An executor returning normally
does not prove success. A later observation must satisfy its effects. Unknown
prompts or changed prerequisites cancel or return control to the planner.

The Invocation example traces the mechanism. At a publicly observed vibrating
square, check all three artifacts and seven candles. Light the Candelabrum,
verify its state, ring a charged noncursed Bell, then read the Book within the
valid turn window. Check prerequisites again when selecting each item. Drain
More prompts before accepting the exact stairwell message as completion. The
fixture then independently checks the resulting stairs with LOOK and the public
map. It found that the apparent success text appears before staircase creation
completes, which is why message recognition before draining the interaction was
insufficient.

### A strategic planner selects capabilities and routes

The planner works backward from actual ascension. It asks which observable
prerequisite is missing, which skill can obtain it, whether that skill has an
executor, and whether resources and risk permit the attempt. Preparation goals
such as reflection or magic resistance are explicit recommendations, separate
from logically required victory objects.

The provided dependency catalogue describes a conventional route. It does not
claim that every unusual winning strategy follows that exact order. Equipment
choices, optional branches and recovery paths should remain alternatives.
No executor is silently assumed to exist.

### Local tactics optimize survival through the next decision

The next combat layer should compare a short sequence of legal actions through
the time when control can return. It should account for enemy speed, special
attacks, line of fire, armor-change delay, potion access, escape destinations and
remaining consumables. Unknown cases need conservative handling and targeted
engine fixtures. Simple expected-damage totals are insufficient for fatal
statuses and irreversible resource use.

Learned value estimates can rank otherwise legal options. They must not claim
a safety guarantee. The planner's optional risk-budget API only accepts supplied
bounds. Those bounds still need calibration and transfer tests. Its arithmetic
does not magically make a gameplay risk estimate trustworthy.

### Resource planning should buy missing capabilities

Wishes, shops, identification, blessing and equipment changes should be scored
by the next dependency they unlock. A plan for Castle treasure should consider
the existing character, reflection, magic resistance, mobility, escape and
artifact preparation. Wish text must pass the same prompt and result checks as
other transactions. Emergency cures must remain accessible outside bags when
their deadline is shorter than the access sequence.

### Offline search should generate tests and training data

Privileged fixture setup and rewinds are useful during development. They can
place the bot at a rare failure, search for an admissible continuation and
produce regression tests. The evaluated policy must then act from public
observations with no rewind. Keep fixture-only instrumentation out of its
runtime interface and record that separation in every generated result.

## 6. Development sequence and promotion gates

| Stage | Implementation | Gate before promotion |
|---|---|---|
| 0. Reliable foundation | Pinned runtime, strict evaluator, action table, safe cursor and cure fixes, skill contracts | Complete tests and paired development smoke with no hidden failures |
| 1. Quest and Bell | Branch portal observer, admission evidence, leader conversation, role-specific route and nemesis handling, Bell recovery | Complete seeded Quest fixtures across all 13 roles, then ordinary full games with verified Bell possession |
| 2. Capability preparation | Preserve and extend Castle route, wishing transaction, identification, blessing, equipment and escape planning | Each chosen wish produces the observed requested capability, held-out survival improves without spending all emergency resources |
| 3. Ritual acquisition | Vlad and Candelabrum, candles, Wizard and Book, vibrating-square search | Legal acquisition and return paths in unseen full games, all artifact conditions publicly verified |
| 4. Invocation integration | Connect the tested leaf to the observer and planner, add interruptions and recovery | End-to-end legal ritual from acquired artifacts, no wizard setup |
| 5. Sanctum and return | Sanctum entry, Amulet identification and pickup, Wizard pressure, ascent and transition handling | Observed Amulet acquisition and Earth entry in ordinary runs |
| 6. Planes and ascension | Earth, Air, Fire, Water, Astral navigation, portal detection and aligned altar offering | Multiple autonomous full-game ascensions from fresh starts with actual terminal victory evidence |
| 7. Generalization | Role-specific configuration and carefully selected specialists | Complete 73-identity fresh panels, no missing or filtered failures, separate overall and identity intervals |
| 8. Leadership and human comparison | Frozen official submission and a protocol-matched human comparison | Verified current ranks and a documented matching human metric, not extrapolation from development fixtures |

First full-game ascensions can be developed with a suitable Valkyrie baseline,
but those runs are a diagnostic subset. They are not a claim about the 73-way
objective. Broaden to every legal identity before selecting a generalist.
The immediately next implementation is Quest admission, portal handling and
Bell acquisition, because the current policy deliberately abandons that
mandatory conventional dependency.

Each stage should produce minimal engine scenarios, realistic interrupted
scenarios, full-game attempts and a replayable failure set. Promote a change
only when its intended behavior is verified and its held-out comparison is
complete. Report the prior setup, reused baseline results, new runs, limits and
all changes in selection or stopping.

## 7. Evaluation that can support a leadership claim

### Separate development, selection and final measurement

Use independent dungeon namespaces for training, validation and a fresh final
test. Reusing a public trajectory number with the same namespace is the same
dungeon, even if the output filename changes. The supplied API chooses role
routes on training data, checks the frozen routes on validation, and then uses
a fresh final test. Freeze the actual combined dispatcher and run it on that grid. A
retrospective union of different programs' results is only a diagnostic bound.

Each run records the source digest, harness commit, environment image or binary
hash, NLE and game versions, action-table hash, dependency lock, seed namespace,
identity list, trajectory list, budgets and concurrency. The declaration is
written before execution. The runner refuses output overwrite and rejects a
runtime source change during evaluation.

### Count all required episodes

For identity i, progression is the arithmetic mean of its required episode
scores. Overall progression is the equal-weight mean of identity means.
Ascension uses the same denominators with a terminal-win indicator. All
comparisons use the complete Cartesian identity-by-dungeon panel.

Official bot-error categories receive zero. Infrastructure failures remain
visible and block a valid comparison. They are not discarded. A trajectory
timeout is handled according to the recorded harness outcome rather than
being silently relabeled. Missing, duplicate, extra and nonfinite rows are
rejected.

The evaluator supplies paired dungeon-cluster bootstrap intervals because
identities can share the same dungeon index. It also provides conservative
simultaneous bounds for progression and ascension across identities. These
are evidence tools, not automatic declarations of rank. With very small
samples, intervals can be uninformative. Adaptive leaderboard tuning requires
a fresh untouched test before a generalization claim.

### Budget experiments before running them

One complete 15-dungeon panel costs 1,095 episodes per policy. A paired baseline
and candidate costs 2,190. Three independent panels of that size cost 6,570
episodes for a paired experiment if both policies are run on all three. Reuse
a baseline only when its source, runtime, budgets and namespace exactly match.
Estimate wall time from measured episode duration and actual parallelism.
Do not infer a compute budget from a short menu fixture.

## 8. What is implemented and what is still unproved

The survival fixes are connected to the inherited runtime. The new planner and
Invocation skill are validated foundations with an explicit missing-executor
boundary. Complete tests and native integration results are recorded in
[validation.md](validation.md). Native runs are not official linux/amd64
container results, even when they use the same dependency lock.

Lean is not needed for the current bottleneck. After the action and belief
interfaces stabilize, small proofs could cover action-index bounds, prompt
state transitions, resource nonnegativity, dependency acyclicity and conservative
risk-budget arithmetic. Such proofs would be conditional on the model and
parser matching the engine. They would not prove that the NetHack policy wins.
For now, source-derived contracts and real-engine counterexamples provide more
direct engineering value.

The route to a substantial improvement is a testable hypothesis: retain the
existing early-game competence, reduce avoidable irreversible mistakes, and
implement the omitted winning dependencies. The present evidence supports the
component fixes and the next development steps. It does not yet quantify their
effect on full-game progression or ascension rate.
