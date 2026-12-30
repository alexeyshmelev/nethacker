"""Spend real spare resources after a confirmed deep landing in training.

A training hero can finish the two forward reads without ever starting
the dive. Preserve the existing first choice of a witnessed leftover
from the last read. A separate cursed ticket or one verified wish can
then pay for a return to the ordinary first-floor training controller.
"""


def independent(i):
    """Only printed curse status on the actual scroll, never a nickname."""
    if not i.count or i.status != i.CURSED or i.equipped:
        return False
    label = ("a cursed scroll of teleportation" if i.count == 1
             else str(int(i.count))+" cursed scrolls of teleportation")
    return i.text == label


def spare(a):
    from . import power_route, recoil29, tele_route, wishlab30
    w = tele_route.wishing_wand(a)
    if (w is None or w.shop_status != w.NOT_SHOP or w.status == w.CURSED
            or w.count != 1 or power_route.known_cursed(w) or not recoil29.matches(a,w)
            or not wishlab30.live(a,w) or len(list(a.inventory.items)) >= 49):
        return None
    return w


def normal(a):
    from . import backtrail30, quest_bell, recoil29, wishlab30
    b = a.blstats
    d = a.global_logic.dive
    return (backtrail30.training(a) and not a.resumed_game and 1 <= b.experience_level < 10
            and not getattr(a,"_forward_read",None) and not getattr(a,"_wish_pending",None)
            and not getattr(a,"wish_text",None) and not getattr(a,"_terrain_view",False)
            and not getattr(a,"_is_reading_message_or_popup",False)
            and getattr(a,"_tele_route_gehennom",False) and getattr(a,"_tele_route_done",False)
            and not d.visited_quest and quest_bell.aligned(a) and quest_bell.ordinary(a)
            and not a.character.prop.confusion and not a.character.prop.stun
            and recoil29.fresh(a._observation,b) and not any(a._observation.get("misc",(1,)))
            and wishlab30.available(a))


def rescue(a):
    """Run after the regular urgent return and before its diving-only backup."""
    from . import backtrail30, handoff, recoil29, tower_survey
    b = a.blstats
    if (a.global_logic.dive.diving or b.dungeon_number != 1 or not handoff.landed(a)
            or hasattr(a,"_recoil_used") or getattr(a,"_recoil_return",None)
            or getattr(a,"_recoil_prompt",None) or b.hunger_state >= 4
            or not 0 <= b.time-getattr(a,"_deep_time",-100) <= 5
            or backtrail30.return_level(a) != 1 or not handoff.active(a) or not normal(a)):
        return None
    for i in handoff.tickets(a):
        if independent(i) and recoil29.matches(a,i):
            return "recoil",i
    d = a.global_logic.dive
    if (getattr(a,"_deep_resupply",False) or getattr(a,"_deep_stack",None)
            or tower_survey.site(a) is None or d._in_own_pit() or a.hands_welded()
            or d.levitating() or b.hitpoints*4 < 3*b.max_hitpoints
            or (a.monster_tracker.monster_mask & ~a.monster_tracker.peaceful_monster_mask).any()):
        return None
    # handoff.act owns the single attempt and verifies the new scroll's
    # glyph, letter and count. It must still be read through the normal prompt.
    w = spare(a)
    return ("supply",w) if w is not None else None


def armor(a):
    """A second spare can protect a real D1 return, before ordinary training."""
    from . import backtrail30, fitting30, power
    r = getattr(a,"_recoil_return",None)
    b = a.blstats
    d = a.global_logic.dive
    if (not r or r["level"] != 1 or b.dungeon_number != 0 or b.depth != 1 or b.level_number != 1
            or d.diving or getattr(a,"_kedge_armored",False) or not getattr(a,"_recoil_used",False)
            or not 0 <= b.time-r["start"] <= 20 or not 0 <= a.step_count-r["step"] <= 100
            or b.armor_class <= 0 or a.current_level().key() != (0,1)
            or not backtrail30.pause(a) or not normal(a) or not fitting30.quiet(d)
            or a.no_free_hand() or d._in_own_pit() or power.wish_text(a) != power.WISH_GDSM):
        return None
    return spare(a)


def equip(a):
    from . import power
    w = armor(a)
    if w is None:
        return False
    old = getattr(a,"wish_text",None)
    a._kedge_armored = True
    a.wish_text = power.WISH_GDSM
    try:
        a.zap(w,None)
        a.inventory.items.update(force=True)
    finally:
        a.wish_text = old
    # Training already runs inventory.gather_items and wear_best_stuff.
    # A wish attempt is not evidence that the suit was obtained or worn.
    return True


def window(a,r):
    """D1 training can outlast the entire 3600-turn Quest search allowance."""
    elapsed = int(a.blstats.time)-r["start"]
    steps = int(a.step_count)-r["step"]
    if 0 <= elapsed < 3600 and 0 <= steps < 11500:
        return True
    d = a.global_logic.dive
    began = getattr(d,"dive_start_turn",None)
    return (r["level"] == 1 and d.diving and not d.rescue and began is not None
            and r["start"] < began <= a.blstats.time and a.blstats.time-began < 2400
            and 0 <= elapsed < 12000 and 0 <= steps < 38000
            and not a.resumed_game and getattr(a,"_recoil_used",False))
