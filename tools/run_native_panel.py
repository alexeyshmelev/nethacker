#!/usr/bin/env python3
"""Run a predeclared LOCAL panel through the upstream evaluator.

Native results are diagnostic, never official leaderboard evidence. Use the
pinned linux/amd64 arena and its full budgets for a leaderboard comparison.
Run with PYTHONHASHSEED=0. The submission must be a frozen code snapshot.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_digest(root: Path) -> str:
    """Digest the runtime tree. Exclude tools, tests, reports and outputs."""
    excluded = {".git", "__pycache__", "tests", "tools", "experiments", "evaluation", "docs"}
    entries = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if path.is_file() and not excluded.intersection(relative.parts) and \
                path.suffix in (".py", ".json"):
            entries.append((str(relative), sha256(path)))
    if not (root / "bot.py").is_file():
        raise ValueError("submission must contain bot.py")
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode()).hexdigest()


def runtime_fingerprint(harness_root: Path, config: dict) -> dict:
    import nle
    import nle.nethack as nh
    from nethackers.arena.environment import NLEEnvironment
    from nethackers.arena.seeds import trajectory_spec

    harness_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=harness_root, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"],
                               cwd=harness_root, text=True).strip():
        raise ValueError("harness source must be a clean pinned checkout")
    engine = Path(nle.__file__).parent / "libnethack.so"
    binaries = {p.name: sha256(p) for p in sorted(Path(nle.__file__).parent.glob("*.so"))}
    env = NLEEnvironment(20, 20, "val-dwa-law-fem")
    try:
        env.reset(trajectory_spec("public", "foundation-runtime-audit", 0))
        observation, *_ = env.step(tuple(nh.ACTIONS).index(nh.Command.VERSION))
        version_text = "\n".join(bytes(row).decode("latin-1") for row in observation["tty_chars"])
    finally:
        env.close()
    match = re.search(r"NetHack Version (\d+\.\d+\.\d+)", version_text)
    if not match:
        raise ValueError("could not observe the running game's version")
    packages = {name: importlib.metadata.version(name) for name in (
        "nle", "numpy", "numba", "llvmlite", "scipy", "opencv-python-headless", "nltk", "toolz",
        "gymnasium", "nethackers")}
    return {
        "harness_commit": harness_commit,
        "evaluator_image": "native-not-official:libnethack-sha256:" + sha256(engine),
        "official_leaderboard_result": False,
        "nle_version": nle.__version__, "nethack_version": match.group(1),
        "platform": platform.system().lower() + "/" + platform.machine(),
        "python_version": platform.python_version(),
        "packages": packages, "nle_binaries": binaries,
        "upstream_lock_sha256": sha256(harness_root / "uv.lock"),
        "action_table_sha256": hashlib.sha256(json.dumps([int(a) for a in nh.ACTIONS]).encode()).hexdigest(),
        "max_steps": config["max_steps"],
        "no_progress_timeout": config["no_progress_timeout"],
        "action_timeout_seconds": config["action_timeout_seconds"],
        "max_parallel_evals": config["max_parallel_evals"],
        "pythonhashseed": "0", "blas_threads": 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--harness-root", required=True, type=Path)
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("launch this process with PYTHONHASHSEED=0")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    from evaluation import Panel, Run, summarize
    from nethackers.arena.run import run_batch
    from nethackers.arena.seeds import secret_fingerprint
    from nethackers.hub.objectives import IDENTITIES

    config = json.loads(args.panel.read_text())
    if config["purpose"] == "public" and config["evaluation_id"] != "local":
        parser.error("the official public seed namespace is 'local'")
    if not set(config["identities"]) <= set(IDENTITIES):
        parser.error("panel contains an invalid starting identity")
    runtime = runtime_fingerprint(args.harness_root.resolve(), config)
    panel = Panel.from_dict({
        "name": config["name"], "purpose": config["purpose"],
        "seed_namespace": "hmac:" + secret_fingerprint("public") + ":" + config["evaluation_id"],
        "identities": config["identities"], "trajectory_ids": config["trajectory_ids"],
        "runtime": runtime,
    })
    before = source_digest(args.solution)
    output = {"solution_id": "runtime-tree-sha256:" + before, "panel": panel.to_dict()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    declaration = args.out.with_suffix(".declared.json")
    if args.out.exists() or declaration.exists():
        parser.error("refusing to overwrite an existing experiment or declaration")
    declaration.write_text(json.dumps(output, indent=2) + "\n")
    batch = [[seed, identity] for identity in panel.identities for seed in panel.trajectory_ids]

    def report(index, result):
        print(f"{index + 1}/{len(batch)} {result.character} {result.status} "
              f"steps={result.steps} turns={result.turns} progress={result.progress:.6f}",
              file=sys.stderr, flush=True)

    rows = run_batch(str(args.solution.resolve()), batch, secret="public",
        evaluation_id=config["evaluation_id"], max_steps=config["max_steps"],
        no_progress_timeout=config["no_progress_timeout"],
        action_timeout=config["action_timeout_seconds"],
        max_parallel_evals=config["max_parallel_evals"], on_episode=report)
    if source_digest(args.solution) != before:
        raise RuntimeError("submission changed during evaluation. Discard this run and freeze it")
    output["results"] = [row.to_dict() for row in rows]
    validated = Run.from_dict(output)
    output["summary"] = summarize(validated)
    args.out.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(output["summary"], indent=2))


if __name__ == "__main__":
    main()
