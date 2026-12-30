"""Observed Wizard portal, Book retrieval and vibrating-floor coverage."""
import re
import nle.nethack as nh
from . import homeward, invocation, quest_bell, spire, utils
from .glyph import G, Hunger, MON, SS
from .item import Item
from .strategy import Strategy

BOOK = nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                               if nh.objdescr.from_idx(i).oc_name == "Book of the Dead")
WIZARD = MON.fn("Wizard of Yendor")
WET = frozenset((SS.S_pool, SS.S_water))
here, gap = quest_bell.here, quest_bell.distance


def book(i):
    return (i.category == nh.SPBOOK_CLASS and i.shop_status == Item.NOT_SHOP
            and i.count == 1 and invocation.known_name(i) == "book of the dead" and BOOK in i.glyphs)


def packed(a):
    return any(book(i) for i in a.inventory.items)


def ready(a):
    from . import mission
    b = a.blstats
    return (b.dungeon_number == 1 and a.current_level().key() == (1, b.level_number)
            and not (b.prop_mask & ~homeward.LIFT) and not a.character.prop.polymorph
            and not utils.any_in(a.glyphs, G.SWALLOW) and mission.can_use_route(a)
            and quest_bell.carrying(a) and spire.has_relic(a))


class Route:
    def __init__(self):
        self.entry = self.pending = self.last_wizard = None
        self.goals, self.budgets, self.turns = {}, {}, {}
        self.failed, self.checked, self.scanned = set(), set(), set()
        self.total = 0
        self.book_attempts = {}

    def spend(self, action, n):
        if self.budgets.get(action, 0) >= n:
            return False
        self.budgets[action] = self.budgets.get(action, 0) + 1
        return True

    def observe(self, dive, prev):
        from . import ingress
        ingress.remember(self, dive, prev)
        a = dive.agent
        b, key, pos = a.blstats, a.current_level().key(), here(a)
        if self.pending is not None:
            old, start, portal, tick, steps, leaving = self.pending
            if key != old or a.step_count > steps + 12 or b.time > tick + 3:
                self.pending = None
                if (key == (1, b.level_number) and old[0] == 1 and old != key and
                        prev == (old, start) and 0 < a.step_count - steps <= 12 and 0 <= b.time - tick <= 3
                        and gap(start, portal) == 1 and ready(a)):
                    if leaving and self.entry and key == self.entry[2]:
                        self.entry = None
                        a.log("BOOK portal return observed")
                    elif not leaving and key[1] < old[1]:
                        self.entry = key, pos, old
                        a.log("BOOK portal to upper Gehennom observed")
                else:
                    self.failed.add((old, portal))
        if not ready(a) or packed(a):
            return
        now = int(b.time)
        for y, x in zip(*(a.glyphs == BOOK).nonzero()):
            p = int(y), int(x)
            self.goals[key, p] = 0, now
            if self.book_attempts.get((key,p),0) == 1:
                self.checked.discard((key,p))
        wizards = list(zip(*(a.glyphs == WIZARD).nonzero()))
        if len(wizards) == 1:
            self.last_wizard = key, tuple(map(int, wizards[0])), now
        elif not wizards and self.last_wizard:
            previous, p, tick = self.last_wizard
            if previous == key and 0 <= now - tick <= 12:
                for q in (p, *a.neighbors(*p, shuffle=False)):
                    g = int(a.glyphs[q])
                    pile = g in G.OBJECTS or g in G.BODIES
                    if ((q == p and (pile or pos == q)) or
                            (pile and int(a.last_observation["specials"][q]) & nh.MG_OBJPILE)):
                        self.goals.setdefault((key, q), (1 if q == p else 2, now))

    def clear(self, a, p):
        lv = a.current_level()
        g = int(a.glyphs[p])
        return (not lv.shop[p] and not lv.shop_interior[p] and not lv.forbidden[p]
                and lv.forbidden_until[p] <= a.blstats.time and lv.petrify_until[p] <= a.blstats.time
                and not a.monster_tracker.monster_mask[p] and g not in G.PETS | G.BOULDER | G.INVISIBLE_MON
                and g not in G.TRAPS and int(lv.objects[p]) not in G.TRAPS)

    def approach(self, a, targets):
        lv, start = a.current_level(), here(a)
        ds = a.bfs()
        choices = [(int(ds[p]), p) for p in targets if ds[p] > 0 and self.clear(a, p)]
        if not choices:
            return False
        target = min(choices)[1]
        q = a.path(*start, *target, dis=ds)[1]
        if not self.clear(a, q) or not self.spend(("walk", lv.key(), start, target), 4):
            return False
        a.move(*q)
        return True

    def inspect(self, a):
        key, pos = a.current_level().key(), here(a)
        if a.inventory.items.free_slots() < 1:
            return False
        mark = key, pos
        below = any(book(i) for i in a.inventory.items_below_me or ())
        previous = self.book_attempts.get(mark,0)
        fresh = mark in self.goals and 0 <= a.blstats.time - self.goals[mark][1] <= 180
        if previous < 2 and (below or (mark not in self.checked and fresh)):
            if a.blstats.prop_mask & homeward.LIFT:
                if int(a.current_level().objects[pos]) in WET | {SS.S_lava}:
                    return False
                return a.global_logic.homeward._ring(False)
            if self.clear(a, pos) and self.spend("look", 18):
                self.book_attempts[mark] = previous+1
                self.checked.add(mark)
                tick = a.blstats.time
                a.inventory.get_items_below_me()
                if (not ready(a) or packed(a) or a.current_level().key() != key or here(a) != pos
                        or a.blstats.time != tick or a.get_visible_monsters() or not self.clear(a, pos)
                        or a.blstats.carrying_capacity or a.blstats.prop_mask & homeward.LIFT):
                    return True
                items = [i for i in a.inventory.items_below_me or () if book(i)]
                if len(items) == 1 and a.inventory.items.free_slots() > 0 and self.spend("take", 3):
                    a.inventory.pickup(items[0], 1)
                    a.inventory.items.update(force=True)
                    if packed(a):
                        a.log("BOOK of the Dead confirmed in inventory")
                return True
        for priority in (0, 1, 2):
            targets = [p for (k, p), (rank, t) in self.goals.items() if k == key and rank == priority
                       and (k, p) not in self.checked and 0 <= a.blstats.time - t <= 180]
            if targets and self.approach(a, targets):
                return True
        return False

    def portal(self, a, goal, leaving):
        b, lv, pos = a.blstats, a.current_level(), here(a)
        if not self.spend(("portal", lv.key(), goal), 75):
            return False
        if gap(pos, goal) != 1:
            return self.approach(a, a.neighbors(*goal, shuffle=False))
        if (a.monster_tracker.monster_mask[goal] or int(a.glyphs[goal]) in G.PETS
                or (not leaving and lv.objects[goal] != SS.S_magic_portal)
                or not self.spend(("enter", lv.key(), goal), 2)):
            return False
        self.pending = lv.key(), pos, goal, int(b.time), int(a.step_count), leaving
        with a.atom_operation():
            a.direction(a.calc_direction(*pos, *goal))
        return True

    def stairs(self, a, down):
        lv, pos = a.current_level(), here(a)
        steps = lv.get_stairs(down=down, up=not down)
        goals = [p for p, destination in steps.items() if not destination or destination[0][0] == 1]
        if pos not in goals:
            return self.approach(a, goals)
        if a.blstats.prop_mask & homeward.LIFT:
            return a.global_logic.homeward._ring(False)
        if not self.spend(("stair", lv.key(), pos), 3):
            return False
        with a.atom_operation():
            a.direction(">" if down else "<")
        return True

    def step(self, dive):
        a = dive.agent
        b, lv = a.blstats, a.current_level()
        key = lv.key()
        if (self.total >= 2400 or not ready(a) or a.get_visible_monsters() or a._hurt_recently(4)
                or b.hitpoints < max(45, 0.65 * b.max_hitpoints) or b.hunger_state >= Hunger.WEAK
                or b.carrying_capacity or a.in_pit() or dive.shot_recently() or dive._mino_alert()
                or hasattr(a, "_shrine12")):
            return False
        self.total += 1
        have = packed(a)
        if not have and self.inspect(a):
            return True
        from . import ingress
        if ingress.step(self, dive, have):
            return True
        if self.entry is not None:
            entry, portal, _ = self.entry
            if not entry[1] - 2 <= key[1] <= entry[1]:
                self.entry = None
                return False
            if have and key == entry:
                return self.portal(a, portal, True)
            if (have or key[1] > entry[1] - 2) and self.stairs(a, have):
                return True
        elif have:
            controller = a.global_logic.invocation
            if key in controller.positions or b.depth < 44 or lv.get_stairs(down=True):
                return False
            # The vibrating square is found by visiting tiles. Keep the
            # original ritual test as the sole authority to perform it.
            if not self.spend(("vibration", key), 520):
                return False
            ds = a.bfs()
            cells = [(int(y), int(x)) for y, x in zip(*((ds > 0) & ~lv.was_on).nonzero())
                     if 3 <= y < ds.shape[0] - 3 and 4 <= x < ds.shape[1] - 4
                     and int(lv.objects[y, x]) in G.FLOOR]
            if cells and self.approach(a, cells):
                return True
        else:
            if key[1] < 15:
                return False
            portals = [tuple(map(int, p)) for p in zip(*(lv.objects == SS.S_magic_portal).nonzero())
                       if (key, p) not in self.failed]
            for p in sorted(portals, key=lambda p: (gap(here(a), p), p)):
                if self.portal(a, p, False):
                    return True
            if key not in self.scanned and key[1] <= 22:
                if self.spend(("sweep", key), 160):
                    if self.budgets["sweep", key] == 1 and dive._read_magic_mapping():
                        return True
                    ds = a.bfs()
                    if self.approach(a, zip(*((ds > 0) & ~lv.was_on).nonzero())):
                        return True
                else:
                    self.scanned.add(key)
            if key in self.scanned or key[1] > 22:
                remaining = [i for i in range(15, 23) if (1, i) not in self.scanned]
                if not remaining:
                    return False
                if self.stairs(a, any(i > key[1] for i in remaining)):
                    return True
        if not self.spend(("explore", key), 180):
            return False
        before = a.step_count
        dive.exploration(0).until(a, lambda: a.step_count > before).run()
        return a.step_count > before


@Strategy.wrap
def duel(a):
    # Existing combat remains responsible unless this exact target and
    # a protected straight line for a nonempty wand of death are visible.
    from . import power
    route = getattr(a, "_book_route", None)
    if (route is None or not ready(a) or packed(a) or a.no_free_hand() or a.blstats.hitpoints < 45
            or route.budgets.get("zap", 0) >= 3 or route.turns.get("zap") == a.blstats.time):
        yield False
        return
    gear = {i.object.name for i in a.inventory.items if i.equipped and i.is_unambiguous()}
    wand = next((i for i in a.inventory.items if i.is_wand() and i.is_unambiguous()
                 and i.object.name == "death" and i.shop_status == Item.NOT_SHOP
                 and i.status != Item.CURSED and not power._empty(a, i)
                 and re.search(r"[(][0-9]+:[1-9][0-9]*[)]$", i.text or "")), None)
    targets = list(zip(*(a.glyphs == WIZARD).nonzero()))
    if (len(targets) != 1 or wand is None or
            not gear.intersection({"gray dragon scale mail", "gray dragon scales", "cloak of magic resistance"}) or
            not gear.intersection({"silver dragon scale mail", "silver dragon scales", "shield of reflection",
                                   "amulet of reflection"})):
        yield False
        return
    p, dest = here(a), tuple(map(int, targets[0]))
    dy, dx = dest[0] - p[0], dest[1] - p[1]
    d = gap(p, dest)
    mt = a.monster_tracker
    if not (1 <= d <= 6 and (dy == 0 or dx == 0 or abs(dy) == abs(dx)) and mt.monster_mask[dest]):
        yield False
        return
    for n in range(1, 14):
        q = p[0] + n * (dy // d), p[1] + n * (dx // d)
        if not (0 <= q[0] < a.glyphs.shape[0] and 0 <= q[1] < a.glyphs.shape[1]):
            break
        if (mt.peaceful_monster_mask[q] or a.glyphs[q] in G.PETS or a.current_level().shop[q] or
                (n < d and (mt.monster_mask[q] or a.glyphs[q] not in G.FLOOR | G.DOOR_OPENED))):
            yield False
            return
    yield True
    route.spend("zap", 3)
    route.turns["zap"] = int(a.blstats.time)
    a.zap(wand, a.calc_direction(*p, *dest, allow_nonunit_distance=True))
