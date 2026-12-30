import re

import nle.nethack as nh

from . import castle_treasury, jf_config, power, power_route
from . import drawbridge30, valley29
from types import SimpleNamespace
from .castle_front import FrontDoor, SPAN, PORTCULLIS, ZAP_SPOT, SOLDIER_NAMES, THRONE_ROOM, TOWER_ORDER
from .castle_logic import map_char, to_bot, to_map, WEST_COURTYARD
from .glyph import G, SS, MON
from .item import Item, flatten_items
from .strategy import Strategy

BANK = ((4, 7), (4, 9))
BRIDGE = (SPAN, PORTCULLIS)
DOWN = (SS.S_hodbridge, SS.S_vodbridge)
UP = (SS.S_hcdbridge, SS.S_vcdbridge)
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
        self.agent.log("DRAWBRIDGE " + msg)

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
                and lv.petrify_until[q] <= self.agent.blstats.time
                and lv.forbidden_until[q] <= self.agent.blstats.time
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
        if not path or not self._walkable(path[0]) or (why == "dry approach" and path[0][0] > 3):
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
        return self._wand_step()

    def _close(self):
        return None

    def _open_now(self):
        return drawbridge30.lower_path(self,api)

    def _plan(self):
        return drawbridge30.plan(self,api)

    def _perform(self, plan):
        return drawbridge30.act(self,plan,api)


api = SimpleNamespace(SS=SS,G=G,nh=nh,UP=UP,DOWN=DOWN,to_bot=to_bot,
                      THRONE_ROOM=THRONE_ROOM,WEST_COURTYARD=WEST_COURTYARD,
                      power=power,power_route=power_route,valley29=valley29,
                      castle_treasury=castle_treasury,flatten_items=flatten_items,
                      SOLDIER_NAMES=SOLDIER_NAMES)


def defer(a):
    # Only the uncertain teleport and unidentified scroll decisions may
    # yield. The sure jumps, wishes, TC rings and identify checks stay first.
    d = a.global_logic.dive
    if not d.castle.given_up or not d.front.on_castle() or power_route.tc_known(a):
        return False
    gate = getattr(d,"_drawbridge30",None) or Gate(d)
    decision = gate._plan()
    if not decision:
        return False
    if decision[0] in ("stage","dig","open") and not gate.opened and not gate._open_now():
        item = drawbridge30.source(gate,power)
        return bool(item and item[0] in ("known","knock"))
    return True


def strategy(front):
    d = front.dive
    def run():
        if not d.castle.given_up or not front.on_castle():
            yield False
            return
        gate = getattr(d,"_drawbridge30",None) or Gate(d)
        if not gate._plan():
            yield False
            return
        yield True
        d._drawbridge30 = gate
        while not gate.done:
            plan = gate._plan()
            if not plan:
                return
            before = gate.agent.step_count
            if not gate._perform(plan) or gate.agent.step_count <= before:
                gate._stop("blocked " + plan[0])
                return
    return Strategy(run)
