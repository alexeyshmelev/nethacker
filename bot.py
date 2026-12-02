from __future__ import annotations

import importlib
import os
import tempfile
from pathlib import Path

_cache_root = Path(tempfile.gettempdir()) / "nethack_arena_submission_cache"
_cache_root.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("XDG_CACHE_HOME", str(_cache_root / "xdg"))
os.environ.setdefault("NUMBA_CACHE_DIR", str(_cache_root / "numba"))

import roles  # noqa: E402

# identity prefix -> specialist engine adapter (from daglar-dragomirov/nethacker@e29eb82, chosen there on held-out
# games): Healers on vlomshakov's engines, Samurai on daglar's v35. Every other identity plays the main engine, nhbot.
# Human Priests left PetrAnokhin's pf_pa for nhbot (eL1fe's spell bundle casts their healing): +0.053 +- 0.022 per game
# over 113 paired held-out games (ph0/ph1), in line with the hub's private seeds (dag25 0.260 vs pf_pa 0.228).
SPECIALISTS = {
    "hea-gno": "adapter_pf_hg",
    "hea-hum": "adapter_pf_hh",
    "sam": "adapter_pf_v35",
}


def _specialist(ident):
    if not ident or os.environ.get("NHBOT_NO_SPECIALISTS"):
        return None
    table = dict(SPECIALISTS)
    # dev runs: NHBOT_ROUTE='{"tou": "adapter_pf_v25"}' (an empty name routes to nhbot)
    if os.environ.get("NHBOT_ROUTE"):
        import json
        table.update(json.loads(os.environ["NHBOT_ROUTE"]))
    for prefix in sorted(table, key=len, reverse=True):
        if ident == prefix or ident.startswith(prefix + "-"):
            return table[prefix] or None
    return None


def _startup_command(name):
    # Import lazily so parsing/configuration tests do not require NLE.
    import nle.nethack as nh
    return tuple(nh.ACTIONS).index(getattr(nh.Command, name))


def _prompt_active(observation):
    try:
        flags = observation["misc"]
        return len(flags) != 3 or any(bool(flag) for flag in flags)
    except (KeyError, TypeError, ValueError):
        return True


class Bot:
    """Routes each identity to an engine: nhbot (an AutoAscend descendant) or a specialist."""

    def __init__(self) -> None:
        self._drivers = {}
        self._driver = None
        self._driver_module = None
        self._identity = None
        self._probe_phase = None
        self._probe_actions = 0
        self._reset_observation = None

    # A normal probe uses Ctrl-X then ESC. Bound recovery from an unexpected
    # initial prompt, missing menu, or stale observation before handing the
    # game to the existing main engine's prompt recovery.
    IDENTITY_PROBE_MAX_ACTIONS = 6

    def _get(self, module_name):
        if module_name not in self._drivers:
            self._drivers[module_name] = importlib.import_module(module_name).AutoAscendDriver()
        return self._drivers[module_name]

    def reset(self, initial_observation):
        ident = None
        try:
            ident = roles.identity(initial_observation)
        except Exception:  # noqa: BLE001
            pass
        self._identity = ident
        self._driver = None
        self._driver_module = None
        self._probe_actions = 0
        # Main-engine reset reads the original calendar notice to initialize
        # prayer luck. Keep that real observation through the public probe.
        self._reset_observation = {
            key: value.copy() if callable(getattr(value, "copy", None)) else value
            for key, value in initial_observation.items()
        }
        if roles.is_complete_identity(ident):
            self._activate(initial_observation)
        else:
            self._probe_phase = "prepare"

    def _activate(self, observation, *, allow_specialist=True):
        ident = self._identity
        module_name = (_specialist(ident) if allow_specialist else None) or "adapter"
        if module_name == "adapter":
            try:
                roles.apply(ident)
            except Exception:  # noqa: BLE001 -- a bad override must never cost the episode
                pass
        self._driver = self._get(module_name)
        self._driver_module = module_name
        self._probe_phase = None
        self._driver.reset(self._reset_observation if self._reset_observation is not None else observation)
        self._reset_observation = None

    def _probe_identity(self, observation):
        try:
            observed = roles.identity(observation)
        except Exception:  # noqa: BLE001
            observed = None
        if roles.is_complete_identity(observed) or self._identity is None:
            self._identity = observed
        prompt = _prompt_active(observation)
        if not prompt and (roles.is_complete_identity(self._identity) or self._probe_phase == "attributes"):
            self._activate(observation)
            return None
        if self._probe_actions >= self.IDENTITY_PROBE_MAX_ACTIONS:
            # Never initialize a specialist while still inside our menu.
            # The main engine has an existing bounded prompt/restart path.
            self._activate(observation, allow_specialist=not prompt)
            return None
        self._probe_actions += 1
        if prompt:
            return _startup_command("ESC")
        self._probe_phase = "attributes"
        return _startup_command("ATTRIBUTES")

    def act(self, observation):
        if self._driver is None:
            action = self._probe_identity(observation)
            if action is not None:
                return action
        return self._driver.act(observation)

    def close(self):
        for driver in self._drivers.values():
            driver.close()


def make_agent():
    return Bot()
