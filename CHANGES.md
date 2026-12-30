# Corsair29

A Samurai with sufficient health, food and equipment can leave
training at XL5. When a passive monster repeatedly blocks an optional
route during training, spend a limited time exploring other paths.
Leave the regular combat and escape map intact. At Castle, avoid waking
a sleeping minotaur under heavy pressure from other opponents. Preserve
level-changing teleports on levels which forbid ordinary teleportation.
Keep the existing character selection without reading opening layouts.

# Pharos29

Avoid setting up a slow dig in an exposed line of fire. Move once
before the pit opens, or use a reliable escape after being hit during
a dig. Light a suitable lamp in advance of the deep descent or illuminate
a dark maze below Medusa with a known wand. Preserve the island escape,
wards, wish resources and the remaining Breakwater plans.

# Petrel29

Keep Breakwater's early, tactical and Castle rules. On the observed
wet raven island, find a short safe walk to the up stair, then recover
in quiet surroundings and use a remembered opening. If the hero avoids
a known hole on entry, try a deliberate descent. Always replan after
each action, limiting steps, landings and blocked attempts. Higher
priority rescue, endgame and wish handling remain in force.
Re-entry strategy inspired by CleverShovel/nethacker at
d6f14e1d2c21c9b28d912a73608e11e89bc5494f (autoascend/medusa_reentry.py,
STRATEGY.md, MIT, Maciej and Michał Sypetkowski, 2022). Independent implementation.
No opening lookup, seed recognition or forced resignation.

# Breakwater29

Continue Beacon's ordinary character play into the lower dungeon.
At Medusa preserve a second dig site, avoid leaving a blinded character
exposed on a new square and take safe shots at aquatic threats from land.
At the Castle, attempt the drawbridge and observe its response. Use visible
threats and the throne room geometry to seek a way into the Valley if the
normal crossing fails. These are intended actions. The mission still
requires an actual playthrough with the genuine Amulet.

# Beacon29

We retain the upstream ordinary character strategies, with no opening lookup
or seed-specific choices. This release adds a plan to prepare for Medusa,
recognize a Castle landing before digging, leave a dangerous maze, and recover
from attacks while approaching the moat. It tests unidentified wands in quiet
conditions before the crossing and uses observed terrain to protect its route.

Compatible specialists pursue the Quest and ritual artifacts, the Sanctum,
the return trip with the genuine Amulet and an offering at an aligned altar.
This describes intended actions, without a claim of ascension. The MIT license,
upstream notices and lineage are retained below.

# Open29

This is an experimental unranked comparison baseline by alexeyshmelev. It uses
the character specialists and fixed character-specific exploration settings of
[daglar-dragomirov / nethacker](https://github.com/daglar-dragomirov/nethacker/tree/205c8d114862803e2d77351998be8bc0ccbb6f78).
The original MIT license, authorship, nested licenses and upstream change records
are preserved. The underlying engines descend from AutoAscend.

The router uses only the character identity available in ordinary observations,
including NetHack's attributes screen. We removed the original published-start
lookup and all paths that resign unplayed identities. All characters play.
We omitted unused engine copies and upstream tools. This is a new program,
and the upstream program's public and private results do not describe it.
