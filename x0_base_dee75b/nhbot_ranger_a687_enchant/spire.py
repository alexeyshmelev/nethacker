"""Reach Vlad from the branch itself, retrieve his Candelabrum and take it out.

The branch uses logical depth. With the Candelabrum, request the depth
one shallower than the top floor. The game resolves it in the parent
dungeon (dungeon.c get_level). On foot we follow observed stairs and
visible doors.
"""
import numpy as np
import nle.nethack as nh
from .glyph import G, Hunger
from .item import Item, flatten_items

TOWER = 6
NAME = "Candelabrum of Invocation"
GLYPH = nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                                if nh.objdescr.from_idx(i).oc_name == NAME)


def is_relic(i):
    return (i.category == nh.TOOL_CLASS and i.shop_status == Item.NOT_SHOP
            and i.is_unambiguous() and i.object.name == NAME)


def has_relic(a):
    return any(is_relic(i) for i in flatten_items(a.inventory.items))


def target(a):
    """Authorize a single numeric answer inside a pending, same-turn read."""
    plan = getattr(a, "_spire", None)
    if plan is None or plan.pending is None:
        return None
    turn, level, height = plan.pending
    b = a.blstats
    if (b.time != turn or b.dungeon_number != TOWER or b.level_number != level or
            b.prop_mask or a.character.prop.polymorph or b.depth < 20):
        return None
    if height not in (0, 1) or not 1 <= int(level) <= 3:
        return None
    # Height zero is the branch offset, never the number sent to the game.
    depth = int(b.depth) - int(level) + height
    if not 25 <= depth <= 43 or (height == 0 and not plan.looted):
        return None
    return str(depth)


class Spire:
    def __init__(self, bl):
        self.start = int(bl.time)
        self.pending = None
        self.jumps = set()
        self.steps = 0
        self.attempts = {}
        self.phases = []
        self.looted = False

    def attempt(self, key, limit=3):
        self.attempts[key] = self.attempts.get(key, 0) + 1
        return self.attempts[key] <= limit

    def ticket(self, a, dest):
        from . import power_route
        b = a.blstats
        level = int(b.level_number)
        from . import handoff
        if (b.dungeon_number != TOWER or a.current_level().key() != (TOWER, level)
                or level == dest or dest in self.jumps or not 1 <= level <= 3
                or b.depth < 20 or not power_route.tc_active(a)
                or a.no_free_hand() or a.in_pit()
                or any("Amulet of Yendor" in (i.text or "") for i in flatten_items(a.inventory.items))):
            return False
        stock = handoff.tickets(a)
        # Keep a way out with the real Candelabrum while climbing the Tower on foot.
        if not stock or (dest == 1 and sum(int(i.count) for i in stock) < 2):
            return False
        return stock[0]

    def lift(self, a, dest):
        from . import power_route
        b = a.blstats
        level = int(b.level_number)
        scroll = self.ticket(a,dest) or None
        if scroll is None:
            return False
        self.jumps.add(dest)
        self.pending = int(b.time), level, dest
        try:
            power_route._read_trigger(a, scroll, "Vlad stairs bypass")
        finally:
            self.pending = None
        return True

    def step(self, dive):
        a = dive.agent
        b, level = a.blstats, a.current_level()
        key = level.key()
        if (key != (TOWER, b.level_number) or b.dungeon_number != TOWER
                or self.steps >= 360 or b.time-self.start > 650 or b.prop_mask
                or b.hunger_state >= Hunger.WEAK or b.carrying_capacity
                or a.character.prop.polymorph or b.hitpoints < 24 or b.hitpoints*2 < b.max_hitpoints):
            return False
        here = int(b.y), int(b.x)
        returning = has_relic(a)
        self.looted |= returning
        phase = (int(b.level_number), returning)
        if not self.phases or self.phases[-1] != phase:
            self.phases.append(phase)
        if a.get_visible_monsters():
            return False
        self.steps += 1
        dive._task("return Candelabrum" if returning else "Vlad ascent")
        if not returning and not a.no_free_hand() and not dive.levitating():
            item = next((i for i in a.inventory.items_below_me if is_relic(i)), None)
            if item is not None and self.attempt(("take",key,here)):
                a.inventory.pickup(item)
                return True
        # A pickup preemption can resume this plan before the next egg action.
        if returning and not a.no_free_hand():
            from . import wax
            todo = wax.plan(a, self)
            if todo is not None:
                wax.act(a, self, todo)
                return True
        if self.lift(a, 0 if returning else 1):
            return True

        d = a.bfs()
        def choose(points):
            reached = [p for p in points if d[p] >= 0 and not level.shop[p] and not level.forbidden[p]]
            return min(reached, key=lambda p: (int(d[p]),p), default=None)

        def approach(goal):
            if goal is None or goal == here or not self.attempt(("step",phase,here,goal)):
                return False
            before = a.step_count
            a.go_to(*goal, max_steps=1)
            return before != a.step_count

        if not returning:
            # Visit visible relics first. Inspect piles that can conceal one
            # after a fight. Never assume a kill message means possession.
            points = set(zip(*np.where(a.glyphs == GLYPH)))
            from .tower_eggs import STATUE
            points.update(p for p in zip(*np.where(a.glyphs == STATUE))
                          if not level.was_on[p] or level.item_count[p] == 0)
            points.update(p for p in zip(*np.where(level.item_count > 0))
                          if any(is_relic(i) for i in level.items[p]))
            if approach(choose(points)):
                return True
            if key[1] == 1:
                piles = np.bitwise_and(a.last_observation["specials"], nh.MG_OBJPILE)
                candidates = [p for p in zip(*np.where(piles != 0)) if p != here and
                              not level.was_on[p] and int(a.glyphs[p]) in G.OBJECTS]
                if approach(choose(candidates)):
                    return True

        stair = level.get_stairs(down=returning, up=not returning)
        if returning or key[1] > 1:
            goal = choose(stair)
            if goal == here and self.attempt(("stair",phase,here)):
                a.move(">" if returning else "<")
                return True
            if approach(goal):
                return True
        # The tower has locked doors and secret niches on both sides.
        doors = []
        for y,x in zip(*np.where(np.isin(a.glyphs,tuple(G.DOOR_CLOSED)))):
            p = int(y),int(x)
            if self.attempts.get(("door",key,p),0) >= 8:
                continue
            for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
                q = p[0]+dy,p[1]+dx
                if 0 <= q[0] < d.shape[0] and 0 <= q[1] < d.shape[1] and d[q] >= 0:
                    doors.append((int(d[q]),p,q))
        if doors:
            _,p,q = min(doors)
            if q == here and self.attempt(("door",key,p),8):
                if self.attempts["door",key,p] <= 2 or b.time < a._no_kick_until:
                    a.open_door(*p)
                else:
                    a.kick(*p)
                return True
            if approach(q):
                return True
        before = a.step_count
        initial = len(stair)
        def stop():
            if a.current_level().key() != key or int(a.blstats.time)-int(b.time) >= 5:
                return True
            return (a.step_count-before >= 28 or a.get_visible_monsters()
                    or bool((a.glyphs == GLYPH).any()) or has_relic(a) != returning
                    or len(level.get_stairs(down=returning, up=not returning)) != initial)
        dive.exploration(0).until(a, stop).run()
        if a.step_count != before:
            return True
        if self.attempt(("search",key,here),4):
            a.search(5)
            return True
        return False


def act(dive):
    a = dive.agent
    if not hasattr(a, "_spire"):
        a._spire = Spire(a.blstats)
    return a._spire.step(dive)
