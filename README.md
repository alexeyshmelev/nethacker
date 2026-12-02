# nethacker: ascension foundation

A NetHack bot for [NetHackers](https://nethackers.dunnolab.ai/), with a source-pinned
rule catalogue, guarded skill execution and reproducible evaluation tools.

This development branch starts from `cc37d9c58cb322ddca05844331a5d01a02e97db3`,
the strongest historical submission found in this repository on the verified
board snapshot of 2 December 2026. Its published mean progression is 29.9996%.
The contemporary leader is 33.0607%. These percentages are progression, not
ascension rates. This branch has not been officially evaluated and does not
claim an improved leaderboard score or a complete winning policy.

The inspected harness pins NLE 1.3.0. Its release source and our native runtime
report NetHack 3.6.7, although the website describes 3.6.6. Formal comparisons
must record the actual official arena image and game version.

## Engineering target

The accepted target is **60% macro mean progression across all 73 legal
identities**. Each identity contributes equally after averaging its required
episodes. Ascension rate is tracked separately. Reaching this target or first
place has not been established. See the [explicit target](experiments/engineering-target.json).

## Start here

- [Latest development results and next algorithm](docs/progression-development-2026-12-02.md)
- [Design before implementation and bounded use of compute](docs/next-algorithm-plan.md#design-before-implementation-and-bounded-use-of-compute)
- [Research, critical flaws and development roadmap](docs/research-and-roadmap-2026-12-02.md)
- [Exact action catalogue](knowledge/actions.md) and [machine-readable rules](knowledge/rules.json)
- [Prior repository audit](docs/prior-repository-audit.md) and [public solution audit](docs/public-solutions-research.md)
- [Live scoreboard snapshot and provenance](docs/evidence/scoreboard_snapshot.json)
- [Validation and reproduction](docs/validation.md)
- [Strict evaluation API](evaluation/README.md)

## Implemented in this branch

The inherited bot now checks known sickness-curing potions even at full HP,
uses guarded potion prompts, and avoids unsigned cursor underflow in all six
vendored engines. The main engine also avoids relying on prayer in Gehennom
for petrification and does not pass a bag-contained corpse to a direct-only
eating operation.

`nethacker_core/` adds public-observation parsing, explicit unknown curse status,
bounded inventory transactions, a tested Invocation controller, and a strategic
planner that requires observed effects. The Invocation skill has completed the
ritual in a real NLE development fixture. It is **not yet connected to an
end-to-end ascension policy**. A separate public-observation Quest route now runs inside the five inherited
engines that implement DiveLogic. It verifies leader admission through the
ordinary overview, uses observed stairs, retrieves an observed Bell, and
preserves admission history across same-episode worker restarts. Full legal
preparation, nemesis victory, the remaining artifact acquisition, Sanctum,
return and plane objectives still need complete executors.

The dispatcher recovers a missing identity through ordinary attributes before
choosing a specialist. This recovery was tested on all 73 identities and adds
no world turns. Guarded gain-level preparation is connected to all six engines,
and unique Invocation dependencies are protected from routine inventory shedding.

The development evaluator now records raw clock control as well as seeds.
The pinned game uses an unseeded birth timestamp in ant and shop generation.
A separate, explicitly declared local clock-control tool supports repeatable
comparisons. It does not change the submitted bot or the upstream harness, and
its results are not official leaderboard scores.

`knowledge/` covers every permitted action index and records 72 testable rule
requirements across 22 domains. This is a partial rules specification, not a
complete formal model of NetHack. `evaluation/` rejects incomplete paired
panels and mismatched runtimes and keeps ascension separate from progression.

## Inherited architecture

The repository root is the solution: `bot.py` exposes `make_agent()` (the hub's verifier scores the repo root).

- `nhbot/` — the main engine, an AutoAscend descendant forked from daglar-dragomirov/nethacker's `pf_s25p`
  (vkurenkov's "jawfish" s25 line); MIT, see `LICENSE`.
- `pf_hg/`, `pf_hh/`, `pf_pa/`, `pf_v35/`, `pf_v25/` — specialist engines from the same lineage, routed per identity
  in `bot.py` (Healers, Samurai), as in daglar-dragomirov/nethacker@e29eb82 (`pf_pa`, `pf_v25`: no longer routed).
- `roles.py` — per-identity overrides of engine settings.
- `tools/` — evaluation helpers (not used by the bot): `sweep.py` (official `nethackers eval` over identities),
  `devrun.py` (native or in-container runs on held-out seeds with death diagnostics), `devcmp.py` (paired A/B
  comparison), `bands.py`, `summary.py`. They write to a workspace outside the repo (`$NH_WORK`, default: the
  repo's parent directory).

Changes over the parent engines are listed in `CHANGES.md`.
