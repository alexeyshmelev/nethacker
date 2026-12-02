"""Quest execution shared by the inherited AutoAscend-family engines.

QuestRoute uses only the existing agent's public observation-derived state.
It reuses navigation and combat, but its admission evidence and command replies
are checked separately. No concrete vendored Item or Strategy class is imported.
"""
from __future__ import annotations

from functools import lru_cache
import importlib

import nle.nethack as nh
from nle.nethack import actions as A
import numpy as np

from .observations import InventoryEvidence, Screen, text_row
from .quest import BLOCKING_CONDITIONS, MIN_QUEST_LEVEL, QuestController, QuestObservation, carries_bell


ROLE_CODES = ("arc", "bar", "cav", "hea", "kni", "mon", "pri", "ran", "rog",
              "sam", "tou", "val", "wiz")
DIRECTIONS = {name.lower(): value for name, value in A.CompassDirection.__members__.items()}
CHAT_PROMPTS = ("Talk to whom? (in what direction)", "In what direction?")


@lru_cache(maxsize=1)
def bell_glyph() -> int:
    # This unique object's appearance is silver bell. Its type is not part of
    # the shuffled identities used by potions, scrolls and similar items.
    for index in range(nh.NUM_OBJECTS):
        if nh.objdescr.from_idx(index).oc_name == "Bell of Opening":
            return nh.GLYPH_OBJ_OFF + index
    raise RuntimeError("pinned object table has no Bell of Opening")


class QuestRoute:
    def __init__(self, dive):
        self.dive = dive
        self.agent = dive.agent
        self.controller: QuestController | None = None
        self.original_alignment: int | None = None
        self.action_log = []
        self._empty_bell_tiles = {}
        self._last_pickup = None
        self._symbols = None
        self._visits = 0
        self._last_departure_turn = None

    @property
    def visit_count(self) -> int:
        return self._visits

    def _raw(self):
        return getattr(self.agent, "_observation", None) or self.agent.last_observation

    def _initialize(self) -> bool:
        if getattr(self, "_restart_blocked", False):
            return False
        raw = self._raw()
        if raw is None or "blstats" not in raw:
            return False
        if self.original_alignment is None:
            self.original_alignment = int(raw["blstats"][26])
        if self.controller is None:
            role = getattr(self.agent.character, "role", None)
            if role is None or not 0 <= int(role) < len(ROLE_CODES):
                return False
            self.controller = QuestController(ROLE_CODES[int(role)], self.original_alignment)
        return True

    def _glyph_module(self):
        if self._symbols is None:
            package = self.agent.__class__.__module__.rsplit(".", 1)[0]
            self._symbols = importlib.import_module(package + ".glyph")
        return self._symbols

    def _leader_position(self):
        if self.controller is None:
            return None
        glyphs = self.agent.glyphs
        module = self._glyph_module()
        target = module.MON.from_name(self.controller.leader)
        positions = np.argwhere(glyphs == target)
        if not len(positions):
            return None
        y, x = self.agent.blstats.y, self.agent.blstats.x
        return tuple(map(int, min(positions, key=lambda p: max(abs(int(p[0]) - y),
                                                               abs(int(p[1]) - x)))))

    def observation(self) -> QuestObservation:
        if not self._initialize():
            raise RuntimeError("Quest route requires an initialized public character identity")
        raw = self._raw()
        screen = Screen.read(raw)
        bl = raw["blstats"]
        leader = self._leader_position() if int(bl[23]) == self.controller.quest_dnum else None
        adjacent = leader is not None and max(abs(leader[0] - int(bl[1])),
                                              abs(leader[1] - int(bl[0]))) == 1
        peaceful = bool(leader is not None and
                        self.agent.monster_tracker.peaceful_monster_mask[leader])
        hostiles = bool(self.agent.get_visible_monsters())
        return QuestObservation(int(self.agent.step_count), screen.turn, screen.position,
                                int(bl[18]), int(bl[26]), screen.inventory,
                                int(bl[10]), int(bl[11]), int(bl[25]),
                                leader is not None, adjacent, peaceful, hostiles,
                                screen.modal, screen.message)

    def update(self):
        """Capture starting alignment cheaply. Parse a full frame only for Quest."""
        if not self._initialize():
            return
        raw = self._raw()
        in_quest = int(raw["blstats"][23]) == self.controller.quest_dnum
        if getattr(self, "_restart_checkpoint", None) is not None:
            from .quest_checkpoint import resume_quest_observation
            resume_quest_observation(self, self.observation())
            return
        was_in_quest = (self.controller.last is not None and
                        self.controller.last.position[0] == self.controller.quest_dnum)
        if in_quest and not was_in_quest:
            self._visits += 1
        elif was_in_quest and not in_quest:
            self._last_departure_turn = int(raw["blstats"][20])
        if in_quest or was_in_quest:
            self.controller.observe(self.observation())

    def should_revisit(self) -> bool:
        """Permit a later known-portal visit, without pretending to navigate back.

        Underlevel first visits do not consume an admission request. Accepted
        campaigns may return after a cooldown, with at most three Quest visits
        in this episode. Failed admission still requires the stricter core retry
        gate. This predicate issues no game actions.
        """
        if not self._initialize():
            return False
        ctl = self.controller
        raw = self._raw()
        bl = raw["blstats"]
        if (int(bl[23]) == ctl.quest_dnum or int(bl[18]) < MIN_QUEST_LEVEL or
                int(bl[26]) != ctl.original_alignment or int(bl[25]) & BLOCKING_CONDITIONS or
                self._visits >= 3):
            return False
        observation = self.observation()
        if carries_bell(observation.inventory):
            return False
        if ctl.accepted:
            return (self._last_departure_turn is None or
                    observation.turn - self._last_departure_turn >= ctl.retry_turn_gap)
        return ctl._retry_allowed(observation)

    def _log(self, kind, reason):
        bl = self.agent.blstats
        row = {"kind": kind, "reason": reason, "turn": int(bl.time),
               "dungeon": int(bl.dungeon_number), "level": int(bl.level_number)}
        self.action_log.append(row)
        del self.action_log[:-256]
        self.agent.log(f"QUEST {kind}: {reason}")

    def _overview(self, observation):
        ctl, agent = self.controller, self.agent
        ctl.begin_overview(observation)
        try:
            with agent.atom_operation():
                # The inherited step method gathers and drains popup pages.
                # Inspect its aggregate before atom_operation triggers callbacks
                # that can replace agent.popup or change strategy.
                agent.step(A.Command.OVERVIEW)
                raw = self._raw()
                if any(bool(value) for value in raw["misc"]):
                    ctl.abort_overview()
                    agent.step(A.Command.ESC)
                    return
                lines = list(getattr(agent, "popup", ()) or ())
                lines.extend(text_row(row) for row in raw.get("tty_chars", ()))
                ctl.observe_overview(lines, int(agent.step_count), int(raw["blstats"][20]),
                                     complete=True)
        except BaseException:
            # A strategy preemption after successful observation must preserve
            # admission. Interrupted requests otherwise cannot remain pending.
            if ctl._overview_request is not None:
                ctl.abort_overview()
            raise

    def _chat(self, observation):
        ctl, agent = self.controller, self.agent
        position = self._leader_position()
        if position is None:
            return
        ctl.begin_chat(observation)
        start = observation.position

        def replies():
            # A direction is sent only at the observed chat-direction question.
            # Never answer the wizard-only alignment adjust prompt or a generic
            # yes/no question. This also handles a refused CHAT without a prompt.
            message = agent.single_message
            raw = self._raw()
            bl = raw["blstats"]
            if (int(bl[23]), int(bl[24]), int(bl[0]), int(bl[1])) != start:
                return
            if any(message.startswith(prompt) for prompt in CHAT_PROMPTS):
                current = self._leader_position()
                if current != position or not agent.monster_tracker.peaceful_monster_mask[position]:
                    yield A.Command.ESC
                    return
                direction = agent.calc_direction(int(bl[1]), int(bl[0]), *position)
                yield DIRECTIONS[direction]
                # Keep the transaction in control through dialogue pages. A
                # later unexpected question must not reach the legacy generic
                # yes-handler, including wizard-only fixture prompts.
                for _ in range(32):
                    current_raw = self._raw()
                    misc = current_raw["misc"]
                    if bool(misc[0]) or bool(misc[1]):
                        yield A.Command.ESC
                        return
                    _, _, done = agent.get_message_and_popup(current_raw)
                    if bool(misc[2]) or not done:
                        yield A.TextCharacters.SPACE
                        continue
                    return
                yield A.Command.ESC
                return
            if bool(raw["misc"][0]) or bool(raw["misc"][1]):
                yield A.Command.ESC

        with agent.atom_operation():
            agent.step(A.Command.CHAT, replies())

    def _explore(self, *, home=False, upward=False):
        agent = self.agent
        key = agent.current_level().key()
        turn, steps = int(agent.blstats.time), int(agent.step_count)

        def stop():
            if agent.current_level().key() != key:
                return True
            if int(agent.blstats.time) - turn >= 40 or int(agent.step_count) - steps >= 160:
                return True
            distances = agent.bfs()
            if home:
                leader = self._leader_position()
                if leader is not None and any(distances[p] >= 0 for p in agent.neighbors(*leader)):
                    return True
            elif any(distances[p] >= 0 and not agent.monster_tracker.monster_mask[p]
                     for p in self._stairs_positions(upward)):
                return True
            return any(distances[p] >= 0 and not agent.monster_tracker.monster_mask[p]
                       for p in self._bell_positions())

        if not self.dive.exploration(None).until(agent, stop).run(return_condition=True):
            agent.search()

    def _stairs_positions(self, upward=False):
        agent = self.agent
        level = agent.current_level()
        group = self._glyph_module().G.STAIR_UP if upward else self._glyph_module().G.STAIR_DOWN
        positions = {tuple(map(int, p)) for p in np.argwhere(np.isin(level.objects, tuple(group)))}
        # A staircase hidden by the hero or an item remains known by a previously
        # observed destination. Never infer a portal or a reverse transition.
        for position, destination in level.stair_destination.items():
            if destination is None:
                continue
            target, _ = destination
            delta = -1 if upward else 1
            if target == (level.dungeon_number, level.level_number + delta):
                positions.add(tuple(map(int, position)))
        return sorted(positions)

    def _stairs(self, upward=False):
        agent = self.agent
        positions = self._stairs_positions(upward)
        pos = (int(agent.blstats.y), int(agent.blstats.x))
        if pos in positions:
            old_level = agent.current_level()
            with agent.atom_operation():
                # agent.move asserts that descent succeeded. Quest admission
                # can be revoked by hidden alignment changes, so observe refusal
                # instead of turning that ordinary game outcome into a panic.
                agent.step(A.MiscDirection.UP if upward else A.MiscDirection.DOWN)
                current_level = agent.current_level()
                if current_level.key() != old_level.key():
                    arrived = (int(agent.blstats.y), int(agent.blstats.x))
                    old_level.stair_destination[pos] = (current_level.key(), arrived)
                    current_level.stair_destination[arrived] = (old_level.key(), pos)
            return
        distances = agent.bfs()
        reachable = [p for p in positions if distances[p] >= 0 and
                     not agent.monster_tracker.monster_mask[p]]
        if reachable:
            target = min(reachable, key=lambda p: distances[p])
            start_key = agent.current_level().key()
            agent.go_to(*target, max_steps=8, callback=lambda:
                        agent.current_level().key() != start_key or bool(agent.get_visible_monsters()))
            return
        self._explore(upward=upward)

    @staticmethod
    def _item_is_bell(item):
        text = getattr(item, "text", "")
        return bool(text and carries_bell((InventoryEvidence.parse("a", text),)))

    def _bell_positions(self):
        level, agent = self.agent.current_level(), self.agent
        now = int(agent.blstats.time)
        positions = []
        for y, x in np.argwhere(agent.glyphs == bell_glyph()):
            pos = int(y), int(x)
            if self._empty_bell_tiles.get((level.key(), pos), -1) > now:
                continue
            positions.append(pos)
        return positions

    def _recover_bell(self):
        agent = self.agent
        here = (agent.current_level().key(), (int(agent.blstats.y), int(agent.blstats.x)))
        for item in agent.inventory.items_below_me or ():
            if self._item_is_bell(item) and getattr(item, "shop_status", None) == 0:
                attempt = (here, int(agent.blstats.time))
                if self._last_pickup == attempt:
                    return False
                self._last_pickup = attempt
                self._log("pickup_bell", "unique silver bell observed on the current square")
                agent.inventory.pickup([item])
                return True
        targets = self._bell_positions()
        pos = here[1]
        if pos in targets:
            # The known map symbol can be stale. Refresh ordinary floor evidence
            # once, then defer that square if no obtainable Bell is actually there.
            agent.inventory.get_items_below_me()
            for item in agent.inventory.items_below_me or ():
                if self._item_is_bell(item) and getattr(item, "shop_status", None) == 0:
                    agent.inventory.pickup([item])
                    return True
            self._empty_bell_tiles[here] = int(agent.blstats.time) + 200
        distance = agent.bfs()
        reachable = [p for p in targets if p != pos and distance[p] >= 0 and
                     not agent.monster_tracker.monster_mask[p]]
        if reachable:
            target = min(reachable, key=lambda p: distance[p])
            key = agent.current_level().key()
            self._log("approach_bell", "reachable unique Bell symbol observed")
            agent.go_to(*target, max_steps=8, callback=lambda:
                        agent.current_level().key() != key or bool(agent.get_visible_monsters()))
            return True
        return False

    def plan_step(self):
        self.update()
        if getattr(self, "_restart_blocked", False):
            # Unknown starting alignment/visit context permits an exit, never
            # a new admission request with a replenished counter.
            raw = self._raw()
            if raw is None:
                return
            misc = raw.get("misc", ())
            if len(misc) != 3 or any(bool(flag) for flag in misc):
                with self.agent.atom_operation():
                    self.agent.step(A.TextCharacters.SPACE if len(misc) == 3 and bool(misc[2])
                                    else A.Command.ESC)
                return
            bl = raw["blstats"]
            if (int(bl[10]) <= 0 or int(bl[25]) & BLOCKING_CONDITIONS or
                    self.agent.get_visible_monsters()):
                if not self.agent.emergency_strategy().run(return_condition=True) and \
                        not self.agent.fight2().run(return_condition=True):
                    self.agent.search()
                return
            if int(bl[23]) == 3:
                if int(raw["blstats"][24]) == 1:
                    self.dive.leave_quest()
                else:
                    self._stairs(upward=True)
            return
        if self.controller is None:
            self.agent.search()
            return
        observation = self.observation()
        if observation.position[0] != self.controller.quest_dnum:
            return
        decision = self.controller.decide(observation)
        self._log(decision.kind, decision.reason)
        agent = self.agent
        if decision.kind == "defer":
            if observation.modal:
                with agent.atom_operation():
                    agent.step(A.TextCharacters.SPACE if bool(self._raw()["misc"][2]) else A.Command.ESC)
                return
            if not agent.emergency_strategy().run(return_condition=True) and \
                    not agent.fight2().run(return_condition=True):
                agent.search()
            return
        if not carries_bell(observation.inventory):
            before_recovery = int(agent.step_count)
            if self._recover_bell() or int(agent.step_count) != before_recovery:
                # Even a failed floor inspection can consume input steps and
                # invoke updates. Never start the next transaction with the
                # earlier observation after such an inspection.
                return
        if decision.kind == "overview":
            self._overview(observation)
        elif decision.kind == "chat":
            self._chat(observation)
        elif decision.kind == "exit":
            self.dive.leave_quest()
        elif decision.kind == "ascend":
            self._stairs(upward=True)
        elif decision.kind == "descend":
            self._stairs()
        elif decision.kind == "explore_home":
            self._explore(home=True)
        elif decision.kind == "approach_leader":
            target = self._leader_position()
            if target is not None and any(agent.bfs()[p] >= 0 for p in agent.neighbors(*target)):
                key = agent.current_level().key()
                agent.go_to(*target, stop_one_before=True, max_steps=8, callback=lambda:
                            agent.current_level().key() != key or bool(agent.get_visible_monsters()))
            else:
                self._explore(home=True)
        elif decision.kind == "explore_quest":
            # The engine enforces Quest floor restrictions. Progress uses actual
            # observed stairs instead of depth digging through unseen terrain.
            self._stairs()
        else:
            agent.search()
