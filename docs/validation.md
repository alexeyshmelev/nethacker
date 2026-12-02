# Validation and reproduction

Updated 2 December 2026, Europe/Moscow.

The sections below preserve the original foundation validation. The
[current development report](progression-development-2026-12-02.md) records
the expanded Quest, identity, restart and full-panel experiments. The earlier
103-check count and eight-episode smoke are historical, not the current test total.

## Result

All **103 checks passed**. This total comprises 100 unit or catalogue tests and
three real-engine test methods covering five scenarios. The latter are four
sickness-cure scenarios and one Invocation scenario.

The candidate and historical `cc37d9c` baseline also completed the same eight
native smoke episodes without bot errors. Both had mean progression
`0.04328961121250711`, or **4.328961%**, under a 6,000-input-step cap per episode.
Their paired delta was zero. These short runs do not estimate full-game strength
and are not comparable with the published 29.999625% full-evaluation result.

| Area | Checks | Result |
|---|---:|---|
| Public observations and transactions | 13 | Passed |
| Invocation logic | 10 | Passed |
| Strategic planning and directed graph | 23 | Passed |
| Evaluation and portfolio provenance | 26 | Passed |
| Cure selection and inherited-engine integration | 22 | Passed |
| Action extractor and knowledge consistency | 6 | Passed |
| Actual NLE Invocation | 1 method, 1 scenario | Passed |
| Actual NLE cures | 2 methods, 4 scenarios | Passed |

The two test commands reported 97 and 6 passing tests, respectively. Opt-in
engine scenarios were enabled. None of the 103 checks was skipped.

## The paired smoke panel

The [panel declaration](../experiments/panels/four-engine-smoke-v1.json) was fixed
before evaluating the candidate. It includes two development dungeons for each of four identities: female
lawful dwarf Valkyrie, female neutral gnome Healer, female neutral human Healer
and female lawful human Samurai. The policies run separately through the
upstream native process interface. These identities were intended to exercise
four engines. The later startup audit found that missing welcome text can
route Healers to the main engine, so these older score records do not establish
which specialist actually executed. The new 73-identity startup fixture checks
exact identity and selected engine explicitly.

| Setting or result | Baseline | Candidate |
|---|---:|---:|
| Episodes | 8 | 8 |
| Identities | 4 | 4 |
| Distinct dungeon indices | 2 | 2 |
| Input cap per episode | 6,000 | 6,000 |
| Total input steps | 41,931 | 41,931 |
| Total world turns | 34,386 | 34,386 |
| Mean progression | 4.328961% | 4.328961% |
| Ascensions | 0 | 0 |
| Bot errors, bot timeouts, invalid actions | 0 | 0 |

All eight matched episode rows agree on progress, step count, turn count,
completion status and ascension indicator. The record status `completed` means
the evaluator returned an episode result. It does not mean the game was won.
Some runs reached the imposed input cap. Two dungeons are insufficient for a
population noninferiority or leadership claim. The evaluator's simultaneous
bounds correctly do not certify noninferiority from this small sample.

Evidence:

- [Baseline results](../experiments/best-baseline-smoke.json) and [pre-run declaration](../experiments/best-baseline-smoke.declared.json)
- [Candidate results](../experiments/candidate-smoke.json) and [pre-run declaration](../experiments/candidate-smoke.declared.json)
- [Paired comparison](../experiments/paired-smoke-comparison.json)
- [Machine-readable validation summary](../experiments/validation-summary.json)

## Runtime provenance

The native environment uses the exact lock of NetHackers commit
`2461075b5b42dcd58da1dc0ebad6f674b50590aa`, with Python 3.11.18 and NLE 1.3.0.
The actual game's VERSION command reports NetHack 3.6.7. The declaration records
key dependency versions, the lock hash, native shared-library hashes, action table,
platform, limits and concurrency. Both panels have runtime fingerprint
`a8e8429fc0e981e7a1706e5ae28918de71ffce6e7b7bb22dba8cf50cc69b18f1`.

The baseline runtime source digest is
`19717e8b1df0a47029518d977540eb0d4f279c91029a1012f2fe2f62ee9f2ead`.
The candidate digest is
`fabb456e92afe8240778da28ec89a4c003c0512c154eb120208309078f459da0`.

The source digest covers Python and JSON runtime files. Tools, tests, experiment
outputs, evaluation code and documentation are excluded by the runner. Runtime
source is checked again after the run to reject mid-run mutation.

Docker and Podman were unavailable in this workspace. Consequently these are
explicitly **native development diagnostics**, not official pinned-container
leaderboard evidence. Matching a Python dependency lock does not by itself
establish identical behavior to an official arena image.

## Real-engine scenario evidence

### Invocation

The [recorded trace](../knowledge/ritual_scenario_result.json) shows the normal
controller issuing 14 legal action keys and advancing from world turn 3 to 7.
It lights the seven candles, rings the charged Bell and reads the Book within
the source-defined ritual window. It acknowledges every More prompt before
completing. The fixture then confirms the resulting stairwell through ordinary
LOOK and the exposed `>` in the public map.

Wizard mode arranges the initial artifacts and location. The controller then
receives only the permitted public observations and issues ordinary actions.
The fixture disables implicit uncursed display suppression so curse status is
explicit. The test demonstrates one successful prepared ritual in this fixture,
not acquisition of the artifacts, full-route integration or an ascension. Production use still needs
persistent item knowledge or explicit display configuration and fresh evidence
for every episode.

### Sickness at full HP

The [cure evidence](evidence/cures_nle.json) verifies blessed healing, uncursed
extra healing and uncursed full healing against terminal illness at full HP.
A fourth scenario verifies food poisoning. Each cure consumes one world turn
and clears the observed condition.

Wizard mode creates the sickness and potion prerequisites. The production cure
helper then uses public observations and ordinary commands. These scenarios
demonstrate a narrow game mechanic and its integration. They do not estimate
how often the condition occurs or how much the fix changes full-game survival.

## Reproduce

Obtain the pinned harness and its development dependencies. With `uv` installed,
create a dedicated environment using its unchanged lock.

```bash
git clone https://github.com/dunnolab/nethackers.git ../nethackers-harness
git -C ../nethackers-harness checkout 2461075b5b42dcd58da1dc0ebad6f674b50590aa
cd ../nethackers-harness
UV_PROJECT_ENVIRONMENT=../nethack-pinned-venv uv sync --frozen --extra nle --extra autoascend --no-dev --python 3.11
cd ../nethacker
```

From this repository's root, run the checks. Adjust the relative Python path
if the environment lives elsewhere.

```bash
PYTHONHASHSEED=0 NETHACKER_TEST_NLE=1 NETHACKER_RUN_NLE_SCENARIOS=1 ../nethack-pinned-venv/bin/python -m unittest discover -s tests -v
../nethack-pinned-venv/bin/python -m unittest discover -s knowledge -v
```

To create a new diagnostic run, use a frozen checkout as `--solution` and a
fresh output filename. Never overwrite an earlier declaration or change the
candidate while it is running.

```bash
PYTHONHASHSEED=0 ../nethack-pinned-venv/bin/python tools/run_native_panel.py --solution /absolute/path/to/frozen-candidate --harness-root /absolute/path/to/nethackers-harness --panel experiments/panels/four-engine-smoke-v1.json --out /absolute/path/to/new-candidate-run.json
../nethack-pinned-venv/bin/python -m evaluation compare experiments/best-baseline-smoke.json /absolute/path/to/new-candidate-run.json --bootstrap-samples 10000
```

Before treating a result as official evidence, run the documented full panel in
the harness's pinned linux/amd64 container and register the exact frozen commit.
The native smoke is deliberately not submitted as an official score.
