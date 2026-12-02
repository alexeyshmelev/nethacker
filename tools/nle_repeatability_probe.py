"""Trusted diagnostic only. Compare public NLE frames, without a bot.

Run in separate PYTHONHASHSEED=0 processes for workers=2/6 and warmup on/off.
Example: python tools/nle_repeatability_probe.py --workers 2 --warmup \
    --harness-root /path/to/pinned/harness --out /tmp/probe.json
The terminal observation is not included in frame digests. Final public
metrics and the action count are recorded. No hidden game state is accessed.
"""
import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path
import sys

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_name] = "1"


def episode(character):
    from nethackers.arena.environment import make_environment
    from nethackers.arena.seeds import trajectory_spec
    import nle.nethack as nh

    env = make_environment(1500, 10000, character)
    spec = trajectory_spec("public", "ascension-foundation-development-v2", 0)
    try:
        obs = env.reset(spec)
        digest = hashlib.sha256()
        frame_digests = []
        action_count = 0
        for i in range(1501):
            frame = hashlib.sha256()
            for key, value in sorted(obs.items()):
                frame.update(key.encode())
                frame.update(value.tobytes())
            frame_digests.append(frame.hexdigest())
            digest.update(frame.digest())
            if i == 1500:
                break
            command = (nh.TextCharacters.SPACE if obs["misc"][2] else
                       nh.Command.ESC if any(obs["misc"][:2]) else nh.Command.SEARCH)
            obs, _, ended, truncated = env.step(tuple(nh.ACTIONS).index(command))
            action_count += 1
            if ended or truncated:
                break
        metrics = env.metrics()
        return {"character": character, "pid": os.getpid(), "frames": len(frame_digests),
                "digest": digest.hexdigest(), "frame_digests": frame_digests,
                "turns": metrics.turns, "actions": action_count}
    finally:
        env.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--warmup", action="store_true")
    parser.add_argument("--harness-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.warmup:
        source = Path(__file__).with_name("run_native_panel.py")
        spec = importlib.util.spec_from_file_location("native_panel_probe", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.runtime_fingerprint(args.harness_root.resolve(),
            {"max_steps": 100000, "no_progress_timeout": 10000,
             "action_timeout_seconds": 120.0, "max_parallel_evals": 6})
    characters = ["arc-dwa-law-fem", "arc-gno-neu-fem"]
    if args.workers == 6:
        characters = ["arc-dwa-law-fem", "arc-dwa-law-mal", "arc-gno-neu-fem",
                      "arc-gno-neu-mal", "arc-hum-law-fem", "arc-hum-law-mal"]
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as executor:
        rows = list(executor.map(episode, characters))
    args.out.write_text(json.dumps({"workers": args.workers, "warmup": args.warmup,
        "process_start_method": multiprocessing.get_start_method(), "results": rows}, indent=2))
