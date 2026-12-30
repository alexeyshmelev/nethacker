"""Identify a displacement wand before diving into a hostile landing.

Only the engraving-vanished family is tested. For that family, downward
zap.c bhitpile/bhito moves a coin only for teleportation. Never aim at the
hero, never assume that a missing prompt or a stationary coin identifies
a type. Leave gear, existing piles and engravings alone.
"""

VANISH = frozenset(("teleportation", "make invisible", "cancellation"))
EMPTY = "You see no objects here."
COIN = ("You see here a gold piece.", "You see here 1 gold piece.")


def family(possible, observed):
    names = {obj.name for obj in possible}
    return (len(names) >= 2 and "teleportation" in names and names <= VANISH
            and {obj.name for obj in observed} == VANISH)


def fresh(a, item):
    obs = a._observation
    letter = a.inventory.items.get_letter(item)
    if not letter or len(letter) != 1:
        return False
    rows = (obs["inv_letters"] == ord(letter)).nonzero()[0]
    if len(rows) != 1:
        return False
    i = int(rows[0])
    text = bytes(obs["inv_strs"][i]).split(bytes(1),1)[0].decode("latin-1")
    return (text == item.text and int(obs["inv_oclasses"][i]) == item.category
            and int(obs["inv_glyphs"][i]) in item.glyphs)


def wand(a, key=None):
    import nle.nethack as nh
    from . import power, power_route
    inv = a.inventory
    im = inv.item_manager
    for it in inv.items:
        if (it.category != nh.WAND_CLASS or len(it.glyphs) != 1 or it.equipped
                or it.shop_status != it.NOT_SHOP or it.status == it.CURSED
                or power_route.known_cursed(it) or power._empty(a,it)):
            continue
        g = int(it.glyphs[0])
        if (g not in im._already_engraved_glyphs or g in im.glyph_to_object
                or g in a._last_resort_zapped
                or not family(it.objs, im._glyph_to_possible_wand_types.get(g,()))):
            continue
        tele = next(o for o in it.objs if o.name == "teleportation")
        if tele in im.object_to_glyph or not fresh(a,it):
            continue
        tag = (g,inv.items.get_letter(it))
        if key is None:
            if g in getattr(a,"_bullwork_tried",()):
                continue
        elif key != tag:
            continue
        return tag,it,tele


def gold(a):
    import nle.nethack as nh
    coins = [i for i in a.inventory.items if i.category == nh.COIN_CLASS]
    if len(coins) == 1:
        it = coins[0]
        if (it.count == a.blstats.gold and it.shop_status == it.NOT_SHOP
                and a.inventory.items.get_letter(it) == "$" and fresh(a,it)):
            return it


def quiet(a):
    from . import homeward, jf_config, mission, utils
    from .glyph import G, Hunger, SS
    b = a.blstats
    d = a.global_logic.dive
    level = a.current_level()
    y,x = int(b.y),int(b.x)
    near = (slice(max(0,y-6),y+7),slice(max(0,x-6),x+7))
    p = a.character.prop
    return (jf_config.LATE_FIXES and d.diving and b.dungeon_number == 0
            and 8 <= b.depth <= 21 and b.level_number == b.depth and level.key() == (0,b.depth)
            and b.hitpoints >= max(49,0.8*b.max_hitpoints) and not a._hurt_recently(5)
            and b.hunger_state < Hunger.HUNGRY and not b.carrying_capacity and not b.prop_mask
            and not (p.blind or p.hallu or p.stun or p.confusion or p.polymorph or p.stoned)
            and not (a.in_atom_operation or a.no_free_hand() or a.in_pit() or d._in_own_pit()
                     or d.levitating() or d._mino_alert() or d.shot_recently() or b.time-d._eel_hold_turn <= 4)
            and not (a._observation["misc"].any() or a.inventory.engraving_below_me
                     or a.monster_tracker.monster_mask[near].any()
                     or utils.any_in(a.glyphs[near],G.SWALLOW,G.INVISIBLE_MON,G.PETS))
            and level.objects[y,x] in (SS.S_room,SS.S_darkroom,SS.S_corr,SS.S_litcorr)
            and not level.shop[y,x] and not level.shop_interior[y,x]
            and not hasattr(a,"_shrine12") and "start" not in a.global_logic.homeward.tries
            and not (a._observation["inv_glyphs"] == homeward.REAL).any()
            and not getattr(a,"_wish_pending",None) and mission.can_use_route(a))


def plan(a):
    b = a.blstats
    if (b.dungeon_number != 0 or not 8 <= b.depth <= 21 or b.gold < 2
            or a.inventory.items_below_me or not a.inventory.item_manager._glyph_to_possible_wand_types
            or len(getattr(a,"_bullwork_tried",())) >= 2):
        return None
    choice = wand(a)
    if choice is not None and gold(a) is not None and quiet(a):
        return choice[0]


def stamp(a):
    b = a.blstats
    return (a.current_level().key(),int(b.y),int(b.x),int(b.time),int(b.gold))


def steady(start, end, price):
    return (start[:3] == end[:3] and 0 <= end[3]-start[3] <= 1
            and end[4] == start[4]-price)


def result(message, below, coin_class):
    if not below and message == EMPTY:
        return "moved"
    if (len(below) == 1 and below[0].category == coin_class and below[0].count == 1
            and message in COIN):
        return "stayed"
    return "ambiguous"


def act(a,key):
    import nle.nethack as nh
    if key is None or plan(a) != key:
        return
    g,letter = key
    a._bullwork_tried = set(getattr(a,"_bullwork_tried",())) | {g}
    inv = a.inventory
    start = stamp(a)
    if inv.get_items_below_me() or a.message != EMPTY or stamp(a) != start or not quiet(a):
        return
    coin = gold(a)
    if coin is None or wand(a,key) is None:
        return
    if not inv.drop(coin,1,smart=False):
        return
    # Native drop already LOOKs. A mover or interrupted turn cancels the zap.
    dropped = stamp(a)
    if (not steady(start,dropped,1) or not quiet(a) or gold(a) is None
            or result(a.message,inv.items_below_me,nh.COIN_CLASS) != "stayed"):
        return
    choice = wand(a,key)
    if choice is None:
        return
    a.log(f"BULLWORK test {letter} at D{a.blstats.depth}")
    a.zap(choice[1],">")
    if (not steady(dropped,stamp(a),0) or not quiet(a) or gold(a) is None
            or "Nothing happens" in a.message or "explodes" in a.message):
        return
    below = inv.get_items_below_me()
    choice = wand(a,key)
    if (choice is None or not steady(dropped,stamp(a),0) or not quiet(a)
            or gold(a) is None):
        return
    outcome = result(a.message,below,nh.COIN_CLASS)
    a.log(f"BULLWORK {letter} coin {outcome}")
    if outcome == "moved":
        im = inv.item_manager
        tele = choice[2]
        if tele in im.possible_objects_from_glyph(g) and g not in im.glyph_to_object:
            im._glyph_to_possible_wand_types[g] = [tele]
            im.possible_objects_from_glyph(g)
            inv.items.update(force=True)
    elif outcome == "stayed":
        # A rare same-square relocation is possible. Keep the identity
        # ambiguous but count the shot against the unknown-wand gamble budget.
        a._last_resort_zapped.add(g)
