# Raw-clock repeatability audit

Updated 2026-12-02.

The pinned local NetHack runtime has a game input that the RNG seeds and
`fix_moon_phase=True` do not control. `src/u_init.c` assigns `ubirthday` from
C `time()`. Other rules use that birthday when generating ant holes and
shopkeepers. The complete compact evidence is in
[clock_repeatability.json](evidence/clock_repeatability.json).

## Observed result

The unchanged `c3352dd` policy played `arc-dwa-law-fem`, trajectory 0 in
`ascension-foundation-development-v2`. We hashed every public observation
array, including its name, dtype, shape, and bytes, and recorded every
chosen action. Action timing and diagnostic annotations were excluded
from equality comparisons.

| C time epoch | Execution | Steps | Turns | Death | First difference from the first row |
|---|---|---:|---:|---|---|
| 1700000000 | Direct | 7,642 | 5,059 | Black dragon | Reference |
| 1700000000 | Version probe, then fork worker | 7,642 | 5,059 | Black dragon | None across all 7,643 records |
| 1700000001 | Direct | 7,642 | 5,059 | Black dragon | None across all 7,643 records |
| 1700000771 | Direct | 7,642 | 5,059 | Black dragon | None across all 7,643 records |
| 1699999999 | Direct | 7,686 | 5,062 | Minotaur | Public map at step 7,382, turn 4,967, dungeon level 16 |
| 1700001542 | Direct | 7,623 | 5,053 | Minotaur | Public map at step 7,478, turn 5,033, dungeon level 27 |

All six terminal xlogs confirmed the requested birthday. Every logged
run had zero adapter hang or restart events. Each reached the same
progression value, 0.6465049415992812. This was a repeatability diagnosis,
not an experiment estimating a progression improvement.

In both changed runs, all prior public inputs and actions matched. At
the first changed frame, the map arrays changed while the status,
inventory, message, prompts, and chosen next action still matched. The
environment therefore changed before the policy chose a different
action.

The source contains two relevant mechanisms. `antholemon()` uses
`ubirthday % 3`. Shop naming uses
`(ubirthday // 257) % 13 - (ubirthday // 257) % 5`, and its branches can
consume different numbers of RNG draws during level generation. The
1699999999 intervention changes the first value while preserving the
shop offset. The 1700001542 intervention preserves the first value while
changing the shop offset. The observed divergences are consistent with
these mechanisms. We did not instrument individual C branches or infer
unseen monsters from the public map.

## Reproduce the comparison

Use the pinned Python/NLE environment and a frozen checkout of `c3352dd`.
Choose new output directories, because the runner refuses to overwrite a
trace. The launcher compiles and preloads the supplied C-time shim. Its
manifest records the source and binary hashes. It does not intercept
Python realtime or monotonic timeout clocks.

```bash
export PYTHONHASHSEED=0

python tools/with_frozen_time.py --epoch 1700000000 --build-dir /tmp/nethacker-clock -- \
  python tools/trace_native.py --solution /path/to/c3352dd-snapshot \
  --character arc-dwa-law-fem --evaluation-id ascension-foundation-development-v2 \
  --out /tmp/clock-direct --adapter-logs

python tools/with_frozen_time.py --epoch 1700000000 --build-dir /tmp/nethacker-clock -- \
  python tools/trace_native.py --solution /path/to/c3352dd-snapshot \
  --character arc-dwa-law-fem --evaluation-id ascension-foundation-development-v2 \
  --out /tmp/clock-fork --adapter-logs --warmup-version --fork-worker \
  --compare /tmp/clock-direct/actions.jsonl

python tools/with_frozen_time.py --epoch 1699999999 --build-dir /tmp/nethacker-clock -- \
  python tools/trace_native.py --solution /path/to/c3352dd-snapshot \
  --character arc-dwa-law-fem --evaluation-id ascension-foundation-development-v2 \
  --out /tmp/clock-changed --adapter-logs \
  --compare /tmp/clock-direct/actions.jsonl
```

Each directory contains `metadata.json`, `actions.jsonl`, `result.json`,
and the requested adapter logs. `result.json` includes the first changed
public component or action. Its terminal `xlog_starttime` is read by the
trusted diagnostic runner before NLE deletes the temporary game directory.
It is never supplied to the policy as a privileged observation.

## Scope and limits

The historical baseline and cap panels did not record their birthdays.
Their individual row differences cannot be attributed retrospectively to
this defect or to the cap. Those panels remain exploratory evidence.

The controlled tests cover one identity on one dungeon seed. They prove
that the raw-clock dependency can change this pinned local game despite
equal RNG seeds. They do not prove that every source of nondeterminism has
been removed. Comparing policies requires a complete declared panel under
the same clock protocol. A fixed-clock native run changes the evaluation
protocol and is not an official leaderboard result.

The raw observation traces remain local diagnostic outputs. The compact
committed evidence contains the action/input chain digests, first-change
records, source pins, terminal results, and intervention provenance.
