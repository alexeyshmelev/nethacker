"""Light a dark descent once, without trying an unidentified wand.

Use a carried lamp on safe ground before a long drop, or light the first
dark filler maze below Medusa. Leave the Castle entrance to Echo. Never
burn a candle, rub a lamp or spend a confirmed last wand charge here.
"""
import re


LAMPS = frozenset({"oil lamp", "magic lamp", "brass lantern"})
CHARGES = re.compile(r"\(\d+:(-?\d+)\)")
RAYS = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))


def dark_exits(level, here, G, SS):
    """Count open directions with dark or still unobserved ground beyond.

    Unknown rock alone is poor evidence, especially against a maze wall.
    Require visible floor immediately next to us, then a second cell
    behind it which is dark or has no terrain record yet.
    """
    y, x = here
    h, w = level.objects.shape
    count = 0
    for dy, dx in RAYS:
        p = y + 2*dy, x + 2*dx
        if not (0 <= p[0] < h and 0 <= p[1] < w):
            continue
        if level.objects[y+dy, x+dx] not in G.FLOOR:
            continue
        if level.objects[p] in (SS.S_darkroom, SS.S_corr) or (
                level.objects[p] == -1 and not level.seen[p]):
            count += 1
    return count


def select(a, route, power, nh, lamp, wand):
    """Choose one owned, accessible light. A displayed curse vetoes use."""
    best = None
    rank = 0
    for i in a.inventory.items:
        s = i.text or ""
        if i.shop_status != i.NOT_SHOP or "unpaid" in s or "(lit)" in s or ", lit)" in s:
            return None
        if (i.equipped or i.at_ready or i.count != 1 or i.status == i.CURSED or route.known_cursed(i)
                or i.comment == "EMPT" or "empty " in s):
            continue
        if i.category == nh.TOOL_CLASS and lamp:
            names = {o.name for o in i.objs}
            if not names or not names <= LAMPS or names == {"magic lamp"}:
                continue
            # A lamp whose appearance still permits magic can be lit
            # normally. A confirmed magic lamp is left for a wish.
            kind, score = "lamp", 4 + int(route.buc_known(i)) + int(i.is_unambiguous())
        elif (wand and i.category == nh.WAND_CLASS and i.is_unambiguous() and i.object.name == "light"
              and "wand of light" in s and not power._empty(a, i)):
            charge = CHARGES.search(s)
            if charge and int(charge[1]) <= 1:
                continue
            kind, score = "wand", 1 + int(route.buc_known(i)) + int(charge is not None)
        else:
            continue
        if score > rank:
            letter = a.inventory.items.get_letter(i)
            if letter and len(letter) == 1 and letter.isascii() and letter.isalpha():
                rank, best = score, (kind, i, letter)
    return best


def plan(d, lamp, wand, route, mission, power, nh, utils, G, SS):
    a = d.agent
    b = a.blstats
    if (getattr(a, "_surveyor29_used", False) or b.dungeon_number != 0
            or b.level_number != b.depth or not 20 <= b.depth <= 28
            or not d.diving or d.rescue or d.castle.castle_key is not None
            or b.prop_mask or a.character.prop.polymorph or b.hunger_state >= 2
            or b.carrying_capacity or b.experience_level < 4
            or b.hitpoints < max(30, 0.8*b.max_hitpoints)
            or getattr(a, "_terrain_view", False) or hasattr(a, "_shrine12")
            or "start" in a.global_logic.homeward.tries or d._lift is not None):
        return None
    # Prepare the portable light on D20, above the earliest Medusa.
    # After that, require positive evidence that her floor is behind us.
    stage = b.depth == 20 and d.medusa_level is None
    if not stage and not (d.below_medusa() and 21 <= d.medusa_level[1] < b.depth):
        return None
    lv, p = a.current_level(), (int(b.y), int(b.x))
    key = lv.key()
    if (key != (0, b.depth) or d._visit_pos != (key, p)
            or key in d.undiggable or key in d._door_heard or d._dig_tries.get(key)
            or d._dig_applies.get(key) or (b.depth >= 25 and p[1] < 10)
            or lv.shop[p] or lv.shop_interior[p] or lv.forbidden[p]
            or p in lv.stair_destination or p in lv.altars or lv.objects[p] in G.TRAPS):
        return None
    exits = 0 if stage else dark_exits(lv, p, G, SS)
    if not stage and not exits:
        return None
    choice = select(a, route, power, nh, lamp, wand and exits >= 2 and b.hitpoints >= 48)
    if choice is None:
        return None
    if (a.in_pit() or d._in_own_pit() or a.hands_welded() or a._hurt_recently(6)
            or d.shot_recently() or d._deep_on_scare() or d.on_scare_scroll()
            or not d._diggable_spot(*p) or d._dig_wand() is not None
            or a.monster_tracker.monster_mask.any() or a.get_visible_monsters()
            or utils.any_in(a.glyphs, G.SWALLOW) or utils.any_in(a.glyphs, G.INVISIBLE_MON)
            or not mission.can_use_route(a) or route._wish_route_pending(a) or route.tc_known(a)):
        return None
    return choice


def act(a, choice, command):
    kind, item, letter = choice
    if not any(it is item for it in a.inventory.items) or a.inventory.items.get_letter(item) != letter:
        return False
    use_lamp = kind == "lamp"
    expected = "What do you want to use or apply?" if use_lamp else "What do you want to zap?"
    sent = False

    def answers():
        nonlocal sent
        if expected in (a.single_message or ""):
            sent = True
            yield letter
        # A real light wand is nondirectional. Never send a direction or
        # a second inventory letter to an unexpected prompt.
        if a._observation["misc"][0]:
            yield command.ESC

    a._surveyor29_used = True
    with a.atom_operation():
        a.step(command.APPLY if use_lamp else command.ZAP, answers())
    if not use_lamp and sent and any(t in (a.message or "") for t in ("Nothing happens", "You wrest")):
        a.inventory.empty_wands.add(item.text)
    a.inventory.items.update()
    lit = any("(lit)" in (i.text or "") for i in a.inventory.items)
    message = (a.message or "")[:110]
    a.log(f"SURVEYOR29 DIVE {kind} sent={sent} lit={lit} at depth {a.blstats.depth}: {message}")
    return True


def before_pick(d, lamp=True, wand=True):
    from . import mission, power, power_route, utils
    from .glyph import G, SS
    import nle.nethack as nh
    from nle.nethack.actions import Command
    choice = plan(d, lamp, wand, power_route, mission, power, nh, utils, G, SS)
    return act(d.agent, choice, Command) if choice else False
