# Honest offline evaluation

This standard-library module analyzes NetHackers episode results. It does not run games or improve the policy by itself. It is the measurement gate for deciding which algorithm changes deserve promotion.

## Invariants

- Declare the complete identity × dungeon panel before running the experiment. Every cell must occur exactly once. Missing, extra and duplicate rows are rejected.
- Match the harness commit, evaluator image, NLE and NetHack versions, platform, Python version and episode limits. Additional runtime metadata is included in the fingerprint, so record CPU/memory constraints and parallelism there as well.
- Identify a dungeon with `(seed_namespace, trajectory_id)`. The namespace must identify the actual seed-derivation configuration, not an arbitrary panel label. For a trusted evaluator it can contain the evaluation ID and a nonsecret seed-secret fingerprint. Never export private seeds or their secret to a bot.
- Use immutable source or artifact IDs for `solution_id`. Different code must have different IDs.
- Keep all bot failures in all denominators. Match the official contract by zeroing only `bot_error`, `bot_timeout` and `invalid_action`. `trajectory_timeout` retains the official credited progress. Infrastructure errors remain visible in summaries and block comparison or selection until the infrastructure and the declared run are repaired.
- Progression and ascension are different metrics. The mean is first calculated within each identity and then equally averaged across identities. All complete panels are balanced, so the macro mean also equals the episode mean, but the explicit identity aggregation records the intended estimand.

The contract comes from `nethackers/contracts/models.py` and `nethackers/arena/trajectory.py` in [dunnolab/nethackers](https://github.com/dunnolab/nethackers). Exact source and runtime versions must be recorded with each run. A local native run is not an official leaderboard result.

## Input

Wrap the official `TrajectoryResult` JSON list in an object with `solution_id` and `panel`. The module consumes the official `character`, `trajectory_id`, `status`, `progress`, and `ascended` keys. Other official fields are accepted. It does not infer a complete panel from the rows it happens to receive.

```json
{
  "solution_id": "replace-with-immutable-code-or-artifact-digest",
  "panel": {
    "name": "predeclared-experiment-001",
    "purpose": "test",
    "seed_namespace": "replace-with-actual-seed-derivation-namespace",
    "identities": ["arc-hum-law-mal", "val-dwa-law-fem"],
    "trajectory_ids": [100, 101],
    "runtime": {
      "harness_commit": "replace-with-full-harness-sha",
      "evaluator_image": "replace-with-image-digest-or-explicit-native-environment-digest",
      "nle_version": "replace-with-actual-version",
      "nethack_version": "replace-with-actual-engine-version",
      "platform": "linux/amd64",
      "python_version": "replace-with-actual-version",
      "max_steps": 1000000,
      "no_progress_timeout": 10000,
      "action_timeout_seconds": 120.0
    }
  },
  "results": []
}
```

The example deliberately has no invented game results and is rejected until all four declared episode rows are supplied. Accepted purposes are `train`, `validation`, `test`, `public`, and `smoke`. Use all 73 identities for an all-identity claim. A smaller declared panel is valid only for its explicitly stated scope.

## Commands

From the repository root:

```bash
python -m evaluation summary baseline.json
python -m evaluation compare baseline.json candidate.json --bootstrap-samples 10000 --random-seed 0
python -m unittest discover -s tests -p test_evaluation.py
```

The comparison direction is candidate minus baseline. Scores and deltas are fractions. Multiply a delta by 100 to express percentage points. The CLI writes JSON to standard output and returns exit code 2 for invalid evidence. Redirect the output to a review artifact if desired.

## Uncertainty and promotion

The paired bootstrap resamples whole dungeons, retaining every identity's baseline/candidate pair together. It does not treat 73 identities on one dungeon as 73 independent dungeon draws. The percentile intervals are exploratory estimates. Degenerate intervals from a small panel do not establish population equality or rank.

Per-identity one-sided lower bounds use Hoeffding's inequality for paired differences in `[-1, 1]`, with a Bonferroni family covering both progression and ascension across all declared identities. For `m` identities and `n` independent dungeons, the lower bound is:

```
max(-1, observed_mean_difference - sqrt(2 * log(2*m/alpha) / n))
```

These bounds are conservative. At 15 dungeons they will usually be inconclusive. A configured noninferiority margin is applied to the bounds, not to the observed averages. Any statistical population interpretation assumes independent sampled dungeons, policies fixed before test observations, truthful provenance, and no tuning on the test data. Repeated candidate comparisons require an additional predeclared multiplicity budget. The module does not claim that labeling a panel `test` proves those assumptions, and it never reports leaderboard rank.

## Honest portfolio selection

```python
from evaluation import select_portfolio, validate_portfolio, test_portfolio, summarize

selection = select_portfolio(training_runs, metric="mean_progress")
selection, validation = validate_portfolio(selection, validation_runs)
final = test_portfolio(selection, fresh_test_runs)
report = summarize(final)
```

Every element of `training_runs`, `validation_runs` and `fresh_test_runs` is a validated `Run`. Candidate runs within a split must cover the same complete panel with the same runtime fingerprint. Training chooses one route per identity. Exact ties use the lexicographically smallest immutable solution ID. The alternative metric is `ascension_rate`.

Validation evaluates the frozen routes without reselection, records the exposed dungeon keys, and requires disjoint dungeons. The test function refuses reuse of training or validation dungeons even if the panel is renamed. Selecting on a test or public panel is rejected. This protection relies on truthful seed namespaces, immutable solution IDs, and a complete experiment ledger. It cannot detect a human who relabels seeds or secretly tunes a policy after observing test results.

Portfolio reports are explicitly marked `offline_portfolio_recombination`. Recombining independent policy scores is useful for selecting routes, but it does not test the actual dispatcher, import behavior, resources or state isolation. Run the resulting portfolio as a single submission on a fresh declared panel before claiming its performance.
