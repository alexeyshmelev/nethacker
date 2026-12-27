"""Short approach to an observed Quest portal on an otherwise quiet dig.

The ordinary digger skips an expensive search for the portal. Use at most
one detector attempt and five cardinal steps instead. An attempt never sets
visited_quest. DiveLogic.update records the actual branch transition.
"""

from collections import deque


def first_step(start, target, clear, remaining):
    """Shortest route over the visible safe tiles. Do not cut door corners."""
    if target == start or remaining <= 0:
        return None
    work = deque([(start, None, 0)])
    seen = {start}
    while work:
        (y, x), first, distance = work.popleft()
        if distance >= remaining:
            continue
        for pos in ((y-1, x), (y, x-1), (y, x+1), (y+1, x)):
            if pos in seen or not clear(pos):
                continue
            if pos == target:
                return first or pos
            seen.add(pos)
            work.append((pos, first or pos, distance+1))
    return None


class PortalApproach:
    def __init__(self):
        self.probed = False
        self.left = 5
        self.closed = False
        self.started = None
        self.previous = None

    @staticmethod
    def detector(agent):
        for item in agent.inventory.items:
            if (item.is_wand() and item.is_unambiguous()
                    and item.object.name == "secret door detection"
                    and item.status in (item.UNCURSED, item.BLESSED)
                    and item.shop_status == item.NOT_SHOP and not item.naming
                    and not item.equipped and not agent.inventory.is_known_empty(item)
                    and item.comment != "EMPT" and ":0)" not in (item.text or "")
                    and ":1)" not in (item.text or "")):
                return item
        return None

    def act(self, dive, portal, floor, rooms, hungry):
        if self.closed or dive.visited_quest or not dive.diving or dive.portal_level is None:
            return False
        agent = dive.agent
        level, bl = agent.current_level(), agent.blstats
        if level.key() != dive.portal_level or bl.dungeon_number != 0:
            return False
        if self.started is not None and bl.time - self.started >= 9:
            self.closed = True
            return False
        start = int(bl.y), int(bl.x)
        if (dive._in_own_pit() or bl.hitpoints < 30 or 4*bl.hitpoints < 3*bl.max_hitpoints
                or bl.hunger_state >= hungry or bl.prop_mask or bl.carrying_capacity
                or level.shop[start] or level.shop_interior[start] or self.previous == start
                or agent.character.prop.polymorph or agent.get_visible_monsters()
                or dive.shot_recently() or dive.digging_tool() is None):
            if self.started is not None:
                self.closed = True
            return False
        glyphs = agent.glyphs
        y0, x0 = start
        height, width = glyphs.shape

        def clear(pos):
            y, x = pos
            if not (0 <= y < height and 0 <= x < width):
                return False
            return (int(glyphs[pos]) in floor or int(glyphs[pos]) == portal) and not (
                level.shop[pos] or level.shop_interior[pos] or level.forbidden[pos]
                or level.forbidden_until[pos] > bl.time or level.petrify_until[pos] > bl.time
                or agent.monster_tracker.monster_mask[pos]
                or agent.monster_tracker.peaceful_monster_mask[pos])

        ys, xs = (glyphs == portal).nonzero()
        if not len(ys):
            if self.probed or self.started is not None or agent.no_free_hand():
                return False
            wand = self.detector(agent)
            if wand is None:
                return False
            candidates = dive.portal_candidates()
            count = sum(1 for y, x in zip(*candidates.nonzero())
                        if abs(y-y0)+abs(x-x0) <= self.left and int(glyphs[y, x]) in rooms)
            if count < 4:
                return False
            self.probed = True
            self.started = int(bl.time)
            agent.log("Quest approach uses one known detector")
            agent.zap(wand, ".")
            agent.inventory.items.update(force=True)
            return True

        target = int(ys[0]), int(xs[0])
        step = first_step(start, target, clear, self.left)
        if step is None:
            self.closed = True
            return False
        if self.started is None:
            self.started = int(bl.time)
        self.previous = start
        self.left -= 1
        if step == target:
            self.closed = True
            dive.step_onto(*step, "magic portal")
        else:
            agent.move(*step)
        return True
