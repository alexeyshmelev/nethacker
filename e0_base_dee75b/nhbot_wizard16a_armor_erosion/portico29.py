"""A short Castle fallback for stranded, healthy divers.

Use a non-destructive opener from dry land first. Only the instrument
puzzle needs the bank. Hand ordinary fighting back to the main policy.
"""
import re

import nle.nethack as nh

from . import castle_power, castle_treasury, jf_config, mission, power, power_route
from . import portico_tune29 as lock
from .castle_front import FrontDoor, SPAN, PORTCULLIS, ZAP_SPOT, SOLDIER_NAMES, THRONE_ROOM, TOWER_ORDER
from .castle_logic import map_char, to_bot, to_map, WEST_COURTYARD
from .glyph import G, SS, MON
from .item import Item
from .strategy import Strategy

BANK = ((4, 7), (4, 9))
BRIDGE = (SPAN, PORTCULLIS)
DOWN = (SS.S_hodbridge, SS.S_vodbridge)
UP = (SS.S_hcdbridge, SS.S_vcdbridge)
DRY = (SS.S_room, SS.S_ice)
TOOLS = {"wooden flute", "magic flute", "tooled horn", "frost horn", "fire horn",
         "wooden harp", "magic harp", "bugle"}
LIMIT = 420


def dist(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def personal(item):
    return item.shop_status == Item.NOT_SHOP and item.status != Item.CURSED


class Gate(FrontDoor):
    def __init__(self, dive):
        super().__init__(dive)
        self.start = self.agent.blstats.time
        self.n = self.cycles = self.wait = self.notes = 0
        self.pool = None
        self.learned = self.failed = self.span_filled = False
        self.loot = castle_treasury.TreasuryState(self.start, self.agent.step_count)

    def _log(self, msg):
        self.agent.log("PORTICO " + msg)

    def _busy(self, p):
        if p == self._pos():
            return False
        y, x = to_bot(*p)
        if not (0 <= y < self.agent.glyphs.shape[0] and 0 <= x < self.agent.glyphs.shape[1]):
            return False
        return (self._monster_at(p) or self._glyph(p) in G.INVISIBLE_MON or self._glyph(p) in G.PETS
                or self.agent.monster_tracker.peaceful_monster_mask[to_bot(*p)])

    def _nearby(self, p, omit=()):
        x, y = p
        return any((i, j) not in omit and self._busy((i, j))
                   for i in range(x-1, x+2) for j in range(y-1, y+2))

    def _passable(self, p):
        lv = self.agent.current_level()
        q = to_bot(*p)
        return (0 <= q[0] < lv.objects.shape[0] and 0 <= q[1] < lv.objects.shape[1]
                and not (lv.shop[q] or lv.shop_interior[q] or self._busy(p) or self._boulder(p))
                and self._glyph(p) not in G.TRAPS and self._sym(p) not in G.TRAPS
                and self._glyph(p) not in (SS.S_water, SS.S_pool, SS.S_lava))

    def _walkable(self, p):
        if not self._passable(p):
            return False
        if p in BRIDGE:
            return self.opened and self._glyph(PORTCULLIS) not in UP
        return map_char(*p) != "}" and super()._walkable(p)

    def _go(self, p, why):
        path = self._path(self._pos(), p)
        if not path or not self._walkable(path[0]):
            return False
        a, b = self.agent, self.agent.blstats
        self._set_state(why)
        with a.atom_operation():
            a.direction(a.calc_direction(b.y, b.x, *to_bot(*path[0])))
        return True

    def _attack(self, m):
        return False

    def _attack_at(self, p):
        return False

    def _zap_door(self, direction):
        return False

    def _walk_dir(self, direction, why):
        x, y = self._pos()
        dx, dy = {"e": (1, 0), "w": (-1, 0), "s": (0, 1), "n": (0, -1)}[direction]
        q = x+dx, y+dy
        if not self._passable(q) or self.tries["kick", q] >= 5:
            return False
        if not self._walkable(q) and self._glyph(q) not in G.DOOR_CLOSED:
            return False
        return super()._walk_dir(direction, why)

    def _wand(self, name, reserve=False):
        if not jf_config.LATE_FIXES:
            return None
        for i in self.agent.inventory.items:
            if (i.is_wand() and personal(i) and i.is_unambiguous() and i.object.name == name
                    and not power._empty(self.agent, i)):
                if not reserve or re.search(r"\(\d+:[1-9]\d*\)", i.text or ""):
                    return i
        return None

    def _spell(self, name, cost):
        a = self.agent
        return (getattr(jf_config, "FB_SANITY", False) and a.character.known_spells.get(name)
                and a.character.spell_fail_chance.get(name, 1) <= 0.25
                and a.blstats.energy >= cost and a.blstats.time >= getattr(a, "_cast_refused_until", -1)
                and self.tries[name] < self.cycles + 2)

    def _music(self):
        a, b = self.agent, self.agent.blstats
        if self.failed or b.hitpoints < 45 or self._hp_frac() < 0.75 or not a.can_engrave():
            return None
        return next((i for i in a.inventory.items
                     if i.category == nh.TOOL_CLASS and personal(i) and i.objs
                     and all(getattr(o, "name", "") in TOOLS for o in i.objs)), None)

    def _source(self):
        a = self.agent
        wand = self._wand("opening")
        if wand is not None and self.tries["opening"] < self.cycles+2:
            return "opening", wand
        if self._spell("knock", 5):
            return "knock", None
        if self.learned and (it := self._music()) is not None:
            return "play", it
        if jf_config.LATE_FIXES:
            for i in a.inventory.items:
                if (i.is_wand() and personal(i) and len(i.glyphs) == 1 and not i.is_unambiguous()
                        and not power._empty(a, i) and not self.tries["silent", i.glyphs[0]]):
                    names = {o.name for o in i.objs}
                    if "opening" in names and names.issubset(a.inventory._SILENT_ENGRAVE_WANDS):
                        return "silent", i
        if a.can_engrave() and self.tries["test"] < 2:
            for i in castle_power._untested_wands(a):
                if personal(i) and not power._empty(a, i) and not self.tries["test", i.glyphs[0]]:
                    return "test", i
        if (instrument := self._music()) is not None:
            return "play", instrument
        wand = self._wand("striking")
        if (wand is not None and self.tries["striking"] < 2) or self._spell("force bolt", 5):
            if self.span_filled or self._glyph(SPAN) in DRY:
                if wand is not None and self.tries["striking"] < 2:
                    return "striking", wand
                return "force bolt", None
            if self.tries["fill"] < 30 and (plan := self._plan_push()) and len(plan) <= 10:
                return "fill", plan
        return None

    def _visible(self):
        # The Castle deliberately marks the bank forbidden. The normal
        # monster iterator hides anyone without a BFS-reachable neighbour,
        # including a soldier plainly visible on the lowered drawbridge.
        # Require a current NLE monster glyph and the hostile tracker mask.
        a = self.agent
        monsters = list(a.get_visible_monsters())
        raw = a.last_observation.get("glyphs")
        if raw is None or self._pos() not in BANK + (ZAP_SPOT,) or not (self.opened or self._open_now()):
            return monsters
        seen = {(m[1], m[2]) for m in monsters}
        tracker = a.monster_tracker
        for mx in range(5, 10):
            for my in range(5, 12):
                if mx <= 6 and my != 8:
                    continue
                q = to_bot(mx, my)
                g = int(raw[q])
                if (q in seen or g != a.glyphs[q] or g not in G.MONS or nh.glyph_is_pet(g)
                        or not tracker.monster_mask[q] or tracker.peaceful_monster_mask[q]):
                    continue
                mon = MON.permonst(g)
                if mon.mname in SOLDIER_NAMES:
                    monsters.append((-1, q[0], q[1], mon, g))
        return monsters

    def _close(self):
        """Close only on a visible hostile soldier. A changing glyph cancels the attempt."""
        if self.cycles >= 3 or self.tries["close"] > self.cycles:
            return None
        a, p = self.agent, self._pos()
        targets = {to_map(y, x): g for _, y, x, m, g in self._visible()
                   if getattr(m, "mname", "") in SOLDIER_NAMES}
        occupied = [q for q in BRIDGE if self._busy(q)]
        if not occupied or self._nearby(p, BRIDGE):
            return None
        tracker = a.monster_tracker
        for q in occupied:
            g = self._glyph(q)
            if (g not in G.MONS or g in G.PETS or nh.glyph_is_pet(int(g))
                    or not tracker.monster_mask[to_bot(*q)] or tracker.peaceful_monster_mask[to_bot(*q)]
                    or targets.get(q) != g or MON.permonst(int(g)).mname not in SOLDIER_NAMES):
                return None
        if p in BANK and self.learned and self._engraved() and (it := self._music()) is not None:
            return "play", it
        if p == ZAP_SPOT and (self._wand("opening", True) is not None or self._spell("knock", 15)):
            if (wand := self._wand("locking")) is not None:
                return "locking", wand
            if self._spell("wizard lock", 10):
                return "wizard lock", None
        return None

    def _open_now(self):
        gate, span = self._glyph(PORTCULLIS), self._glyph(SPAN)
        return gate not in UP and (span in DOWN or (gate == SS.S_ndoor and span in DRY))

    def _plan(self):
        a, d, p = self.agent, self.dive, self._pos()
        b, c, prop = a.blstats, d.castle, a.character.prop
        if (self.n >= LIMIT or b.time-self.start > 700 or not self.on_castle()
                or not c.given_up or not d.diving or d.rescue or a.resumed_game or not 25 <= b.depth <= 29
                or b.dungeon_number != 0 or prop.polymorph or prop.blind or prop.hallu
                or prop.stoned or prop.confusion or prop.stun or b.prop_mask or a.in_pit()
                or a.hands_welded() or b.carrying_capacity > 1 or c._floating()
                or d._deep_on_scare() or d._scare_spot == (a.current_level().key(), (b.y, b.x))
                or not mission.can_use_route(a) or power_route._wish_route_pending(a)
                or power_route._jump_ready(a) or any(castle_treasury._is_wishing(i) for i in a.inventory.items)
                or c._cold_source() is not None or c._plan()):
            return None
        if not self.done or p[0] >= 7:
            from . import valley29
            route = valley29.plan(self)
            if route is False:
                return None
            if route is not None:
                return "valley29", route
        if self.done:
            return None
        if not self.n and not (p in WEST_COURTYARD or p[0] < 0):
            return None
        at_bank = p in WEST_COURTYARD and p[0] == 4
        hurt = d.shot_recently() or a._hurt_recently(3)
        if self.n and (at_bank or p in BRIDGE):
            msg = a.message or ""
            if "swings itself around you" in msg or "cannot escape from" in msg:
                return "release", None
            if at_bank and (hurt or self.failed) and self._walkable(ZAP_SPOT):
                return "withdraw", None
        if (b.hitpoints < 38 or self._hp_frac() < 0.60 or b.experience_level < 6
                or b.armor_class > 3 or b.hunger_state >= 2 or hurt):
            return None
        monsters = self._visible()
        if any(m.mname == "minotaur" and dist(p, to_map(y, x)) <= 4 for _, y, x, m, _ in monsters):
            return None
        if self.phase == "wand" or p in THRONE_ROOM:
            return None if self._nearby(p) or self.loot.done else ("tower", None)
        if self.opened or self._open_now():
            if p in BANK or p == ZAP_SPOT:
                if (action := self._close()) is not None:
                    return "close", action
                if any(self._busy(q) for q in BRIDGE) or self._nearby(p):
                    if at_bank and self._walkable(ZAP_SPOT):
                        return "withdraw", None
                    return None
                if self.wait < 2 and self.cycles < 3 and self.tries["close"] == self.cycles:
                    if ((p in BANK and self.learned and self._engraved() and self._music() is not None)
                            or (p == ZAP_SPOT and self._wand("opening", True) is not None
                                and self._wand("locking") is not None)):
                        if any(dist(to_map(y, x), PORTCULLIS) <= 3 and m.mname in SOLDIER_NAMES
                               for _, y, x, m, _ in monsters):
                            return "watch", None
            if self._nearby(p) or self._glyph(PORTCULLIS) in UP:
                if at_bank and self.n and self._walkable(ZAP_SPOT):
                    return "withdraw", None
                return None
            if p[0] < 4:
                return ("cross", None) if p == ZAP_SPOT else ("stage", None)
            if p in BANK or p in BRIDGE or p == (4, 8):
                return "cross", None
            if p[1] == 8 and 7 <= p[0] < 27:
                return "hall", None
            return None
        if self._nearby(p) or any(dist(p, to_map(y, x)) <= 2 for _, y, x, m, _ in monsters):
            return ("withdraw", None) if at_bank and self.n and self._walkable(ZAP_SPOT) else None
        if p[0] >= 0 and p not in WEST_COURTYARD:
            return None
        action = self._source()
        if action is None:
            return ("withdraw", None) if at_bank and self.n and self._walkable(ZAP_SPOT) else None
        kind, it = action
        if kind == "fill":
            return action
        if p != ZAP_SPOT and not (kind == "play" and p in BANK):
            return "stage", None
        if kind == "test":
            return action if not a.inventory.engraving_below_me else None
        if (self._glyph(PORTCULLIS) not in UP
                or any(self._busy(q) or self._boulder(q) for q in ((4, 8), SPAN, PORTCULLIS))):
            return None
        if kind == "play":
            if p == ZAP_SPOT:
                return next((("bank", q) for q in BANK if self._walkable(q) and not self._nearby(q)), None)
            if not self._engraved():
                if self.tries["mark"] >= 2:
                    return "withdraw", None
                return "mark", None
        return "open", action

    def _operate(self, closing, action):
        a = self.agent
        kind, item = action
        self.tries[kind] += 1
        self._log(("raise " if closing else "lower ") + kind)
        if closing:
            self.tries["close"] += 1
        if kind == "play":
            if self.pool is None:
                self.pool = lock.possibilities()
            code = None if self.learned else lock.choose(self.pool)
            self.notes += not self.learned
            sent = lock.play(a, item, code)
        elif item is None:
            a.cast(kind, (0, 1))
        else:
            if kind == "silent":
                self.tries["silent", item.glyphs[0]] += 1
            a.zap(item, "e")
        msg = (a.message or "").lower()
        raised = self._glyph(PORTCULLIS) in UP or any(s in msg for s in (
            "drawbridge coming up", "drawbridge going up", "chains rattling and gears turning"))
        lowered = self._open_now() or any(s in msg for s in (
            "drawbridge coming down", "drawbridge going down", "gears turning and chains rattling"))
        if closing:
            if raised and not lowered:
                self.opened = False
                self.cycles += 1
                self._log(f"raised cycle={self.cycles} xp_level={a.blstats.experience_level}")
            return True
        if lowered and not raised:
            self.opened = True
            self.wait = 0
            self.learned |= kind == "play"
            self._mile("lowered", kind)
        elif kind == "play":
            result = lock.feedback(a.message or "")
            if sent == "trial" and result is not None and self.notes < lock.LIMIT:
                self.pool = [p for p in self.pool if lock.score(p, code) == result]
                self.failed = not self.pool
            else:
                self.failed = True
        return True

    def _chest_step(self):
        if self._pos() not in castle_treasury.TOWERS or self.agent.inventory.items.free_slots() < 1:
            return False
        state = self.loot
        if not castle_treasury._inspect(self.dive.castle, state):
            return False
        if self._pos() in state.visited:
            self.tower_i += 1
        if state.acquired:
            self._mile("wand_taken")
        return True

    def _tower(self):
        self.phase = "wand"
        self._mile("throne")
        state = self.loot
        if state.acquired:
            return castle_treasury._identify_acquired(self.dive.castle, state)
        target, state.kick_target = state.kick_target, None
        if (target is not None and target in castle_treasury.TOWERS
                and dist(target, self._pos()) == 1 and not self._busy(target)):
            self.agent.kick(*to_bot(*target))
            return True
        for _ in TOWER_ORDER:
            before = self.tower_i
            if not self._wand_step():
                return False
            if before == self.tower_i or state.acquired or state.done:
                return True
        return False

    def _perform(self, plan):
        a, c, p = self.agent, self.dive.castle, self._pos()
        self.n += 1
        kind, data = plan
        self._mile("start", kind)
        if kind == "valley29":
            from . import valley29
            return valley29.act(self, data)
        if kind == "release":
            return self._held_escape()
        if kind == "withdraw":
            self._stop("leave the bank")
            return self._go(ZAP_SPOT, "withdraw")
        if kind == "stage":
            if p[0] < 0 and self.dive.digging_tool() is not None:
                row = max(7, min(9, p[1]))
                nxt = (p[0], p[1]+(1 if row > p[1] else -1)) if p[1] != row else (p[0]+1, row)
                return self._passable(nxt) and c._dig_toward((0, row))
            return self._go(ZAP_SPOT, "stage")
        if kind == "test":
            self.tries["test"] += 1
            self.tries["test", data.glyphs[0]] += 1
            castle_power._engrave_test(c, data)
            return True
        if kind == "fill":
            self.tries["fill"] += 1
            q, delta = data[0]
            target = q[0]+delta[0], q[1]+delta[1]
            return not self._busy(q) and not self._busy(target) and self._push_step(data)
        if kind == "bank":
            return self._go(data, "tune stance")
        if kind == "mark":
            self.tries["mark"] += 1
            a.engrave("Elbereth")
            return True
        if kind in ("open", "close"):
            return self._operate(kind == "close", data)
        if kind == "watch":
            self.wait += 1
            a.search()
            return True
        if kind == "cross":
            self.opened = True
            dest = (4, 8) if p in BANK or p == ZAP_SPOT else (p[0]+1, 8)
            if (not self._walkable(dest) or self._nearby(dest)
                    or (p[0] <= 4 and not all(self._walkable(q) for q in BRIDGE))):
                if p in BANK and self._walkable(ZAP_SPOT):
                    return self._perform(("withdraw", None))
                return False
            self._mile("cross")
            return self._go(dest, "cross")
        if kind == "hall":
            self._mile("inside")
            return self._walk_dir("e", "hall")
        if kind == "tower":
            return self._tower()
        return False


def strategy(front):
    d = front.dive

    def run():
        if not d.castle.given_up or not front.on_castle():
            yield False
            return
        gate = getattr(d, "_portico29", None) or Gate(d)
        plan = gate._plan()
        if not plan:
            yield False
            return
        yield True
        d._portico29 = gate
        while plan:
            before = gate.agent.step_count
            if not gate._perform(plan) or gate.agent.step_count <= before:
                gate._stop("blocked " + plan[0])
                return
            plan = gate._plan()

    return Strategy(run)
