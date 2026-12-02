#!/usr/bin/env python3
"""Trace a single public local episode to diagnose repeatability.

This trusted runner uses the upstream sandbox and its public observation
contract. It does not patch the submitted bot or infer hidden game state.
Trace hashes include array names, dtypes, shapes, and all public bytes. The
optional comparison reports the first changed observation or chosen action.
Native diagnostic traces are not official leaderboard evaluations.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
from itertools import zip_longest
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.run_native_panel import source_digest


def observation_record(observation, step: int, monster_names=None) -> dict:
    keys = {}
    for key in sorted(observation):
        value = observation[key]
        metadata = json.dumps([key, str(value.dtype), list(value.shape)],
                              separators=(",", ":")).encode()
        keys[key] = hashlib.sha256(metadata + b"\0" + value.tobytes(order="C")).hexdigest()
    digest = hashlib.sha256(json.dumps(keys, separators=(",", ":")).encode()).hexdigest()
    record = {
        "step": step,
        "observation_sha256": digest,
        "key_sha256": keys,
        "blstats": [int(value) for value in observation["blstats"]],
        "misc": [int(value) for value in observation["misc"]],
        "message": bytes(observation["message"]).split(b"\0", 1)[0].decode("latin-1"),
    }
    if monster_names and "glyphs" in observation:
        glyphs = observation["glyphs"]
        ordinary = (glyphs >= min(monster_names)) & (glyphs <= max(monster_names))
        record["visible_monsters"] = [[int(y), int(x), monster_names[int(glyphs[y, x])]]
                                      for y, x in zip(*ordinary.nonzero())]
    return record


def xlog_starttime(environment) -> int | None:
    """Trusted diagnostic only. This terminal metric is never given to the bot."""
    native = getattr(getattr(environment, "_env", None), "nethack", None)
    vardir = getattr(native, "_vardir", None)
    if not vardir:
        return None
    try:
        lines = (Path(vardir) / "xlogfile").read_text().splitlines()
        fields = dict(part.split("=", 1) for part in lines[-1].split("\t") if "=" in part)
        return int(fields["starttime"])
    except (OSError, IndexError, KeyError, ValueError):
        return None


def compare_traces(left: Path, right: Path) -> dict:
    count = 0
    with left.open() as a, right.open() as b:
        for line_a, line_b in zip_longest(a, b):
            if line_a is None or line_b is None:
                return {"equal": False, "matching_records": count,
                        "kind": "length", "left_ended": line_a is None}
            rec_a, rec_b = json.loads(line_a), json.loads(line_b)
            if rec_a["observation_sha256"] != rec_b["observation_sha256"]:
                return {"equal": False, "matching_records": count,
                        "kind": "observation", "step": rec_a["step"],
                        "changed_keys": [key for key in rec_a["key_sha256"]
                                         if rec_a["key_sha256"][key] != rec_b["key_sha256"].get(key)],
                        "left": rec_a, "right": rec_b}
            if rec_a.get("action") != rec_b.get("action"):
                return {"equal": False, "matching_records": count,
                        "kind": "action", "step": rec_a["step"],
                        "left": rec_a, "right": rec_b}
            count += 1
    return {"equal": True, "matching_records": count}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--character", required=True)
    parser.add_argument("--evaluation-id", required=True)
    parser.add_argument("--trajectory-id", type=int, default=0)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--max-steps", type=int, default=100_000)
    parser.add_argument("--no-progress-timeout", type=int, default=10_000)
    parser.add_argument("--action-timeout", type=float, default=120.0)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--adapter-logs", action="store_true",
                        help="Enable the inherited optional bot diagnostics. Recorded in metadata.")
    parser.add_argument("--warmup-version", action="store_true",
                        help="Run the same discarded NLE version probe as run_native_panel first.")
    parser.add_argument("--fork-worker", action="store_true",
                        help="Run the episode in a forked worker after optional fingerprint warm-up.")
    parser.add_argument("--compare", type=Path, help="Prior actions.jsonl file")
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("launch this process with PYTHONHASHSEED=0")
    if args.out.exists():
        parser.error("refusing to overwrite an existing trace directory")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = "1"
    args.out.mkdir(parents=True)
    if args.cache_dir is not None:
        args.cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ["NUMBA_CACHE_DIR"] = str(args.cache_dir.resolve())
    if args.adapter_logs:
        os.environ["JF_LOG_DIR"] = str((args.out / "bot_logs").resolve())
        os.environ["JF_EPISODE"] = "trace"
    else:
        os.environ.pop("JF_LOG_DIR", None)
        os.environ.pop("JF_EPISODE", None)

    import nle.nethack as nh
    from nethackers.arena.environment import make_environment
    from nethackers.arena.sandbox import AgentClient
    from nethackers.arena.seeds import trajectory_spec

    before = source_digest(args.solution)
    metadata = {
        "solution": str(args.solution.resolve()), "source_digest": before,
        "character": args.character, "evaluation_id": args.evaluation_id,
        "trajectory_id": args.trajectory_id, "secret_kind": "public",
        "max_steps": args.max_steps, "no_progress_timeout": args.no_progress_timeout,
        "action_timeout": args.action_timeout, "effective_workers": 1,
        "adapter_logs": args.adapter_logs,
        "warmup_version": args.warmup_version, "fork_worker": args.fork_worker,
        "environment": {key: os.environ.get(key) for key in (
            "PYTHONHASHSEED", "NUMBA_CACHE_DIR", "JF_CFG", "JF_ROLE_CFG",
            "NHBOT_ROUTE", "NHBOT_NO_SPECIALISTS", "JF_LOG_DIR", "LD_PRELOAD",
            "NETHACKER_FROZEN_EPOCH")},
    }
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    if args.warmup_version:
        warmup = make_environment(20, 20, "val-dwa-law-fem")
        try:
            warmup.reset(trajectory_spec("public", "foundation-runtime-audit", 0))
            warmup.step(tuple(nh.ACTIONS).index(nh.Command.VERSION))
        finally:
            warmup.close()
    if args.fork_worker:
        worker = os.fork()
        if worker:
            _, status = os.waitpid(worker, 0)
            code = os.waitstatus_to_exitcode(status)
            if code:
                raise SystemExit(code)
            return
    spec = trajectory_spec("public", args.evaluation_id, args.trajectory_id)
    environment = make_environment(args.max_steps, args.no_progress_timeout, args.character)
    client = None
    started = time.monotonic()
    steps = 0
    error = None
    max_act_seconds = 0.0
    reset_bounds = None
    try:
        client = AgentClient(args.solution.resolve(), bot_seed=spec.bot_seed,
                             action_count=environment.action_count,
                             timeout_seconds=args.action_timeout)
        before_reset = time.time()
        observation = environment.reset(spec)
        reset_bounds = [before_reset, time.time()]
        client.reset(observation)
        monster_names = {index + nh.GLYPH_MON_OFF: nh.permonst(index).mname
                         for index in range(nh.NUMMONS)}
        with (args.out / "actions.jsonl").open("w") as trace:
            while steps < args.max_steps:
                record = observation_record(observation, steps, monster_names)
                action_started = time.monotonic()
                action = client.act(observation)
                action_seconds = time.monotonic() - action_started
                max_act_seconds = max(max_act_seconds, action_seconds)
                record.update(action=int(action), keycode=int(nh.ACTIONS[action]),
                              action_seconds=action_seconds)
                trace.write(json.dumps(record, separators=(",", ":")) + "\n")
                observation, _, terminated, truncated = environment.step(action)
                steps += 1
                if terminated or truncated:
                    terminal = observation_record(observation, steps, monster_names)
                    terminal.update(action=None, terminated=bool(terminated), truncated=bool(truncated))
                    trace.write(json.dumps(terminal, separators=(",", ":")) + "\n")
                    break
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        metrics = asdict(environment.metrics())
        birthday = xlog_starttime(environment)
        if client is not None:
            client.close()
        environment.close()
        result = {"steps": steps, "metrics": metrics, "error": error,
                  "wall_seconds": time.monotonic() - started,
                  "max_action_seconds": max_act_seconds,
                  "reset_wall_clock_bounds": reset_bounds,
                  "xlog_starttime": birthday,
                  "birthday_mod3": birthday % 3 if birthday is not None else None,
                  "source_unchanged": source_digest(args.solution) == before}
        event_path = args.out / "bot_logs" / "bot_trace.log"
        result["adapter_events"] = [line for line in event_path.read_text().splitlines()
                                    if line.startswith("DRIVER ")] if event_path.exists() else None
        if args.compare and (args.out / "actions.jsonl").exists():
            result["comparison"] = compare_traces(args.compare, args.out / "actions.jsonl")
        (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
