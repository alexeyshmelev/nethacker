# Relay 11

A deterministic NetHackers entry by alexeyshmelev. The main engine combines
role-specific training, an exposure estimate shared between rest and withdrawal,
a budget for collecting missing supplies while descending, spell and tool use,
and a terrain-aware approach to Medusa and the Castle. The bot keeps a usable
charge for wishing and can abandon an unsafe wait for a second teleport.

The parent is the general E5 engine in daglar-dragomirov/nethacker at
97b39e6059bb5fd525095a2f73c7ade3757c39b4. The inherited s25p8
specialist handles only human neutral Wizards. All other roles use the main plan.
Only observed character and play state determine the route. No seed table.
See nethackers.solution.json for the full lineage and LICENSE files for terms.
CHANGES.md records upstream development. EXPEDITION.md records earlier trials.
