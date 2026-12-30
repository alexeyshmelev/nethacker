"""Verify the Bell before use. Prefer one observed blessing or targeted identification."""
import re

BELL = "bell of opening"
BOOK = "book of the dead"
HOLDER = "candelabrum of invocation"


def label(item, priest=False):
    # ItemManager promotes UNKNOWN to UNCURSED. Only a leading native
    # status or priest knowledge is evidence. Ignore names and comments.
    word = re.match(r"^(?:an?|the|[1-9][0-9]*) (blessed|uncursed|cursed) ", item.text or "")
    if item.status == item.CURSED or (word and word[1] == "cursed"):
        return "cursed"
    if word:
        return word[1]
    return "uncursed" if priest else "unknown"


def risk(kit, priest=False):
    return {name: state for name, item in kit.items()
            if (state := label(item, priest)) in ("unknown", "cursed")}


def identity(a, kit):
    from . import recoil29
    obs = getattr(a, "_observation", None)
    if (not obs or any(obs.get("misc", (1,))) or not recoil29.fresh(obs, a.blstats)
            or len(kit) != 3 or any(i.count != 1 or i.shop_status != i.NOT_SHOP
                                   or not recoil29.matches(a, i) for i in kit.values())):
        return None
    return tuple(sorted((n, a.inventory.items.get_letter(i), int(i.glyphs[0])) for n, i in kit.items()))


def stock(a, name):
    from . import recoil29
    return [i for i in a.inventory.items if i.shop_status == i.NOT_SHOP and i.count > 0
            and i.is_unambiguous() and i.object.name == name and not i.equipped
            and re.fullmatch(r"(?:an?|[1-9][0-9]*) (?:(?:uncursed|blessed|cursed) )?scrolls? of " + name,
                             i.text or "") and recoil29.matches(a, i)]


def still_clean(permit, now, step, key, pos, ids):
    if not permit or ids is None:
        return False
    turn, first, old_key, old_pos, old_ids = permit
    return (0 <= now-turn <= 4 and 0 <= step-first <= 30
            and (key, pos, ids) == (old_key, old_pos, old_ids))


def next_action(controller, kit):
    from .character import Character
    a = controller.agent
    unresolved = risk(kit, getattr(a.character,"role",None) == Character.PRIEST)
    if not unresolved:
        return "ready"
    ids = identity(a,kit)
    if ids is None:
        return None
    key, pos = controller._key(), controller._pos()
    if (unresolved.get(BELL) == "unknown" and still_clean(
            getattr(controller,"identified_bell",None), int(a.blstats.time),int(a.step_count),key,pos,ids)):
        unresolved.pop(BELL)
    if not unresolved:
        return "ready"
    if getattr(controller,"scrambled",False) and BOOK in unresolved:
        unresolved[BOOK] = "cursed"
    cursed = "cursed" in unresolved.values()
    if not cursed and still_clean(getattr(controller,"purified",None), int(a.blstats.time),
                                  int(a.step_count), key, pos, ids):
        return "ready"
    # A real shrill ring proves the Bell fired. Do not spend its timing
    # window identifying things. A cursed Book is rejected by deadbook.
    if controller.rung is not None:
        return None if cursed else "ready"
    if not controller.attempts.get((key,"purify"),0):
        safe = [i for i in stock(a,"remove curse") if label(i) == "blessed" and i.status == i.BLESSED]
        if safe:
            return "purify",safe[0]
    # Holy water can bless or uncurse the item. Insist on the
    # actual water label. Re-evaluate the live inventory after every dip.
    from . import power_route
    holy = next((i for i in a.inventory.items if i.shop_status == i.NOT_SHOP
                 and not i.equipped and i.is_unambiguous() and i.object == power_route.WATER_POTION
                 and i.status == i.BLESSED and i.text == ("a potion of holy water" if i.count == 1
                     else str(int(i.count)) + " potions of holy water")), None)
    if holy is not None:
        from . import recoil29
        if recoil29.matches(a,holy):
            tried = getattr(controller,"washed",set())
            for name in (BELL,BOOK,HOLDER):
                if (name in unresolved and name not in tried
                        and (not cursed or unresolved[name]=="cursed")):
                    return "wash",(kit[name],holy,name)
    if cursed:
        return None
    if controller.attempts.get((key,"inspect"),0) < 3:
        scrolls = stock(a,"identify")
        if scrolls:
            for name in (BELL,BOOK,HOLDER):
                if name in unresolved:
                    return "inspect",(scrolls[0],kit[name])
    if BELL not in unresolved:
        return "ready"
    # No reliable test left. Unknown is still unknown. One real attempt
    # can summon undead, so require a healthy, armored hero, a quiet
    # square and the unique Bell glyph. The Book still needs a witnessed
    # shrill ring. After failure wait for new supplies, never ring in a loop.
    from . import quest_bell
    b = a.blstats
    if (controller.attempts.get((key,"ring"),0) or not quest_bell.is_bell(kit[BELL])
            or b.hitpoints < max(60,0.8*b.max_hitpoints) or b.armor_class > 0
            or b.carrying_capacity or b.hunger_state > 1 or a.no_free_hand()
            or a._hurt_recently(6) or a.get_visible_monsters() or a.global_logic.dive.shot_recently()):
        return None
    return "ready"


def act(controller, kind, value):
    from . import power_route
    a = controller.agent
    key, pos = controller._key(),controller._pos()
    turn = int(a.blstats.time)
    before = identity(a,controller._artifacts())
    if before is None:
        return
    if kind == "wash":
        item, water, name = value
        controller.__dict__.setdefault("washed",set()).add(name)
        power_route._dip(a,item,water,"Treat invocation artifact with observed holy water")
        return
    if kind == "inspect":
        scroll, wanted = value
        a._ritual_focus = (a.inventory.items.get_letter(wanted), int(wanted.glyphs[0]))
        old = wanted.text
        try:
            power_route._read(a,scroll,"Identify invocation artifact before ringing")
        finally:
            a._ritual_focus = None
        # A newly identified charged tool can omit the UNCURSED label.
        # Limit the exception to an actual identify action and a change
        # to a canonical charge display for that same Bell.
        updated = controller._artifacts()
        if (wanted is not None and wanted.object.name == "Bell of Opening"
                and controller._key() == key and controller._pos() == pos
                and 1 <= int(a.blstats.time)-turn <= 2 and controller._safe()
                and identity(a,updated) == before and updated[BELL].text != old
                and re.fullmatch(r"the Bell of Opening \([0-9]+:[1-9][0-9]*\)", updated[BELL].text or "")):
            controller.identified_bell = int(a.blstats.time),int(a.step_count),key,pos,before
        return
    count = sum(int(i.count) for i in stock(a,"remove curse"))
    power_route._read(a,value,"Remove curses from the complete invocation kit")
    msg = a.message or ""
    if (controller._key() != key or controller._pos() != pos or not controller._safe()
            or not 1 <= int(a.blstats.time)-turn <= 2 or "You feel like someone is helping you." not in msg
            or any(t in msg.lower() for t in ("disintegrates","malignant aura","curse you"))
            or identity(a,controller._artifacts()) != before
            or sum(int(i.count) for i in stock(a,"remove curse")) != count-1):
        return
    controller.purified = int(a.blstats.time),int(a.step_count),key,pos,before
    controller.scrambled = False
