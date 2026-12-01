"""Evidence-integrity and paired-analysis regression tests. No NLE required."""

import copy
from dataclasses import replace
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluation import (
    PanelError, Run, compare, select_portfolio, summarize,
    test_portfolio as final_portfolio, validate_portfolio,
)
from evaluation.analysis import Episode, Panel, PortfolioSelection


def export(solution="baseline", *, identities=("arc-hum-law-mal", "val-dwa-law-fem"),
           seeds=(0, 1, 2), purpose="test", namespace="fixture-seed-derivation-v1", values=None):
    runtime = {
        "harness_commit": "fixture-harness-commit", "evaluator_image": "fixture-image-digest",
        "nle_version": "fixture-nle-version", "nethack_version": "fixture-nethack-version",
        "platform": "linux/amd64", "python_version": "3.12",
        "max_steps": 1000000, "no_progress_timeout": 10000, "action_timeout_seconds": 120.0,
    }
    rows = []
    for identity in identities:
        for seed in seeds:
            value = (values or {}).get((identity, seed), 0.4)
            rows.append({"character": identity, "trajectory_id": seed, "status": "completed",
                         "progress": value, "ascended": value == 1.0,
                         "steps": 100, "turns": 50, "max_depth": 10,
                         "end_status": "1", "error": None, "wall_seconds": 1.5,
                         "milestone": None, "cause_of_death": "fixture only"})
    return {"solution_id": solution,
            "panel": {"name": f"fixture-{purpose}", "purpose": purpose, "seed_namespace": namespace,
                      "identities": list(identities), "trajectory_ids": list(seeds), "runtime": runtime},
            "results": rows}


class EvidenceIntegrityTests(unittest.TestCase):
    def test_direct_constructors_cannot_bypass_panel_completeness(self):
        valid = Run.from_dict(export())
        with self.assertRaisesRegex(PanelError, "missing"):
            Run("manual", valid.panel, valid.results[:-1])
        with self.assertRaisesRegex(PanelError, "duplicate"):
            Run("manual", valid.panel, valid.results + (valid.results[0],))
        with self.assertRaises(PanelError):
            Run("manual", valid.panel, (export()["results"][0],))

    def test_direct_episode_constructor_still_zeroes_bot_failure(self):
        row = Episode("arc-hum-law-mal", 0, "bot_error", 1.0, True)
        self.assertEqual(row.progress, 0.0)
        self.assertFalse(row.ascended)
        self.assertTrue(row.normalized_bot_failure)
        with self.assertRaises(PanelError):
            Episode("arc-hum-law-mal", 0, "completed", float("nan"), False)
        with self.assertRaises(PanelError):
            Episode("arc-hum-law-mal", 0, "completed", 0.8, True)

    def test_direct_panel_constructor_validates_runtime_and_freezes_arrays(self):
        valid = Run.from_dict(export()).panel
        with self.assertRaisesRegex(PanelError, "metadata missing"):
            Panel(valid.name, valid.purpose, valid.seed_namespace, valid.identities,
                  valid.trajectory_ids, "{}")
        with self.assertRaises(PanelError):
            replace(valid, trajectory_ids=(0, 0))
        ids = list(valid.identities)
        panel = replace(valid, identities=ids)
        ids.clear()
        self.assertEqual(panel.identities, valid.identities)

    def test_complete_panel_uses_official_keys_and_keeps_failures_in_denominator(self):
        data = export(seeds=(0, 1))
        data["results"][0].update(status="bot_error", progress=0.9, ascended=False)
        result = summarize(Run.from_dict(data))
        self.assertEqual(result["episodes"], 4)
        self.assertAlmostEqual(result["macro_mean_progress"], 0.3)
        self.assertEqual(result["status_counts"], {"bot_error": 1, "completed": 3})
        self.assertEqual(result["normalized_bot_failure_rows"], 1)

    def test_each_bot_failure_zeroes_score_and_ascension(self):
        for status in ("bot_error", "bot_timeout", "invalid_action"):
            with self.subTest(status=status):
                data = export(identities=("arc-hum-law-mal",), seeds=(0,))
                data["results"][0].update(status=status, progress=1.0, ascended=True)
                result = summarize(Run.from_dict(data))
                self.assertEqual(result["macro_mean_progress"], 0)
                self.assertEqual(result["macro_ascension_rate"], 0)

    def test_trajectory_timeout_retains_official_credited_progress(self):
        data = export(identities=("arc-hum-law-mal",), seeds=(0,))
        data["results"][0]["status"] = "trajectory_timeout"
        self.assertEqual(summarize(Run.from_dict(data))["macro_mean_progress"], 0.4)

    def test_missing_extra_and_duplicate_rows_are_refused(self):
        missing, extra, duplicate = export(), export(), export()
        missing["results"].pop()
        extra["results"].append(dict(extra["results"][0], trajectory_id=900))
        duplicate["results"].append(copy.deepcopy(duplicate["results"][0]))
        for data in (missing, extra, duplicate):
            with self.subTest(data=len(data["results"])):
                with self.assertRaises(PanelError):
                    Run.from_dict(data)

    def test_predeclared_grid_itself_cannot_have_duplicates(self):
        data = export()
        data["panel"]["trajectory_ids"].append(0)
        with self.assertRaisesRegex(PanelError, "duplicate"):
            Run.from_dict(data)

    def test_invalid_scores_and_booleans_are_refused(self):
        for value in (float("nan"), float("inf"), -0.01, 1.01, True, "0.4"):
            with self.subTest(value=value):
                data = export()
                data["results"][0]["progress"] = value
                with self.assertRaises(PanelError):
                    Run.from_dict(data)
        data = export()
        data["results"][0]["ascended"] = "false"
        with self.assertRaises(PanelError):
            Run.from_dict(data)

    def test_empty_or_unprovenanced_data_cannot_be_compared(self):
        data = export()
        del data["panel"]["runtime"]["evaluator_image"]
        with self.assertRaisesRegex(PanelError, "metadata missing"):
            Run.from_dict(data)
        data = export()
        data["panel"]["trajectory_ids"] = []
        with self.assertRaises(PanelError):
            Run.from_dict(data)

    def test_same_seed_number_in_different_namespace_is_not_paired(self):
        baseline = Run.from_dict(export())
        candidate = Run.from_dict(export("candidate", namespace="other-seed-derivation"))
        with self.assertRaisesRegex(PanelError, "same identities, dungeons"):
            compare(baseline, candidate, bootstrap_samples=100)

    def test_runtime_mismatch_is_refused_even_for_same_results(self):
        data = export("candidate")
        data["panel"]["runtime"]["platform"] = "linux/arm64"
        with self.assertRaisesRegex(PanelError, "fingerprint mismatch"):
            compare(Run.from_dict(export()), Run.from_dict(data), bootstrap_samples=100)

    def test_infrastructure_error_is_not_selectively_dropped(self):
        data = export("candidate")
        data["results"][0]["status"] = "infrastructure_error"
        run = Run.from_dict(data)
        self.assertEqual(summarize(run)["episodes"], 6)
        self.assertFalse(summarize(run)["eligible_for_comparison"])
        with self.assertRaisesRegex(PanelError, "rerun the declared panel"):
            compare(Run.from_dict(export()), run, bootstrap_samples=100)

    def test_result_order_does_not_change_pairing(self):
        data = export("candidate")
        data["results"].reverse()
        report = compare(Run.from_dict(export()), Run.from_dict(data), bootstrap_samples=100)
        self.assertEqual(report["macro_progress_delta"], 0.0)


class PairedAnalysisTests(unittest.TestCase):
    def test_one_dungeon_is_only_a_smoke_test(self):
        run = Run.from_dict(export(seeds=(0,)))
        with self.assertRaisesRegex(PanelError, "two dungeon clusters"):
            compare(run, run, bootstrap_samples=100)

    def test_cluster_bootstrap_preserves_opposite_identity_dependence(self):
        identities = ("arc-hum-law-mal", "val-dwa-law-fem")
        values = {(identities[0], 0): 0.6, (identities[0], 1): 0.2,
                  (identities[1], 0): 0.2, (identities[1], 1): 0.6}
        baseline = Run.from_dict(export(seeds=(0, 1)))
        candidate = Run.from_dict(export("candidate", seeds=(0, 1), values=values))
        report = compare(baseline, candidate, bootstrap_samples=200, random_seed=42)
        low, high = report["paired_dungeon_bootstrap"]["progress_percentile_interval"]
        self.assertAlmostEqual(low, 0.0)
        self.assertAlmostEqual(high, 0.0)
        # An erroneous row-wise bootstrap would invent variability here.
        self.assertFalse(report["simultaneous_bounds"]["all_progress_bounds_pass"])

    def test_ascension_and_progress_are_distinct_metrics(self):
        data = export("candidate")
        data["results"][0].update(progress=1.0, ascended=True)
        report = compare(Run.from_dict(export()), Run.from_dict(data), bootstrap_samples=200)
        self.assertAlmostEqual(report["macro_progress_delta"], 0.1)
        self.assertAlmostEqual(report["macro_ascension_rate_delta"], 1 / 6)
        self.assertEqual(report["simultaneous_bounds"]["family_size"], 4)

    def test_small_public_panel_never_proves_noninferiority_from_degenerate_bootstrap(self):
        run = Run.from_dict(export(seeds=tuple(range(15)), purpose="public"))
        report = compare(run, run, bootstrap_samples=100)
        self.assertEqual(report["paired_dungeon_bootstrap"]["progress_percentile_interval"], [0.0, 0.0])
        self.assertFalse(report["simultaneous_bounds"]["all_progress_bounds_pass"])
        self.assertFalse(report["simultaneous_bounds"]["fresh_test_label"])
        expected = -math.sqrt(2 * math.log(4 / 0.05) / 15)
        self.assertAlmostEqual(next(iter(report["by_identity"].values()))["simultaneous_progress_lower"], expected)

    def test_bootstrap_is_reproducible(self):
        data = export("candidate")
        data["results"][0]["progress"] = 0.9
        baseline, candidate = Run.from_dict(export()), Run.from_dict(data)
        a = compare(baseline, candidate, bootstrap_samples=100, random_seed=7)
        b = compare(baseline, candidate, bootstrap_samples=100, random_seed=7)
        self.assertEqual(a, b)


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.identities = ("arc-hum-law-mal", "val-dwa-law-fem")
        va = {(self.identities[0], seed): 0.8 for seed in (0, 1)}
        vb = {(self.identities[1], seed): 0.8 for seed in (0, 1)}
        self.training = [Run.from_dict(export("a", purpose="train", seeds=(0, 1), values=va)),
                         Run.from_dict(export("b", purpose="train", seeds=(0, 1), values=vb))]
        self.selection = select_portfolio(self.training)

    def runs(self, purpose, seeds):
        return [Run.from_dict(export(s, purpose=purpose, seeds=seeds)) for s in ("a", "b")]

    def test_selection_only_uses_train_and_ties_are_stable(self):
        self.assertEqual(dict(self.selection.routes), {self.identities[0]: "a", self.identities[1]: "b"})
        with self.assertRaisesRegex(PanelError, "train panel"):
            select_portfolio(self.runs("test", (8, 9)))
        ties = [Run.from_dict(export(s, purpose="train")) for s in ("z", "a")]
        self.assertEqual(set(dict(select_portfolio(ties).routes).values()), {"a"})

    def test_direct_selection_cannot_skip_provenance_or_overlap_splits(self):
        with self.assertRaisesRegex(PanelError, "recorded training"):
            PortfolioSelection(self.selection.routes, "mean_progress", self.selection.runtime_json, frozenset())
        with self.assertRaisesRegex(PanelError, "overlap"):
            replace(self.selection, validation_dungeons=self.selection.training_dungeons)
        with self.assertRaisesRegex(PanelError, "repeat"):
            replace(self.selection, routes=self.selection.routes + (self.selection.routes[0],))

    def test_validation_does_not_reselect_routes(self):
        bad_for_a = {(self.identities[0], seed): 0.0 for seed in (2, 3)}
        validation = [Run.from_dict(export("a", purpose="validation", seeds=(2, 3), values=bad_for_a)),
                      Run.from_dict(export("b", purpose="validation", seeds=(2, 3)))]
        frozen, report = validate_portfolio(self.selection, validation)
        self.assertEqual(frozen.routes, self.selection.routes)
        self.assertEqual(summarize(report)["by_identity"][self.identities[0]]["mean_progress"], 0.0)
        self.assertEqual(report.kind, "offline_portfolio_recombination")
        final = final_portfolio(frozen, self.runs("test", (4, 5)))
        self.assertEqual(len(final.results), 4)

    def test_leakage_detected_by_dungeon_not_renamed_panel(self):
        with self.assertRaisesRegex(PanelError, "data leakage"):
            validate_portfolio(self.selection, self.runs("validation", (1, 2)))
        frozen, _ = validate_portfolio(self.selection, self.runs("validation", (2, 3)))
        for seeds in ((0, 8), (2, 8)):
            with self.subTest(seeds=seeds):
                with self.assertRaisesRegex(PanelError, "data leakage"):
                    final_portfolio(frozen, self.runs("test", seeds))

    def test_final_test_requires_a_frozen_validated_selection(self):
        with self.assertRaisesRegex(PanelError, "validate"):
            final_portfolio(self.selection, self.runs("test", (4, 5)))

    def test_selected_policy_missing_from_panel_is_refused(self):
        with self.assertRaisesRegex(PanelError, "missing selected solution"):
            validate_portfolio(self.selection, self.runs("validation", (2, 3))[:1])


class CommandLineTests(unittest.TestCase):
    def test_summary_cli_reads_official_result_wrapper(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            path.write_text(json.dumps(export()), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "evaluation", "summary", str(path)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["episodes"], 6)


if __name__ == "__main__":
    unittest.main()
