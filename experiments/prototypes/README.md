# Experimental temporary stash

This prototype addresses the observed lycanthropy and starvation failure in
`docs/evidence/lycanthropy_starvation_diagnostic.json`. It is not imported by the
candidate runtime. It has no score result and is not promoted for evaluation.

## Decision and evidence contract

`TemporaryStash.advance(StashObservation)` takes public observations and returns
one proposed key or an evidence request. A caller must establish the current
were or natural form, complete inventory descriptions, known ownership, a safe
non-shop floor, visible threats, current modal state, and observation revisions.
Missing evidence defers action. The prototype does not infer a future return to
human form or invent floor information.

In a known were form with encumbrance 4 or 5, it requests a fresh ordinary floor
inspection and drops at most one known safe unworn item. The small exact-name
allowlist excludes unique and ritual items, named items, all food and cures,
containers, unknown BUC, cursed items, equipped items, and ambiguous descriptions.
It preserves the last verified noncursed digging tool. The absence of food does
not disable unloading. Candidate ranking uses public base item weights, not a
private inventory weight or carrying capacity.

The drop transaction sends `d`, resolves a current inventory letter only at the
observed drop prompt, and waits for a later inventory decrease. It credits relief
only when encumbrance also falls in the same were form at the same square after
the command finishes. An inventory decrease without a lower encumbrance bucket
still creates a recoverable record. Unexpected prompts, threats, missing
knowledge, and transaction limits stop the transaction.

After observed rehumanization, recovery requires the exact recorded dungeon,
level and coordinates, fresh floor evidence, a matching item above its original
floor count, and a current carried-inventory deficit relative to the stored
pre-drop count. A failed drop cannot justify picking up an unrelated matching
floor item. The single-item pickup path verifies a fresh inventory increase.
The menu path selects one observed entry, confirms only its observed selection,
and rejects an unexpected lifting question or duplicate confirmation.

The ledger stores item signatures, location, original inventory and floor
counts, observed inventory loss, credited relief, and recovery status. A
checkpoint preserves absolute budgets and uncertain records. It never restores
an outstanding key or stale observation revision. Malformed record fields fail
closed. Fresh floor and inventory evidence must reconcile an interrupted drop
before recovery can start.

Default limits are four drop attempts in 20 world turns, four recovery attempts
in 20 world turns, eight keys or four turns per transaction, and a 2,000-turn
stash lifetime. Every attempt is counted before its first key.

## Verification

The focused suite contains 19 observation and state-machine tests plus one
opt-in real NLE fixture. Run all 20 in the pinned NLE environment:

```bash
NETHACKER_TEST_STASH_NLE=1 python -m unittest discover -s experiments/prototypes/tests -v
```

The prepared fixture uses declared wizard setup. It raises experience for
survival, creates a hostile wererat, and observes an actual bite and the fever
message. It clears unrelated monsters, wishes for identified gear, and forces
the transformation timing. The normal prototype then drops one plate mail using
ordinary keys, observes encumbrance change from 5 to 0, and preserves a lembas
wafer and a sprig of wolfsbane. After the prepared rehumanization, ordinary `:`
provides fresh floor evidence and `,` recovers the plate at the recorded square.

`stash_nle_evidence.json` records the resulting public trace, source hashes,
engine revision, preparation, seeds and scope. Regenerate it with:

```bash
python experiments/prototypes/temporary_stash_nle.py --wizard-fixture --out experiments/prototypes/stash_nle_evidence.json
```

These are separate prototype tests and are excluded from the main candidate
test count. The fixture verifies the prepared mechanic, not naturally acquired
resources, infection handling, or a progression gain. It does not use a fixed
raw clock and makes no seed-repeatability claim.

## Remaining work before integration

Return navigation, food search, encounter handling and live pickup-menu parsing
are outside this prototype. Ambiguous, stale, destroyed, externally recovered,
or inaccessible stash records defer without claiming completion. The item
allowlist is intentionally narrow. Longer prepared cases should test menu
interruption and form changes, followed by development episodes with measured
survival and full matched panels before any promotion.
