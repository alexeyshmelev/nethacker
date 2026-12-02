"""DEV-ONLY Quest admission scenarios in the pinned NLE engine.

Wizard UI arranges character level, a prepared alignment history, Quest-home
placement, an empty fixture level and an adjacent peaceful copy of the leader. The duplicate
leader avoids automatic speech during navigation so explicit normal CHAT can
be tested. No engine internals are read or written. Normal farlook establishes
the leader's peacefulness. Only public observations reach QuestController.

The positive fixture tests CHAT, the full assignment pager, ordinary #overview
and the real downstairs gate. Wizard relocation supplies the stair position.
It does not test legal preparation, navigation, combat or Bell acquisition.

Reproduce the complete 29-scenario panel with the pinned runtime:
    python tools/quest_scenario.py --wizard-fixture --full-suite --seed 1001
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nethacker_core.observations import Screen, map_cursor
from nethacker_core.quest import (QUEST_ROLES, QuestController, QuestObservation,
                                 carries_bell, overview_popup_lines)
from tools.ritual_scenario import PUBLIC_KEYS, ScenarioError, WizardFixture


ROLE_OPTIONS = {
    "arc": ("Archeologist", "lawful"), "bar": ("Barbarian", "neutral"),
    "cav": ("Caveman", "lawful"), "hea": ("Healer", "neutral"),
    "kni": ("Knight", "lawful"), "mon": ("Monk", "lawful"),
    "pri": ("Priest", "lawful"), "ran": ("Ranger", "neutral"),
    "rog": ("Rogue", "chaotic"), "sam": ("Samurai", "lawful"),
    "tou": ("Tourist", "neutral"), "val": ("Valkyrie", "lawful"),
    "wiz": ("Wizard", "neutral"),
}
DIR_KEYS = {(-1, -1): "y", (0, -1): "k", (1, -1): "u", (-1, 0): "h",
            (1, 0): "l", (-1, 1): "b", (0, 1): "j", (1, 1): "n"}


class QuestFixture(WizardFixture):
    def __init__(self, role: str, seed: int):
        from nle import nethack
        from nle.env.base import NLE

        role_name, alignment = ROLE_OPTIONS[role]
        options = tuple(nethack.NETHACKOPTIONS) + (
            f"role:{role_name}", "race:human", f"align:{alignment}",
            "gender:female" if role == "val" else "gender:male",
            "!autopickup", "!implicit_uncursed",
        )
        self.environment = NLE(wizard=True, spawn_monsters=False,
            actions=tuple(range(256)), observation_keys=PUBLIC_KEYS,
            allow_all_yn_questions=True, allow_all_modes=True,
            max_episode_steps=12000, save_ttyrec_every=0,
            fix_moon_phase=True, options=options)
        self.environment.seed(seed, seed + 1, False, seed + 2)
        self.observation, _ = self.environment.reset()
        self.steps = 0
        self.role, self.seed = role, seed
        self.leader = QUEST_ROLES[role].leader
        self.peaceful_evidence = ""
        self.normal_keys: list[int] = []
        self.record_normal = False
        self.step(ord("@"))
        if "ON" in self.screen.message:
            self.step(ord("@"))
        if "OFF" not in self.screen.message:
            raise ScenarioError("fixture could not disable autopickup")

    def step(self, keycode: int) -> None:
        if getattr(self, "record_normal", False):
            from nle import nethack
            if keycode not in {int(key) for key in nethack.ACTIONS}:
                raise ScenarioError("policy phase attempted a wizard-only key")
            self.normal_keys.append(keycode)
        super().step(keycode)

    def drain_pages(self, limit: int = 60) -> str:
        # Enter does not advance full-screen (n of m) text pages. Space does.
        pages = []
        for _ in range(limit):
            pages.extend(self.screen.lines)
            if not self.screen.more:
                return "\n".join(pages)
            self.step(32)
        raise ScenarioError("fixture text pagination budget exhausted")

    def identify_all(self) -> None:
        self.step(9)
        self.step(9)
        self.drain_pages()

    def item(self, name: str):
        items = [item for item in self.screen.inventory if item.name == name]
        if len(items) != 1:
            raise ScenarioError(f"fixture item missing or ambiguous: {name}")
        return items[0]

    def put_on(self, name: str) -> None:
        item = self.item(name)
        self.step(ord("P"))
        if not self.screen.message.startswith("What do you want to put on?"):
            raise ScenarioError("put-on prompt was not observed")
        self.step(ord(item.letter))
        if self.screen.message.startswith("Which ring-finger"):
            self.step(ord("r"))
        self.drain_pages()

    def create_monster(self, specification: str) -> None:
        self.step(7)
        if "Create what kind of monster?" not in self.screen.message:
            raise ScenarioError("wizard monster creation prompt was not observed")
        self.text(specification + "\r")
        if self.screen.yn and "force " in self.screen.message:
            self.step(ord("y"))
        self.drain_pages()
        if self.screen.modal:
            raise ScenarioError("wizard creation did not finish")

    def monster_positions(self, name: str) -> list[tuple[int, int]]:
        from nle import nethack
        coordinates = []
        for y, row in enumerate(self.observation["glyphs"]):
            for x, glyph in enumerate(row):
                if nethack.glyph_is_monster(int(glyph)):
                    monster = nethack.permonst(nethack.glyph_to_mon(int(glyph)))
                    if monster.mname.casefold() == name.casefold():
                        coordinates.append((x, y))
        return coordinates

    def prepare_alignment_history(self) -> None:
        # ALIGNLIM = 10 + moves // 200. This is setup, not an alignment
        # estimator for the policy. Two hostile renegade watchmen each give
        # positive alignment through actual combat (makemon.c, mon.c).
        for name in ("uncursed ring of slow digestion", "uncursed amulet of reflection",
                     "uncursed wand of death (0:50)"):
            self.wish(name)
        self.identify_all()
        self.put_on("ring of slow digestion")
        self.put_on("amulet of reflection")
        while self.screen.turn < 2001:
            self.step(ord("."))
            self.drain_pages()
        for _ in range(2):
            self.create_monster("hostile watchman")
            for _ in range(8):
                positions = self.monster_positions("watchman")
                if not positions:
                    break
                x, y = positions[0]
                px, py = self.screen.position[2:]
                direction = DIR_KEYS.get((x - px, y - py))
                if direction is None:
                    raise ScenarioError("fixture watchman was not adjacent")
                wand = self.item("wand of death")
                self.step(ord("z"))
                if not self.screen.message.startswith("What do you want to zap?"):
                    raise ScenarioError("wand selection prompt was not observed")
                self.step(ord(wand.letter))
                if "In what direction?" not in self.screen.message:
                    raise ScenarioError("wand direction prompt was not observed")
                self.step(ord(direction))
                self.drain_pages()
            if self.monster_positions("watchman"):
                raise ScenarioError("fixture watchman survived setup budget")

    def goto_quest_home(self) -> None:
        self.step(22)
        if not self.screen.text_entry:
            raise ScenarioError("wizard level teleport prompt was not observed")
        self.text("?\r")
        pattern = re.compile(r"^\s*([a-zA-Z])\s+-\s+(?:\*\s*)?" +
                             re.escape(self.role.title()) + r"-strt:\s+\d+\s*$")
        for _ in range(10):
            matched = next((pattern.match(line) for line in self.screen.lines
                            if pattern.match(line)), None)
            if matched:
                self.step(ord(matched.group(1)))
                self.drain_pages()
                break
            if not self.screen.more:
                raise ScenarioError("Quest home missing from development teleport menu")
            self.step(32)
        if self.screen.position[:2] != (3, 1):
            raise ScenarioError("wizard setup did not arrive at Quest home")

    def clear_fixture_level(self) -> None:
        # read.c do_class_genocide() reserves '*' in wizard mode to remove
        # current monsters with mongone(), without killing the Quest leader
        # or changing the hero's alignment. This isolates the admission skill
        # from combat. It is never a normal policy action or allowed tactic.
        self.wish("blessed scroll of genocide")
        self.identify_all()
        scroll = self.item("scroll of genocide")
        self.step(ord("r"))
        if not self.screen.message.startswith("What do you want to read?"):
            raise ScenarioError("fixture genocide scroll prompt was not observed")
        self.step(ord(scroll.letter))
        self.drain_pages()
        if "What class of monsters do you wish to genocide?" not in self.screen.message:
            raise ScenarioError("fixture-only level-clear prompt was not observed")
        self.text("*\r")
        self.drain_pages()
        if "Eliminated " not in self.screen.message:
            raise ScenarioError("fixture level-clear command did not finish")

    def prepare(self, experience_level: int, sufficient_alignment: bool) -> str:
        self.step(ord("v"))
        version = self.screen.message
        self.drain_pages()
        self.text("#levelchange\r")
        if "To what experience level" not in self.screen.message:
            raise ScenarioError("wizard experience prompt was not observed")
        self.text(str(experience_level) + "\r")
        self.drain_pages()
        if sufficient_alignment:
            self.prepare_alignment_history()
        self.goto_quest_home()
        self.clear_fixture_level()
        # Creating a peaceful duplicate is fixture setup. makemon() updates
        # the role-specific leader ID. Original-level navigation is not tested.
        self.create_monster("peaceful " + self.leader)
        self.verify_peaceful_leader()
        return version

    def adjacent_leader(self) -> tuple[int, int]:
        px, py = self.screen.position[2:]
        positions = [position for position in self.monster_positions(self.leader)
                     if max(abs(position[0] - px), abs(position[1] - py)) == 1]
        if len(positions) != 1:
            raise ScenarioError("fixture requires one visible adjacent leader")
        return positions[0]

    def cursor_to(self, x: int, y: int) -> None:
        cy, cx = map_cursor(self.observation["tty_cursor"])
        self.text(("l" if x > cx else "h") * abs(x - cx))
        self.text(("j" if y > cy else "k") * abs(y - cy))

    def verify_peaceful_leader(self) -> None:
        x, y = self.adjacent_leader()
        self.step(ord(";"))
        if self.screen.message != "Pick an object.":
            raise ScenarioError("ordinary farlook cursor prompt was not observed")
        self.cursor_to(x, y)
        self.step(ord("."))
        text = self.screen.message
        if "peaceful " + self.leader not in text:
            raise ScenarioError(f"ordinary farlook did not confirm peaceful leader: {text}")
        self.peaceful_evidence = text
        self.drain_pages()

    def frame(self) -> QuestObservation:
        from nle import nethack
        b, screen = self.observation["blstats"], self.screen
        positions = self.monster_positions(self.leader)
        px, py = screen.position[2:]
        adjacent = any(max(abs(x - px), abs(y - py)) == 1 for x, y in positions)
        other_monsters = any(
            (x, y) != (px, py) and nethack.glyph_is_monster(int(glyph))
            and not nethack.glyph_is_pet(int(glyph))
            and nethack.permonst(nethack.glyph_to_mon(int(glyph))).mname != self.leader
            for y, row in enumerate(self.observation["glyphs"])
            for x, glyph in enumerate(row)
        )
        return QuestObservation(revision=self.steps, turn=screen.turn,
            position=screen.position, experience_level=int(b[nethack.NLE_BL_XP]),
            alignment=int(b[nethack.NLE_BL_ALIGN]), inventory=screen.inventory,
            hp=screen.hp, max_hp=int(b[nethack.NLE_BL_HPMAX]),
            conditions=screen.conditions, leader_visible=bool(positions),
            leader_adjacent=adjacent,
            leader_peaceful=bool(self.peaceful_evidence) and adjacent,
            hostiles_visible=other_monsters,
            modal=screen.modal, message=screen.message)

    def overview(self, controller: QuestController) -> list[str]:
        controller.begin_overview(self.frame())
        # Ctrl-O is overridden by wizwhere in wizard mode. Explicitly invoke
        # the ordinary public command rather than a debug topology view.
        self.text("#overview\r")
        pages = []
        for _ in range(60):
            screen = self.screen
            if screen.more:
                # Preserve columns. Small tty windows overlay the remembered
                # map, so text to their left is not part of the overview.
                rows = [bytes(row).decode("latin-1").rstrip("\x00")
                        for row in self.observation["tty_chars"]]
                lines = overview_popup_lines(rows)
                pages.extend(lines)
                controller.observe_overview(lines, self.steps, screen.turn,
                                            complete=False)
                self.step(32)
            else:
                controller.observe_overview((), self.steps, screen.turn, complete=True)
                return pages
        raise ScenarioError("normal overview pagination exceeded budget")

    def chat(self) -> str:
        x, y = self.adjacent_leader()
        px, py = self.screen.position[2:]
        self.text("#chat\r")
        if not self.screen.message.startswith("Talk to whom? (in what direction)"):
            raise ScenarioError("normal chat direction prompt was not observed")
        self.step(ord(DIR_KEYS[x - px, y - py]))
        text = self.drain_pages()
        if self.screen.modal:
            raise ScenarioError("normal leader interaction left an unexpected prompt")
        return text

    def place_at_downstairs(self) -> None:
        self.extended("wizmap")
        positions = [(x, y) for y, row in enumerate(self.observation["chars"])
                     for x, value in enumerate(row) if int(value) == ord(">")]
        if not positions:
            raise ScenarioError("development map did not expose a downstairs tile")
        x, y = positions[0]
        self.step(20)
        if "Where do you want to be teleported?" not in self.screen.message:
            raise ScenarioError("wizard controlled teleport prompt was not observed")
        self.cursor_to(x, y)
        self.step(ord("."))
        self.drain_pages()
        if self.screen.position[2:] != (x, y):
            raise ScenarioError("development teleport did not reach downstairs")
        self.step(ord(":"))
        if "There is a staircase down here." not in self.screen.message:
            raise ScenarioError("ordinary LOOK did not verify the downstairs tile")
        self.drain_pages()


class PublicQuestAgent:
    """The production QuestRoute command API backed by live public NLE frames.

    Navigation and the broad legacy update stack are outside this fixture.
    The route, its reply generator and the inherited TTY parser run unchanged.
    A development-only transport translation invokes ordinary #overview because
    wizard mode binds Ctrl-O to a different, privileged command.
    """

    def __init__(self, fixture: QuestFixture):
        from nhbot.agent import Agent
        from nethacker_core.legacy_quest import ROLE_CODES

        self.fixture = fixture
        self.character = SimpleNamespace(role=ROLE_CODES.index(fixture.role))
        self.inventory = SimpleNamespace(items_below_me=[])
        self.popup, self.single_popup = [], []
        self.single_message = fixture.screen.message
        self.actions, self.logs = [], []
        self.levels = {}
        self._find_marker = Agent._find_marker

    @property
    def _observation(self):
        return self.fixture.observation

    @property
    def last_observation(self):
        return self.fixture.observation

    @property
    def step_count(self):
        return self.fixture.steps

    @property
    def glyphs(self):
        return self.fixture.observation["glyphs"]

    @property
    def blstats(self):
        from nhbot.agent import BLStats
        return BLStats(*self.fixture.observation["blstats"])

    @property
    def monster_tracker(self):
        import nle.nethack as nh
        import numpy as np

        mask = np.array([[nh.glyph_is_monster(int(glyph)) for glyph in row]
                         for row in self.glyphs], dtype=bool)
        mask[self.blstats.y, self.blstats.x] = False
        peaceful = np.zeros_like(mask)
        if self.fixture.peaceful_evidence:
            for x, y in self.fixture.monster_positions(self.fixture.leader):
                peaceful[y, x] = True
        return SimpleNamespace(monster_mask=mask, peaceful_monster_mask=peaceful)

    def get_visible_monsters(self):
        import nle.nethack as nh
        import numpy as np

        tracker = self.monster_tracker
        return [(int(y), int(x)) for y, x in np.argwhere(
            tracker.monster_mask & ~tracker.peaceful_monster_mask)
            if not nh.glyph_is_pet(int(self.glyphs[y, x]))]

    def get_message_and_popup(self, observation):
        from nhbot.agent import Agent
        return Agent.get_message_and_popup(self, observation)

    def atom_operation(self):
        return nullcontext()

    @staticmethod
    def calc_direction(y, x, target_y, target_x):
        from nhbot.agent import Agent
        return Agent.calc_direction(y, x, target_y, target_x)

    def _dispatch(self, command):
        from nle.nethack import actions as A
        keycode = int(command) if isinstance(command, int) else ord(command)
        self.actions.append(keycode)
        if keycode == int(A.Command.OVERVIEW):
            self.fixture.text("#overview\r")
        else:
            self.fixture.step(keycode)
        message, popup, done = self.get_message_and_popup(self._observation)
        self.single_message, self.single_popup = message, popup
        self.popup.extend(popup)
        return done

    def step(self, command, replies=None):
        self.popup = []
        done = self._dispatch(command)
        if replies is not None:
            for reply in replies:
                done = self._dispatch(reply)
        # This is the legacy agent's ordinary popup drain, with a fixture cap.
        for _ in range(60):
            if done and not bool(self._observation["misc"][2]):
                return
            done = self._dispatch(32)
        raise ScenarioError("QuestRoute fixture exhausted its text-page budget")

    def current_level(self):
        import numpy as np
        from nhbot.glyph import SS

        key = self.blstats.dungeon_number, self.blstats.level_number
        if key not in self.levels:
            self.levels[key] = SimpleNamespace(
                key=lambda key=key: key, dungeon_number=key[0], level_number=key[1],
                objects=np.full(self.glyphs.shape, -1), stair_destination={})
        level = self.levels[key]
        # Direct LOOK supplies the terrain under the hero. The fixture never
        # invents a staircase or uses debug coordinates as policy evidence.
        if "There is a staircase down here." in self.fixture.screen.message:
            level.objects[self.blstats.y, self.blstats.x] = SS.S_dnstair
        return level

    def bfs(self):
        import numpy as np
        # The tested route starts next to the leader or directly on the stairs.
        # Mark no untested navigation route as reachable.
        distances = np.full(self.glyphs.shape, -1)
        distances[self.blstats.y, self.blstats.x] = 0
        return distances

    def log(self, message):
        self.logs.append(message)

    def search(self):
        raise ScenarioError("QuestRoute unexpectedly fell back to search")


def run_quest_route_scenario(role: str = "wiz", seed: int = 1001) -> dict[str, Any]:
    """Exercise the unchanged bridge against actual ordinary game commands."""
    from nethacker_core.legacy_quest import QuestRoute
    from nhbot import glyph as symbols
    from nle.nethack import actions as A

    fixture = QuestFixture(role, seed)
    try:
        version = fixture.prepare(14, sufficient_alignment=True)
        setup_steps = fixture.steps
        agent = PublicQuestAgent(fixture)
        route = QuestRoute(SimpleNamespace(agent=agent))
        route._symbols = symbols  # Static public glyph table, not engine state.
        fixture.record_normal = True
        for expected in ("overview", "chat", "overview"):
            route.plan_step()
            if not route.action_log or route.action_log[-1]["kind"] != expected:
                raise ScenarioError(f"QuestRoute did not execute expected {expected}")
            if fixture.screen.modal:
                raise ScenarioError(f"QuestRoute left a modal after {expected}")
            if expected == "chat" and route.controller.accepted:
                raise ScenarioError("QuestRoute inferred admission before ordinary overview")
        if not route.controller.accepted:
            raise ScenarioError("QuestRoute missed actual assignment evidence")

        fixture.record_normal = False
        fixture.place_at_downstairs()
        fixture.record_normal = True
        route.plan_step()
        if route.action_log[-1]["kind"] != "descend" or fixture.screen.position[:2] != (3, 2):
            raise ScenarioError("QuestRoute did not cross the real downstairs admission gate")
        if int(A.Command.CHAT) not in agent.actions or int(A.MiscDirection.DOWN) not in agent.actions:
            raise ScenarioError("QuestRoute did not issue ordinary CHAT and DOWN commands")
        return {
            "schema": "nethacker.dev-quest-route/v1", "dev_wizard_fixture": True,
            "benchmark_evaluation": False, "role": role, "seed": seed,
            "version": version, "setup_steps": setup_steps,
            "production_component": "nethacker_core.legacy_quest.QuestRoute.plan_step",
            "tty_parser": "nhbot.agent.Agent.get_message_and_popup",
            "adapter_scope": "public observations and command callbacks, not full Agent updates",
            "overview_transport": "ordinary #overview, because wizard Ctrl-O is wizwhere",
            "navigation_setup": "wizard relocation, followed by ordinary LOOK and production DOWN",
            "public_observations_only": True,
            "hidden_alignment_read_by_controller": False,
            "bridge_action_keycodes": agent.actions,
            "normal_engine_keycodes": fixture.normal_keys,
            "normal_policy_phase_keys_only": True,
            "admission_observed": route.controller.accepted,
            "admission_evidence": route.controller.admission_evidence,
            "admission_attempts": route.controller.admission_attempts,
            "action_log": route.action_log,
            "descended_to_quest_level_two": fixture.screen.position[:2] == (3, 2),
            "final_position": list(fixture.screen.position),
            "completion_modal": fixture.screen.modal,
        }
    finally:
        fixture.close()


def run_quest_scenario(role: str = "wiz", seed: int = 1001,
                       experience_level: int = 14) -> dict[str, Any]:
    fixture = QuestFixture(role, seed)
    try:
        eligible = experience_level >= 14
        version = fixture.prepare(experience_level, sufficient_alignment=eligible)
        setup_steps = fixture.steps
        controller = QuestController(role, fixture.frame().alignment)
        initial = controller.decide(fixture.frame())
        trace = [{"phase": "initial", "decision": initial.kind,
                  "turn": fixture.screen.turn, "position": fixture.screen.position}]
        fixture.record_normal = True
        if eligible:
            if initial.kind != "overview":
                raise ScenarioError(f"initial eligible decision was {initial.kind}")
            before = fixture.overview(controller)
            if controller.accepted:
                raise ScenarioError("fixture unexpectedly received admission before explicit CHAT")
            if controller.decide(fixture.frame()).kind != "chat":
                raise ScenarioError("prepared leader was not eligible for controller CHAT")
            controller.begin_chat(fixture.frame())
            dialogue = fixture.chat()
            if controller.accepted:
                raise ScenarioError("controller accepted CHAT return without overview evidence")
            pages = fixture.overview(controller)
            decision = controller.decide(fixture.frame())
            if not controller.accepted or decision.kind != "descend":
                raise ScenarioError(f"normal overview did not establish admission: {pages}")
            normal_admission_keys = list(fixture.normal_keys)
            # Navigation is deliberately arranged, not attributed to the skill.
            fixture.record_normal = False
            fixture.place_at_downstairs()
            fixture.record_normal = True
            fixture.step(ord(">"))
            fixture.drain_pages()
            descended = fixture.screen.position[:2] == (3, 2)
            if not descended:
                raise ScenarioError("real engine did not allow the admitted descent")
            final_decision = controller.decide(fixture.frame()).kind
        else:
            if initial.kind != "exit":
                raise ScenarioError("controller did not refuse underlevel admission")
            # The fixture probes the source rule with a normal CHAT anyway.
            # This deliberate negative probe is not a controller decision.
            dialogue = fixture.chat()
            pages, before, normal_admission_keys = [], [], list(fixture.normal_keys)
            descended = False
            if fixture.screen.position[0] == 3:
                raise ScenarioError("underlevel leader did not expel the character")
            final_decision = controller.decide(fixture.frame()).kind
        return {
            "schema": "nethacker.dev-quest/v1", "dev_wizard_fixture": True,
            "benchmark_evaluation": False, "role": role, "seed": seed,
            "experience_level": experience_level, "version": version,
            "setup_steps": setup_steps, "normal_admission_keycodes": normal_admission_keys,
            "normal_policy_phase_keys_only": True,
            "leader_placement": "wizard-created peaceful adjacent duplicate on Quest home",
            "combat_setup": "wizard-only level clear before leader creation",
            "leader_peacefulness_source": fixture.peaceful_evidence,
            "alignment_setup": "ordinary wait and two wizard-generated hostile watchmen killed"
                               if eligible else "not required for the XL13 negative probe",
            "hidden_alignment_read_by_controller": False,
            "initial_decision": initial.kind,
            "before_chat_overview": [line.strip() for line in before if "quest by" in line],
            "admission_observed": controller.accepted,
            "admission_evidence": controller.admission_evidence,
            "admission_attempts": controller.admission_attempts,
            "overview_evidence_lines": [line.strip() for line in pages if "quest by" in line],
            "descended_to_quest_level_two": descended,
            "final_position": list(fixture.screen.position),
            "final_decision": final_decision,
            "final_other_monsters_visible": fixture.frame().hostiles_visible,
            "completion_modal": fixture.screen.modal,
            "negative_probe_overrode_controller_exit": not eligible,
            "trace": trace,
        }
    finally:
        fixture.close()


def run_bell_pickup_scenario(seed: int = 1002) -> dict[str, Any]:
    """Test unique appearance and observed pickup, not nemesis acquisition."""
    fixture = QuestFixture("wiz", seed)
    try:
        fixture.wish("Bell of Opening")  # Allowed only in this wizard setup.
        bells = [item for item in fixture.screen.inventory
                 if item.name in ("silver bell", "Bell of Opening")]
        if len(bells) != 1:
            raise ScenarioError("fixture Bell was not observed")
        bell = bells[0]
        fixture.record_normal = True
        fixture.step(ord("d"))
        if not fixture.screen.message.startswith("What do you want to drop?"):
            raise ScenarioError("normal drop selection prompt was not observed")
        fixture.step(ord(bell.letter))
        fixture.drain_pages()
        if carries_bell(fixture.screen.inventory):
            raise ScenarioError("Bell remained carried after drop")
        fixture.step(ord(","))
        fixture.drain_pages()
        if not carries_bell(fixture.screen.inventory):
            raise ScenarioError("normal pickup did not recover Bell")
        recovered = next(item for item in fixture.screen.inventory
                         if item.name in ("silver bell", "Bell of Opening"))
        controller = QuestController("wiz", fixture.frame().alignment)
        decision = controller.decide(fixture.frame())
        return {"schema": "nethacker.dev-bell-pickup/v1", "dev_wizard_fixture": True,
                "benchmark_evaluation": False, "seed": seed,
                "bell_source": "wizard wish during setup, not legal acquisition",
                "observed_description": recovered.text,
                "observed_name": recovered.name, "observed_buc": recovered.buc.value,
                "observed_charges": recovered.charges,
                "normal_action_keycodes": fixture.normal_keys,
                "controller_decision": decision.kind,
                "completion_modal": fixture.screen.modal}
    finally:
        fixture.close()


def run_quest_suite(seed: int = 1001) -> dict[str, Any]:
    import nle

    return {
        "schema": "nethacker.dev-quest-suite/v1",
        "dev_wizard_fixture": True, "benchmark_evaluation": False,
        "nle_version": nle.__version__, "nethack_version": "3.6.7",
        "source_commit": "70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655",
        "seed": seed, "scenario_count": 29,
        "scope": "prepared admission, observed acceptance, actual descent, Bell pickup, production bridge",
        "limitations": [
            "wizard setup supplies experience, equipment, leader placement, empty home and stair relocation",
            "controller receives no hidden alignment values",
            "Bell is supplied by a wizard wish, not obtained from a nemesis",
            "bridge uses a public-observation adapter, not the full legacy Agent update stack",
            "one seed and one human identity per role, not every role/race/alignment combination",
            "not a legal full-game evaluation and not evidence of progression improvement",
        ],
        "prepared_admission": [run_quest_scenario(role, seed, 14) for role in ROLE_OPTIONS],
        "underlevel_rejection": [run_quest_scenario(role, seed, 13) for role in ("val", "wiz")],
        "production_bridge": [run_quest_route_scenario(role, seed) for role in ROLE_OPTIONS],
        "bell_pickup": run_bell_pickup_scenario(seed + 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wizard-fixture", action="store_true", required=True)
    parser.add_argument("--role", choices=tuple(ROLE_OPTIONS), default="wiz")
    parser.add_argument("--seed", type=int, default=1001)
    parser.add_argument("--experience-level", type=int, choices=(13, 14), default=14)
    parser.add_argument("--all-roles", action="store_true")
    parser.add_argument("--full-suite", action="store_true",
                        help="run all 13 roles, two rejections, all 13 bridge cases and Bell pickup")
    args = parser.parse_args()
    if args.full_suite:
        print(json.dumps(run_quest_suite(args.seed), indent=2))
        return
    roles = tuple(ROLE_OPTIONS) if args.all_roles else (args.role,)
    results = [run_quest_scenario(role, args.seed, args.experience_level) for role in roles]
    print(json.dumps({"scenarios": results}, indent=2))


if __name__ == "__main__":
    main()
