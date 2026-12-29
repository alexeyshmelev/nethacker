"""Use a spare controlled level teleport to search for the entrance to Vlad's Tower.

Normal forward jumps are unchanged. Only a validated spare scroll after
a deep landing can request a return. The destination is derived from the two
observed depth counters and dungeon.def. The tower branch is randomized over
Gehennom 9 through 13. Only an observed dungeon transition proves entry.
"""

from .glyph import Hunger
from .item import Item, flatten_items

HELL, TOWER = 1, 6


def eligible_depth(bl):
    if (bl.dungeon_number != HELL or bl.level_number <= 13 or not 44 <= bl.depth <= 50
            or bl.hunger_state >= Hunger.HUNGRY or bl.prop_mask or bl.carrying_capacity
            or bl.hitpoints < 30 or bl.hitpoints * 2 < bl.max_hitpoints):
        return None
    castle = int(bl.depth) - int(bl.level_number)
    if 25 <= castle <= 29:
        return castle + 9
    return None


def carried(agent, phrase):
    return any(phrase in (i.text or "") for i in flatten_items(agent.inventory.items))


def site(agent):
    from . import power_route, handoff, spire, mission
    b = agent.blstats
    if (b.dungeon_number != HELL or hasattr(agent, "_tower_search") or hasattr(agent, "_spire")
            or (b.depth != 50 and not handoff.landed(agent))):
        return None
    dest = eligible_depth(b)
    if (dest is None or agent.current_level().key() != (HELL, b.level_number)
            or not power_route.tc_active(agent) or not Survey.safe(agent.global_logic.dive)
            or not mission.can_use_route(agent) or spire.has_relic(agent)
            or carried(agent, "Candelabrum of Invocation")):
        return None
    return dest


def ready(agent, scroll):
    from . import handoff
    dest = site(agent)
    if dest is None:
        return None
    tickets = handoff.tickets(agent)
    if not any(item is scroll for item in tickets) or sum(int(item.count) for item in tickets) < 2:
        return None
    agent._tower_search = route = Survey(agent.blstats, dest)
    return route


def destination(agent):
    route = getattr(agent, "_tower_search", None)
    if route is None or not route.armed:
        return "50"
    route.armed = False
    if eligible_depth(agent.blstats) != route.dest or int(agent.blstats.time) != route.start:
        return "50"
    route.requested = True
    return str(route.dest)


def holding(agent):
    route = getattr(agent, "_tower_search", None)
    if route is None or not route.in_window(agent.blstats):
        return False
    if not route.safe(agent.global_logic.dive):
        route.closed = True
        return False
    return True


class Survey:
    def __init__(self, bl, dest):
        self.dest = dest
        self.start = int(bl.time)
        self.armed = True
        self.requested = self.landed = self.entered = self.closed = False
        self.tries = set()
        self.probe = None
        self.count = 0
        self.first = {}
        self.spent = {}
        self.failed = {}

    def in_window(self, bl):
        if not self.requested or self.closed or self.count >= 480 or bl.time-self.start > 650:
            return False
        if not self.landed:
            if (bl.dungeon_number, bl.level_number, bl.depth) != (HELL, 9, self.dest):
                return False
            self.landed = True
        if bl.dungeon_number == TOWER:
            self.entered = True
            return True
        return bl.dungeon_number == HELL and 8 <= bl.level_number <= 13

    @staticmethod
    def safe(dive):
        a = dive.agent
        b = a.blstats
        return (b.hitpoints >= 24 and b.hitpoints*2 >= b.max_hitpoints
                and not (b.prop_mask or b.carrying_capacity or a.character.prop.polymorph)
                and b.hunger_state < Hunger.WEAK and not dive._mino_alert()
                and not a.get_visible_monsters() and not a.in_pit()
                and not a.no_free_hand() and not a._hurt_recently(4)
                and not dive.shot_recently())

    def climb(self, a, key, target, direction):
        here = int(a.blstats.y), int(a.blstats.x)
        mark = key, target, here
        self.failed[mark] = self.failed.get(mark, 0) + 1
        if self.failed[mark] > 3:
            self.closed = True
            return False
        if here == target:
            if key[0] == HELL and direction == "<":
                self.probe = (key, target)
                self.tries.add((key, target))
            a.move(direction)
        else:
            a.go_to(*target, max_steps=1)
        return True

    def step(self, dive):
        a = dive.agent
        bl = a.blstats
        if bl.dungeon_number != HELL or not holding(a):
            return False
        level = a.current_level()
        key = level.key()
        if key != (bl.dungeon_number, bl.level_number):
            return False
        self.count += 1
        self.first.setdefault(key, int(bl.time))
        self.spent[key] = self.spent.get(key, 0) + 1
        distances = a.bfs()

        def nearest(options):
            return min((p for p in options if distances[p] >= 0),
                       key=lambda p: (int(distances[p]), p), default=None)

        if self.probe is not None:
            origin, pos = self.probe
            if key[0] == TOWER or key == origin:
                self.probe = None
            elif key == (HELL, origin[1]-1):
                # An ordinary upward stair led to the previous maze. Use the
                # observed reciprocal link, never a guess about a nearby stair.
                back = nearest([p for p, dst in level.stair_destination.items()
                                if dst == (origin, pos)])
                if back is not None:
                    return self.climb(a, key, back, ">")
                self.closed = True
                return False
            else:
                self.closed = True
                return False
        tower = key[0] == TOWER
        if not tower and (self.entered or key[1] < 9):
            self.closed = True
            return False
        if carried(a, "Amulet of Yendor"):
            self.closed = True
            return False
        found = carried(a, "Candelabrum of Invocation")
        if not tower and found:
            self.closed = True
            return False
        dive._task("Vlad return" if found else "Vlad stair survey")
        ups = level.get_stairs(up=True)
        downs = level.get_stairs(down=True)
        if tower:
            direction = ">" if found else "<"
            candidates = downs if found else ups
            goal = nearest([p for p, dst in candidates.items() if not dst or
                            (found and dst[0][0] == HELL) or
                            (dst[0][0] == TOWER and ((dst[0][1] > key[1]) if found
                                                      else (dst[0][1] < key[1])))])
            if goal is not None:
                return self.climb(a, key, goal, direction)
        else:
            # One up stair is normal. Two distinct up stairs reveal the branch.
            possible = [p for p, dst in ups.items() if (key,p) not in self.tries
                        and ((dst and dst[0][0] == TOWER) or (not dst and len(ups) >= 2))]
            goal = nearest(possible)
            if goal is not None:
                return self.climb(a, key, goal, "<")
            if self.spent[key] == 1 and len(ups) < 2 and dive._read_magic_mapping():
                return True
        budget = 120 if tower else 56
        if self.spent[key] >= budget or bl.time-self.first[key] >= budget:
            return False
        before = a.step_count
        initial = (len(ups), len(downs))

        def stop():
            if a.current_level().key() != key or not self.safe(dive):
                return True
            if a.blstats.time-bl.time >= 6 or a.step_count-before >= 32:
                return True
            if carried(a, "Candelabrum of Invocation") != found:
                return True
            return (len(level.get_stairs(up=True)), len(level.get_stairs(down=True))) != initial

        dive.exploration(0).until(a, stop).run()
        return a.step_count != before
