"""Analysis only. This module never imports a bot, NLE, or a seed secret.

Official rows use TrajectoryResult's character/trajectory_id/progress keys.
The caller supplies immutable provenance that official per-episode rows omit.
Only bot-attributable failures are zeroed, matching arena/trajectory.py.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
import hashlib
import json
import math
import random
from statistics import fmean
from typing import Any


class PanelError(ValueError):
    """Evidence cannot support the requested comparison."""


BOT_FAILURES = frozenset({"bot_error", "bot_timeout", "invalid_action"})
STATUSES = BOT_FAILURES | {"completed", "trajectory_timeout", "infrastructure_error"}
RUNTIME_FIELDS = frozenset({
    "harness_commit", "evaluator_image", "nle_version", "nethack_version",
    "platform", "python_version", "max_steps", "no_progress_timeout",
    "action_timeout_seconds",
})
PURPOSES = frozenset({"train", "validation", "test", "public", "smoke"})


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PanelError(f"{name} must be a nonempty string")
    return value


def _integer(value: Any, name: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise PanelError(f"{name} must be an integer >= {minimum}")
    return value


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PanelError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value):
        raise PanelError(f"{name} must be a finite number")
    return value


def _canonical(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as error:
        raise PanelError(f"metadata must contain finite JSON values: {error}") from error


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _validate_runtime_json(value: Any) -> str:
    if not isinstance(value, str):
        raise PanelError("runtime_json must be canonicalizable JSON text")
    try:
        runtime = json.loads(value)
    except (ValueError, TypeError) as error:
        raise PanelError("runtime_json must be valid JSON") from error
    if not isinstance(runtime, dict):
        raise PanelError("runtime must be an object")
    missing = RUNTIME_FIELDS - runtime.keys()
    if missing:
        raise PanelError(f"runtime metadata missing: {sorted(missing)}")
    for key in RUNTIME_FIELDS - {"max_steps", "no_progress_timeout", "action_timeout_seconds"}:
        _text(runtime[key], f"runtime.{key}")
    for key in ("max_steps", "no_progress_timeout"):
        _integer(runtime[key], f"runtime.{key}", 1)
    if _number(runtime["action_timeout_seconds"], "runtime.action_timeout_seconds") <= 0:
        raise PanelError("action_timeout_seconds must be positive")
    return _canonical(runtime)


@dataclass(frozen=True)
class Panel:
    name: str
    purpose: str
    seed_namespace: str
    identities: tuple[str, ...]
    trajectory_ids: tuple[int, ...]
    runtime_json: str

    def __post_init__(self):
        _text(self.name, "panel.name")
        _text(self.seed_namespace, "panel.seed_namespace")
        if not isinstance(self.purpose, str) or self.purpose not in PURPOSES:
            raise PanelError(f"panel.purpose must be one of {sorted(PURPOSES)}")
        if not isinstance(self.identities, (list, tuple)) or not self.identities:
            raise PanelError("panel.identities must be a nonempty list or tuple")
        if not isinstance(self.trajectory_ids, (list, tuple)) or not self.trajectory_ids:
            raise PanelError("panel.trajectory_ids must be a nonempty list or tuple")
        identities = tuple(_text(x, "identity") for x in self.identities)
        seeds = tuple(_integer(x, "trajectory_id") for x in self.trajectory_ids)
        if len(set(identities)) != len(identities) or len(set(seeds)) != len(seeds):
            raise PanelError("duplicate identity or dungeon in the predeclared panel")
        object.__setattr__(self, "identities", tuple(sorted(identities)))
        object.__setattr__(self, "trajectory_ids", tuple(sorted(seeds)))
        object.__setattr__(self, "runtime_json", _validate_runtime_json(self.runtime_json))

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "Panel":
        if not isinstance(value, Mapping):
            raise PanelError("panel must be an object")
        for field in ("name", "purpose", "seed_namespace", "identities", "trajectory_ids", "runtime"):
            if field not in value:
                raise PanelError(f"panel is missing {field}")
        name = _text(value["name"], "panel.name")
        purpose = _text(value["purpose"], "panel.purpose")
        if purpose not in PURPOSES:
            raise PanelError(f"panel.purpose must be one of {sorted(PURPOSES)}")
        namespace = _text(value["seed_namespace"], "panel.seed_namespace")
        raw_ids, raw_seeds = value["identities"], value["trajectory_ids"]
        if not isinstance(raw_ids, (list, tuple)) or not raw_ids:
            raise PanelError("panel.identities must be a nonempty list")
        if not isinstance(raw_seeds, (list, tuple)) or not raw_seeds:
            raise PanelError("panel.trajectory_ids must be a nonempty list")
        identities = tuple(_text(x, "identity") for x in raw_ids)
        seeds = tuple(_integer(x, "trajectory_id") for x in raw_seeds)
        if len(set(identities)) != len(identities) or len(set(seeds)) != len(seeds):
            raise PanelError("duplicate identity or dungeon in the predeclared panel")
        runtime = value["runtime"]
        if not isinstance(runtime, Mapping):
            raise PanelError("runtime must be an object")
        missing = RUNTIME_FIELDS - runtime.keys()
        if missing:
            raise PanelError(f"runtime metadata missing: {sorted(missing)}")
        for key in RUNTIME_FIELDS - {"max_steps", "no_progress_timeout", "action_timeout_seconds"}:
            _text(runtime[key], f"runtime.{key}")
        for key in ("max_steps", "no_progress_timeout"):
            _integer(runtime[key], f"runtime.{key}", 1)
        if _number(runtime["action_timeout_seconds"], "runtime.action_timeout_seconds") <= 0:
            raise PanelError("action_timeout_seconds must be positive")
        return cls(name, purpose, namespace, tuple(sorted(identities)), tuple(sorted(seeds)),
                   _canonical(dict(runtime)))

    @property
    def fingerprint(self) -> str:
        return _digest(self.runtime_json)

    @property
    def dungeon_keys(self) -> frozenset[tuple[str, int]]:
        # A seed is shared across identities. Splits must be disjoint by dungeon,
        # not merely by (identity, dungeon) rows.
        return frozenset((self.seed_namespace, seed) for seed in self.trajectory_ids)

    @property
    def episode_keys(self) -> frozenset[tuple[str, int]]:
        return frozenset((identity, seed) for identity in self.identities for seed in self.trajectory_ids)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "purpose": self.purpose,
                "seed_namespace": self.seed_namespace, "identities": list(self.identities),
                "trajectory_ids": list(self.trajectory_ids), "runtime": json.loads(self.runtime_json)}


@dataclass(frozen=True)
class Episode:
    identity: str
    trajectory_id: int
    status: str
    progress: float
    ascended: bool
    normalized_bot_failure: bool = False

    def __post_init__(self):
        _text(self.identity, "result.character")
        _integer(self.trajectory_id, "result.trajectory_id")
        if not isinstance(self.status, str) or self.status not in STATUSES:
            raise PanelError(f"unknown result status: {self.status!r}")
        progress = _number(self.progress, "result.progress")
        if not 0 <= progress <= 1:
            raise PanelError("progress must lie in [0, 1]")
        if not isinstance(self.ascended, bool) or not isinstance(self.normalized_bot_failure, bool):
            raise PanelError("ascended and normalized_bot_failure must be booleans")
        if self.status in BOT_FAILURES:
            normalized = self.normalized_bot_failure or progress != 0 or self.ascended
            object.__setattr__(self, "progress", 0.0)
            object.__setattr__(self, "ascended", False)
            object.__setattr__(self, "normalized_bot_failure", normalized)
        else:
            if self.normalized_bot_failure:
                raise PanelError("only a bot failure can carry a normalization flag")
            if self.ascended and progress != 1.0:
                raise PanelError("an ascension must have progress 1.0")
            object.__setattr__(self, "progress", progress)

    @property
    def key(self) -> tuple[str, int]:
        return self.identity, self.trajectory_id

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "Episode":
        if not isinstance(value, Mapping):
            raise PanelError("each result must be an object")
        for field in ("character", "trajectory_id", "status", "progress", "ascended"):
            if field not in value:
                raise PanelError(f"result missing {field}")
        identity = _text(value["character"], "result.character")
        trajectory_id = _integer(value["trajectory_id"], "result.trajectory_id")
        status = value["status"]
        if not isinstance(status, str) or status not in STATUSES:
            raise PanelError(f"unknown result status: {status!r}")
        progress = _number(value["progress"], "result.progress")
        if not 0 <= progress <= 1:
            raise PanelError("progress must lie in [0, 1]")
        ascended = value["ascended"]
        if not isinstance(ascended, bool):
            raise PanelError("ascended must be a JSON boolean")
        normalized = status in BOT_FAILURES and (progress != 0 or ascended)
        if status in BOT_FAILURES:
            progress, ascended = 0.0, False
        if ascended and progress != 1.0:
            raise PanelError("an ascension must have progress 1.0")
        return cls(identity, trajectory_id, status, progress, ascended, normalized)

    def to_dict(self) -> dict[str, Any]:
        return {"character": self.identity, "trajectory_id": self.trajectory_id,
                "status": self.status, "progress": self.progress, "ascended": self.ascended}


@dataclass(frozen=True)
class Run:
    solution_id: str
    panel: Panel
    results: tuple[Episode, ...]
    kind: str = "executed"

    def __post_init__(self):
        _text(self.solution_id, "solution_id")
        if not isinstance(self.panel, Panel):
            raise PanelError("run.panel must be a validated Panel")
        if not isinstance(self.results, (tuple, list)) or not all(isinstance(row, Episode) for row in self.results):
            raise PanelError("run.results must contain validated Episode objects")
        keys = [row.key for row in self.results]
        duplicates = [key for key, n in Counter(keys).items() if n > 1]
        if duplicates:
            raise PanelError(f"duplicate episode keys: {duplicates[:5]}")
        missing, extra = self.panel.episode_keys - set(keys), set(keys) - self.panel.episode_keys
        if missing or extra:
            raise PanelError(f"panel incomplete or changed: {len(missing)} missing, {len(extra)} extra")
        if self.kind not in {"executed", "offline_portfolio_recombination"}:
            raise PanelError("unknown run kind")
        object.__setattr__(self, "results", tuple(sorted(self.results, key=lambda row: row.key)))

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "Run":
        if not isinstance(value, Mapping):
            raise PanelError("run export must be an object with panel, solution_id and results")
        try:
            solution = _text(value["solution_id"], "solution_id")
            panel = Panel.from_dict(value["panel"])
            raw_results = value["results"]
        except KeyError as error:
            raise PanelError(f"run export missing {error.args[0]}") from error
        if not isinstance(raw_results, (list, tuple)):
            raise PanelError("results must be a list of official TrajectoryResult rows")
        rows = tuple(Episode.from_dict(row) for row in raw_results)
        keys = [row.key for row in rows]
        duplicate = [key for key, n in Counter(keys).items() if n > 1]
        if duplicate:
            raise PanelError(f"duplicate episode keys: {duplicate[:5]}")
        missing, extra = panel.episode_keys - set(keys), set(keys) - panel.episode_keys
        if missing or extra:
            raise PanelError(f"panel incomplete or changed: {len(missing)} missing, {len(extra)} extra; "
                             f"missing examples={sorted(missing)[:5]}, extra examples={sorted(extra)[:5]}")
        kind = value.get("kind", "executed")
        if kind not in {"executed", "offline_portfolio_recombination"}:
            raise PanelError("unknown run kind")
        return cls(solution, panel, tuple(sorted(rows, key=lambda x: x.key)), kind)

    def to_dict(self) -> dict[str, Any]:
        return {"solution_id": self.solution_id, "panel": self.panel.to_dict(), "kind": self.kind,
                "results": [row.to_dict() for row in self.results]}

    def by_key(self) -> dict[tuple[str, int], Episode]:
        return {row.key: row for row in self.results}


def _usable(run: Run) -> None:
    # Never remove infrastructure failures to obtain a nicer mean. An intact
    # replacement execution of the declared panel is needed for promotion.
    if any(row.status == "infrastructure_error" for row in run.results):
        raise PanelError("infrastructure_error present: repair infrastructure and rerun the declared panel; "
                         "do not drop failed rows or select successful retries")


def _same_panel(left: Run, right: Run) -> None:
    a, b = left.panel, right.panel
    if a.runtime_json != b.runtime_json:
        raise PanelError("runtime fingerprint mismatch")
    if (a.seed_namespace, a.identities, a.trajectory_ids, a.purpose) != (
            b.seed_namespace, b.identities, b.trajectory_ids, b.purpose):
        raise PanelError("comparison requires the same identities, dungeons, seed namespace and purpose")


def summarize(run: Run) -> dict[str, Any]:
    by_identity = {}
    for identity in run.panel.identities:
        rows = [row for row in run.results if row.identity == identity]
        n = len(rows)
        by_identity[identity] = {
            "episodes": n, "mean_progress": fmean(row.progress for row in rows),
            "ascensions": sum(row.ascended for row in rows),
            "ascension_rate": sum(row.ascended for row in rows) / n,
            "status_counts": dict(sorted(Counter(row.status for row in rows).items())),
        }
    return {
        "solution_id": run.solution_id, "kind": run.kind, "panel": run.panel.name,
        "purpose": run.panel.purpose, "runtime_fingerprint": run.panel.fingerprint,
        "identities": len(by_identity), "dungeons": len(run.panel.trajectory_ids),
        "episodes": len(run.results),
        "macro_mean_progress": fmean(row["mean_progress"] for row in by_identity.values()),
        "macro_ascension_rate": fmean(row["ascension_rate"] for row in by_identity.values()),
        "ascensions": sum(row.ascended for row in run.results),
        "status_counts": dict(sorted(Counter(row.status for row in run.results).items())),
        "normalized_bot_failure_rows": sum(row.normalized_bot_failure for row in run.results),
        "eligible_for_comparison": not any(row.status == "infrastructure_error" for row in run.results),
        "by_identity": by_identity,
    }


def _quantile(values: Sequence[float], probability: float) -> float:
    ordered = sorted(values)
    location = (len(ordered) - 1) * probability
    lo, hi = math.floor(location), math.ceil(location)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (location - lo)


def _cluster_draws(cluster_values: Sequence[tuple[float, float]], samples: int,
                   random_seed: int) -> tuple[list[float], list[float]]:
    """Resample dungeons after within-dungeon identity averaging.

    On a complete balanced panel this is algebraically the same as drawing
    a dungeon and retaining every identity's paired row with it. Treating
    identity rows as independent would create artificial sample size.
    """
    rng = random.Random(random_seed)
    n = len(cluster_values)
    progress, ascensions = [], []
    for _ in range(samples):
        sampled = [cluster_values[rng.randrange(n)] for _ in range(n)]
        progress.append(fmean(row[0] for row in sampled))
        ascensions.append(fmean(row[1] for row in sampled))
    return progress, ascensions


def compare(baseline: Run, candidate: Run, *, bootstrap_samples: int = 10000,
            random_seed: int = 0, alpha: float = 0.05,
            noninferiority_margin: float = 0.0) -> dict[str, Any]:
    """Paired differences. Positive means candidate minus baseline.

    Percentile intervals are exploratory. Simultaneous one-sided Hoeffding
    bounds use a Bonferroni family of both metrics across every identity.
    Their population interpretation assumes independent sampled dungeons,
    truthful split provenance and a policy fixed before test observations.
    """
    _same_panel(baseline, candidate)
    _usable(baseline)
    _usable(candidate)
    _integer(bootstrap_samples, "bootstrap_samples", 100)
    _integer(random_seed, "random_seed")
    alpha = _number(alpha, "alpha")
    margin = _number(noninferiority_margin, "noninferiority_margin")
    if not 0 < alpha < 1:
        raise PanelError("alpha must lie strictly between 0 and 1")
    if not 0 <= margin < 1:
        raise PanelError("noninferiority_margin must lie in [0, 1)")
    ids, seeds = baseline.panel.identities, baseline.panel.trajectory_ids
    if len(seeds) < 2:
        raise PanelError("uncertainty needs at least two dungeon clusters; use summary for a smoke run")
    b, c = baseline.by_key(), candidate.by_key()
    differences = {key: (c[key].progress - b[key].progress,
                         int(c[key].ascended) - int(b[key].ascended)) for key in b}
    clusters = [tuple(fmean(differences[(identity, seed)][metric] for identity in ids)
                      for metric in (0, 1)) for seed in seeds]
    progress_draws, ascension_draws = _cluster_draws(clusters, bootstrap_samples, random_seed)
    family_size = 2 * len(ids)
    # For X in [-1,1], P(E[X] < mean(X)-t) <= exp(-n*t^2/2).
    radius = math.sqrt(2 * math.log(family_size / alpha) / len(seeds))
    per_identity = {}
    for identity in ids:
        means = [fmean(differences[(identity, seed)][metric] for seed in seeds) for metric in (0, 1)]
        lower = [max(-1.0, mean - radius) for mean in means]
        per_identity[identity] = {
            "dungeons": len(seeds), "progress_delta": means[0], "ascension_rate_delta": means[1],
            "simultaneous_progress_lower": lower[0],
            "simultaneous_ascension_lower": lower[1],
            "progress_noninferiority_bound_passes": lower[0] >= -margin,
            "ascension_noninferiority_bound_passes": lower[1] >= -margin,
        }
    return {
        "baseline": summarize(baseline), "candidate": summarize(candidate),
        "direction": "candidate minus baseline", "units": "fractions, not percentages",
        "macro_progress_delta": fmean(row[0] for row in clusters),
        "macro_ascension_rate_delta": fmean(row[1] for row in clusters),
        "paired_dungeon_bootstrap": {
            "samples": bootstrap_samples, "random_seed": random_seed, "alpha": alpha,
            "progress_percentile_interval": [_quantile(progress_draws, alpha / 2),
                                             _quantile(progress_draws, 1 - alpha / 2)],
            "ascension_rate_percentile_interval": [_quantile(ascension_draws, alpha / 2),
                                                    _quantile(ascension_draws, 1 - alpha / 2)],
            "interpretation": "Exploratory paired cluster bootstrap. A narrow or zero interval is not a rank guarantee.",
        },
        "simultaneous_bounds": {
            "method": "one-sided Hoeffding with Bonferroni across identities and both metrics",
            "family_size": family_size, "familywise_alpha": alpha,
            "independent_units": len(seeds), "noninferiority_margin": margin,
            "all_progress_bounds_pass": all(x["progress_noninferiority_bound_passes"] for x in per_identity.values()),
            "all_ascension_bounds_pass": all(x["ascension_noninferiority_bound_passes"] for x in per_identity.values()),
            "assumptions": "Independent sampled dungeons, fixed policies and no test-data selection. "
                           "Repeated comparisons need a separate predeclared multiplicity budget.",
            "fresh_test_label": baseline.panel.purpose == "test",
        },
        "by_identity": per_identity,
        "rank_claim": "none; an offline pairwise comparison cannot establish current leaderboard rank",
    }


@dataclass(frozen=True)
class PortfolioSelection:
    routes: tuple[tuple[str, str], ...]
    metric: str
    runtime_json: str
    training_dungeons: frozenset[tuple[str, int]]
    validation_dungeons: frozenset[tuple[str, int]] = frozenset()

    def __post_init__(self):
        if self.metric not in {"mean_progress", "ascension_rate"}:
            raise PanelError("selection metric must be mean_progress or ascension_rate")
        if not isinstance(self.routes, (list, tuple)) or not self.routes:
            raise PanelError("portfolio routes must be a nonempty list or tuple")
        routes = []
        for route in self.routes:
            if not isinstance(route, (list, tuple)) or len(route) != 2:
                raise PanelError("a route must contain identity and immutable solution ID")
            routes.append((_text(route[0], "route identity"), _text(route[1], "route solution")))
        if len({identity for identity, _ in routes}) != len(routes):
            raise PanelError("portfolio routes cannot repeat an identity")
        object.__setattr__(self, "routes", tuple(sorted(routes)))
        object.__setattr__(self, "runtime_json", _validate_runtime_json(self.runtime_json))
        for field in ("training_dungeons", "validation_dungeons"):
            values = getattr(self, field)
            if not isinstance(values, (set, frozenset, list, tuple)):
                raise PanelError(f"{field} must be a collection of dungeon keys")
            keys = []
            for value in values:
                if not isinstance(value, (list, tuple)) or len(value) != 2:
                    raise PanelError(f"{field} keys must contain namespace and trajectory ID")
                keys.append((_text(value[0], "seed namespace"), _integer(value[1], "trajectory_id")))
            if len(set(keys)) != len(keys):
                raise PanelError(f"duplicate dungeon keys in {field}")
            object.__setattr__(self, field, frozenset(keys))
        if not self.training_dungeons:
            raise PanelError("portfolio selection requires recorded training dungeons")
        if self.training_dungeons & self.validation_dungeons:
            raise PanelError("training and validation dungeons overlap")

    @property
    def solution_id(self) -> str:
        return "offline-portfolio:" + _digest(_canonical({"routes": self.routes, "metric": self.metric}))


def _runs_by_solution(runs: Sequence[Run]) -> dict[str, Run]:
    if not runs:
        raise PanelError("at least one solution run is required")
    result = {}
    for run in runs:
        if run.solution_id in result:
            raise PanelError(f"duplicate solution_id: {run.solution_id}")
        _same_panel(runs[0], run)
        _usable(run)
        result[run.solution_id] = run
    return result


def select_portfolio(training_runs: Sequence[Run], *, metric: str = "mean_progress") -> PortfolioSelection:
    """Select routes on training only. Lexicographic solution ID breaks exact ties."""
    runs = _runs_by_solution(training_runs)
    first = training_runs[0]
    if first.panel.purpose != "train":
        raise PanelError("portfolio selection requires a train panel")
    if metric not in {"mean_progress", "ascension_rate"}:
        raise PanelError("selection metric must be mean_progress or ascension_rate")
    summaries = {solution: summarize(run)["by_identity"] for solution, run in runs.items()}
    routes = tuple((identity, min(runs, key=lambda s: (-summaries[s][identity][metric], s)))
                   for identity in first.panel.identities)
    return PortfolioSelection(routes, metric, first.panel.runtime_json, first.panel.dungeon_keys)


def _compose(selection: PortfolioSelection, runs: Sequence[Run], purpose: str) -> Run:
    by_solution = _runs_by_solution(runs)
    first = runs[0]
    panel = first.panel
    if panel.purpose != purpose:
        raise PanelError(f"expected a {purpose} panel")
    if panel.runtime_json != selection.runtime_json:
        raise PanelError("portfolio runtime fingerprint mismatch")
    if panel.identities != tuple(identity for identity, _ in selection.routes):
        raise PanelError("portfolio identity panel changed")
    exposed = selection.training_dungeons | selection.validation_dungeons
    if panel.dungeon_keys & exposed:
        raise PanelError("data leakage: evaluation reuses training or validation dungeons")
    needed = {solution for _, solution in selection.routes}
    if needed - by_solution.keys():
        raise PanelError(f"missing selected solution runs: {sorted(needed - by_solution.keys())}")
    rows = []
    for identity, solution in selection.routes:
        rows.extend(row for row in by_solution[solution].results if row.identity == identity)
    return Run.from_dict({"solution_id": selection.solution_id, "panel": panel.to_dict(),
                          "kind": "offline_portfolio_recombination",
                          "results": [row.to_dict() for row in rows]})


def validate_portfolio(selection: PortfolioSelection, validation_runs: Sequence[Run]
                       ) -> tuple[PortfolioSelection, Run]:
    """Evaluate frozen routes once and record validation exposure. Never reselect."""
    if selection.validation_dungeons:
        raise PanelError("selection already validated; create a new predeclared experiment for another validation")
    run = _compose(selection, validation_runs, "validation")
    return replace(selection, validation_dungeons=run.panel.dungeon_keys), run


def test_portfolio(selection: PortfolioSelection, test_runs: Sequence[Run]) -> Run:
    """Report frozen routes on fresh dungeons disjoint from training and validation."""
    if not selection.validation_dungeons:
        raise PanelError("validate the frozen selection before final test reporting")
    return _compose(selection, test_runs, "test")
