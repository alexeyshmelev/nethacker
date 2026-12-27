# Relay 11 by alexeyshmelev

Hunger and melee risk now depend on the upcoming period without control.
The equipment planner prices armor from the relative armor class in the
object table. Movement can use a narrow entrance before a group closes.
The same short and long survival forecasts inform a bounded preemptive
shelter in the middle dungeon. Emergency escape remains higher priority.

A fresh grab can interrupt a Castle crossing. The treasury search reads
the detection map while it is still visible. The homeward planner acts only
on the genuine Amulet with matching inventory evidence. This version still
needs the Quest, invocation, Sanctum and acquisition links. No ascension is
claimed. The following notes describe earlier versions.

# Relay 10 by alexeyshmelev

This controller carries a shared plan through training, equipment acquisition,
descent and emergency escape. Healers use the adaptive XP and medicine budget.
Other roles retain their regular training time before a one-time excursion.
A failed attempt to collect optional loot suspends only that destination.
A healthy hero without a digging tool may follow a nearby Mines entrance and
reverse a mistaken stair once. Combat and retreat interrupt that plan.

At Medusa the controller can cross a short channel. In a maze a confirmed
downward exit may save a digging charge. A verified recharge can supply an
extra controlled level teleport for an under-equipped hero to return to a
visited shallow floor. The Tower search and Candelabrum recovery are partial
endgame capabilities. This version lacks a complete invocation, Sanctum and
Amulet return strategy. It makes no claim of an ascension.

# Relay 7 by alexeyshmelev

Visible attackers share a two-turn physical damage forecast. It informs a first
strike, retreat, melee target selection and early use of a known exit. The
forecasts are heuristics. The training and descent policies share access to
food on a quiet turn, preserving the next prayer for an emergency. On Medusa
the bot checks whether a flood would leave another dig site. A spare controlled
jump after depth 50 can support a bounded search for the Tower. Tower logic
uses observed dungeon transitions and attempts to recover the Candelabrum.
The main engine retains a separate neutral human Wizard opening and policy.

# Relay 6.1 by alexeyshmelev

The training route changes when XP stalls and reserves permit a short trip.
Only a reachable confirmed branch justifies a Mines detour. The dive keeps its
original gates. Immediate food, prayer and emergency protection account for
turns the hero can act. A known speed wand is spent once on a quiet turn.
Passive Castle recognition lets the crossing policy start without waiting for
a digging tool. The controlled polymorph and wishing routes share ring slots.

# Relay 5 by alexeyshmelev

Use the time left before a forced loss of control to decide when to pray.
Rest between early fights while fed and able to react. Skip spells the
character cannot cast, prioritize accessible healing during an attack and
keep a verified shelter when an approaching monster closes. Use quiet turns
to recover missing equipment before the Castle. Retry a refused wand test on
another dry tile only if the first attempt never used the wand and no route
remains. The parent training schedule and role selection remain unchanged.

# Relay v4.1 by alexeyshmelev

Restore the parent training schedule and departure thresholds. The prior 56-game trial lost early survival. Retain the shared equipment and threat policies.

# Relay v4 by alexeyshmelev

Forecast an approaching lethal exchange while there is time to write. Keep one
emergency dose for Tourists and two for Healers. Hold an exit and a way across
water as separate needs. Prioritize untried wands and rings, finish pickups at
the movement limit, and use spare capacity for crossing boots without equipping
them early. Use the same main plan for Knights and elven Rangers.

## Relay v3.1 by alexeyshmelev

Restore the level recheck for empty schedules. Count D2 turns from arrival,
cap time spent looking for stairs, verify the grappling species, and use the
same item checks for a controlled jump even after exhausting the wish wand.
Consider a dry step on Medusa before the regular wet-square plan.

## Relay v3 by alexeyshmelev

Relay 2 lost the focused early survival screen. Relay 3 restores the parent
training floors and normal Mines threshold. A short D2 search requires a healthy,
provisioned, ranged character. Equipment and resource handling is shared by
movement, withdrawal, digging and the wish route. Prior behavior follows.

## Relay v2 by alexeyshmelev

The same inventory evidence drives the wish, crossing, and withdrawal decisions.
The survival controller gives emergency actions priority over optional travel.
It considers recent damage, nearby threats and viable escape items, protects
the last useful charges and backs off from blocked loot while leaving the route
available for travel. The Mines trip starts only with sufficient reserves.
Early hunters avoid confronting groups of peaceful dwarves.

## Relay v1 by alexeyshmelev

Relay builds on Expedition. It moves to the Mines from XL5 onward when
health, prayer, provisions and combat reserves support the trip. It favors
known digging-tool carriers during this window and interrupts a losing
exchange when a usable exit is available. It also checks the item behind a
remembered inventory letter before charging and can use a spare blessed
scroll. When a Quest portal is close and safe, it takes a short path to it.

## Expedition v1 by alexeyshmelev

Built on the generic e5_hed_d7cda1 engine from daglar-dragomirov/nethacker at
97b39e6059bb5fd525095a2f73c7ade3757c39b4. The parent licenses and credits follow.

The new policy combines a Healer HP opening, a timed equipment search for
vulnerable roles, earlier departure with a tool when healthy, protected
crossing and escape resources, and directed teleportation against pursuers.
The main engine uses visible game state. Specialist routing is inherited.
No public seed selection or additional inference service is required.

