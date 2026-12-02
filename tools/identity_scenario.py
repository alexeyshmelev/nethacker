"""DEV-ONLY ordinary-game startup checks for every legal character identity.

The requested identity is given only to the fixture's environment constructor.
The production bot receives public observations and legal action indices. This
checks routing and turn cost, not progression or competitive performance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def run_identity_scenarios(identities=None, *, evaluation_id="ascension-foundation-development-v2",
                           trajectory_id=0, secret="public"):
    import nle
    import nle.nethack as nh
    from nethackers.arena.environment import make_environment
    from nethackers.arena.seeds import trajectory_spec
    from nethackers.hub.objectives import IDENTITIES
    import bot
    import roles

    if any(os.environ.get(key) for key in ("NHBOT_ROUTE", "NHBOT_NO_SPECIALISTS", "JF_ROLE_CFG")):
        raise ValueError("identity routing fixture requires no development routing/configuration overrides")
    selected = list(IDENTITIES if identities is None else identities)
    if not selected or any(identity not in IDENTITIES for identity in selected):
        raise ValueError("fixture requires legal identities from the pinned harness catalog")
    action_keys = tuple(int(action) for action in nh.ACTIONS)
    spec = trajectory_spec(secret, evaluation_id, trajectory_id)
    records = []
    for requested in selected:
        env = make_environment(10000, 1000, requested)
        agent = bot.make_agent()
        try:
            observation = env.reset(spec)
            first_turn = int(observation["blstats"][nh.NLE_BL_TIME])
            initial_message = bytes(observation["message"]).split(b"\0")[0].decode("latin1")
            initial_identity = roles.identity(observation)
            agent.reset(observation)
            probe_keys = []
            for _ in range(agent.IDENTITY_PROBE_MAX_ACTIONS + 2):
                action = agent.act(observation)
                if not 0 <= action < len(action_keys):
                    raise AssertionError(f"non-gameplay action index {action}")
                if agent._driver is not None:
                    first_engine_key = action_keys[action]
                    break
                probe_keys.append(action_keys[action])
                observation, _, terminated, truncated = env.step(action)
                if terminated or truncated:
                    raise AssertionError("ordinary identity probe ended the game")
            else:
                raise AssertionError("identity startup exceeded its action bound")
            expected = ("adapter_pf_hg" if requested.startswith("hea-gno-") else
                        "adapter_pf_hh" if requested.startswith("hea-hum-") else
                        "adapter_pf_v35" if requested.startswith("sam-") else "adapter")
            actual_module = type(agent._driver).__module__
            turn_cost = int(observation["blstats"][nh.NLE_BL_TIME]) - first_turn
            menu_closed = not any(bool(flag) for flag in observation["misc"])
            calendar_preserved = (getattr(agent._driver, "_initial_message", initial_message) == initial_message)
            if (agent._identity != requested or actual_module != expected or turn_cost != 0 or
                    not menu_closed or not calendar_preserved):
                raise AssertionError((requested, agent._identity, actual_module, expected,
                                      turn_cost, menu_closed, calendar_preserved))
            records.append({
                "requested_identity": requested, "initial_public_identity": initial_identity,
                "recovered_identity": agent._identity, "engine": actual_module,
                "expected_engine": expected, "startup_action_keycodes": probe_keys,
                "world_turns": turn_cost, "menu_closed_before_engine": menu_closed,
                "first_engine_action_keycode": first_engine_key,
                "initial_calendar_notice_preserved": calendar_preserved,
            })
        finally:
            agent.close()
            env.close()
    root = Path(__file__).resolve().parents[1]
    return {
        "schema": "nethacker.dev-identity-routing/v1", "benchmark_evaluation": False,
        "wizard_mode": False, "public_observations_only": True,
        "nle_version": nle.__version__, "evaluation_id": evaluation_id,
        "trajectory_id": trajectory_id, "seed_secret": secret,
        "identities_tested": len(records), "full_catalog": set(selected) == set(IDENTITIES),
        "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                          for name in ("roles.py", "bot.py")},
        "records": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-identities", action="store_true", required=True)
    parser.add_argument("--evaluation-id", default="ascension-foundation-development-v2")
    parser.add_argument("--trajectory-id", type=int, default=0)
    parser.add_argument("--secret", default="public")
    args = parser.parse_args()
    print(json.dumps(run_identity_scenarios(evaluation_id=args.evaluation_id,
                                            trajectory_id=args.trajectory_id, secret=args.secret), indent=2))
