#!/usr/bin/env python3
"""Run a DEVELOPMENT DIAGNOSTIC under an explicitly frozen C time().

Example:
    python tools/with_frozen_time.py --epoch 1700000000 --build-dir /path/to/build \\
        -- python tools/run_native_panel.py ...

Only time() is intercepted. Python and native monotonic deadline clocks keep
advancing. The upstream harness and evaluated policy are not edited. This is
an altered local protocol and must not be reported as an official evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_interposer(build_dir: Path) -> dict:
    if platform.system() != "Linux":
        raise RuntimeError("this diagnostic launcher requires Linux LD_PRELOAD")
    compiler = shutil.which("cc")
    if compiler is None:
        raise RuntimeError("a C compiler is required to build the diagnostic shim")
    source = Path(__file__).with_name("frozen_time.c").resolve()
    source_hash = sha256(source)
    build_dir = build_dir.resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    library = build_dir / "libnethacker_frozen_time.so"
    descriptor, temporary_name = tempfile.mkstemp(prefix=".frozen-time-", suffix=".so", dir=build_dir)
    os.close(descriptor)
    temporary = Path(temporary_name)
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
             "-fvisibility=hidden", "-Wl,-z,relro,-z,now"]
    try:
        subprocess.run([compiler, *flags, str(source), "-o", str(temporary)], check=True)
        if sha256(source) != source_hash:
            raise RuntimeError("shim source changed during compilation")
        # A concurrent running diagnostic keeps its already loaded inode.
        os.replace(temporary, library)
    finally:
        temporary.unlink(missing_ok=True)
    return {
        "schema": "nethacker.c-time-interposer/v1", "development_only": True,
        "official_leaderboard_result": False,
        "source": str(source), "source_sha256": source_hash,
        "library": str(library), "library_sha256": sha256(library),
        "compiler": compiler,
        "compiler_version": subprocess.check_output([compiler, "--version"], text=True).splitlines()[0],
        "compiler_flags": flags,
        "intercepted_symbols": ["time"],
        "unmodified_clocks": ["clock_gettime", "gettimeofday", "CLOCK_MONOTONIC"],
        "epoch_environment_variable": "NETHACKER_FROZEN_EPOCH",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epoch", type=int, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("a command is required after --")
    if not -(1 << 63) <= args.epoch < (1 << 63):
        parser.error("epoch must fit a signed 64-bit time_t")
    metadata = build_interposer(args.build_dir)
    metadata["frozen_epoch"] = args.epoch
    metadata["command"] = command
    environment = os.environ.copy()
    prior_preload = environment.get("LD_PRELOAD", "")
    environment["LD_PRELOAD"] = metadata["library"] + (" " + prior_preload if prior_preload else "")
    environment["NETHACKER_FROZEN_EPOCH"] = str(args.epoch)
    environment["NETHACKER_TIME_SHIM_SOURCE"] = metadata["source"]
    environment["NETHACKER_TIME_SHIM_LIBRARY"] = metadata["library"]
    metadata["prior_ld_preload"] = prior_preload
    manifest = args.manifest or args.build_dir / "frozen-time-manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Development-only C time()={args.epoch}. Manifest: {manifest.resolve()}", file=sys.stderr)
    raise SystemExit(subprocess.run(command, env=environment).returncode)


if __name__ == "__main__":
    main()
