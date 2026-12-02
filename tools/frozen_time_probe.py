"""Verify a development C-time shim, including its binding inside loaded NLE.

Run through tools/with_frozen_time.py. This trusted diagnostic reads only the
engine-written xlog starttime after a two-action episode. No bot receives that
file or any additional observation. It is not a benchmark trajectory.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import time


def probe() -> dict:
    import nle
    import nle.nethack as nh
    from nethackers.arena.environment import make_environment
    from nethackers.arena.seeds import trajectory_spec

    epoch = int(os.environ["NETHACKER_FROZEN_EPOCH"])
    library = Path(os.environ["NETHACKER_TIME_SHIM_LIBRARY"])
    source = Path(os.environ["NETHACKER_TIME_SHIM_SOURCE"])
    native = ctypes.CDLL(None)
    native.time.argtypes = [ctypes.POINTER(ctypes.c_long)]
    native.time.restype = ctypes.c_long
    destination = ctypes.c_long()
    direct, pointer = int(native.time(None)), int(native.time(ctypes.byref(destination)))
    started_monotonic, started_realtime = time.monotonic(), time.time()
    time.sleep(0.025)
    monotonic_delta = time.monotonic() - started_monotonic
    realtime_delta = time.time() - started_realtime
    if direct != epoch or pointer != epoch or destination.value != epoch:
        raise RuntimeError("C time() did not bind to the declared frozen epoch")
    if monotonic_delta <= 0 or realtime_delta <= 0:
        raise RuntimeError("unmodified deadline/realtime clocks did not advance")

    environment = make_environment(2, 10000, "arc-dwa-law-fem")
    try:
        observation = environment.reset(trajectory_spec("public", "c-time-binding-diagnostic", 0))
        digest = hashlib.sha256()
        for key, value in sorted(observation.items()):
            digest.update(key.encode())
            digest.update(value.tobytes())
        ended = False
        for _ in range(3):
            _, _, terminated, truncated = environment.step(tuple(nh.ACTIONS).index(nh.Command.VERSION))
            ended = terminated or truncated
            if ended:
                break
        if not ended:
            raise RuntimeError("two-action harness budget did not finish the diagnostic")
        # The trusted harness already uses this file for terminal death cause.
        # topten.c writes starttime directly from ubirthday. Read no RNG state.
        log_path = Path(environment._env.nethack._vardir) / "xlogfile"
        lines = [line for line in log_path.read_text().splitlines() if line.strip()]
        if len(lines) != 1:
            raise RuntimeError("expected one engine-written terminal xlog record")
        fields = dict(part.split("=", 1) for part in lines[0].split("\t") if "=" in part)
        starttime = int(fields["starttime"])
        if starttime != epoch:
            raise RuntimeError("loaded NetHack did not use the frozen C time() for ubirthday")
        return {
            "schema": "nethacker.frozen-c-time-binding-probe/v1",
            "development_only": True, "benchmark_evaluation": False,
            "frozen_epoch": epoch, "libc_time_null": direct,
            "libc_time_pointer_return": pointer, "libc_time_pointer_value": destination.value,
            "monotonic_elapsed_seconds": monotonic_delta,
            "python_realtime_elapsed_seconds": realtime_delta,
            "nle_xlog_starttime": starttime, "nle_binding_verified": True,
            "nle_version": nle.__version__, "initial_public_observation_sha256": digest.hexdigest(),
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
            "source_commit": "70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655",
            "seed_namespace": "public:c-time-binding-diagnostic", "trajectory_id": 0,
            "policy": "no bot, two ordinary VERSION commands followed by harness budget termination",
            "time_evidence": "engine-written xlogfile starttime from topten.c, never supplied to a policy",
        }
    finally:
        environment.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = probe()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
