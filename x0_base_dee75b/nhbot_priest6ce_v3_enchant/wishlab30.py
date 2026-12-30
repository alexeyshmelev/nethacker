"""Spend a spare wish only on current inventory evidence.

When a new cursed stack did not merge, consume one of its scrolls
for the shallow leg. The original pair stays intact for Gehennom.
The existing landing and return controller still requires its usual
observed prompt, confirmed transition and one-scroll decrement.
"""
import re


def available(a):
    from . import homeward, invocation, mission, quest_bell
    from .item import flatten_items
    d=a.global_logic.dive
    glyphs=a._observation.get("inv_glyphs")
    return (glyphs is not None and homeward.REAL not in glyphs
            and not quest_bell.carrying(a) and mission.can_use_route(a)
            and not any(hasattr(a,k) for k in ("_book_route","_tower_search","_shrine12","_spire"))
            and getattr(d,"_bell_route",None) is None
            and not any(invocation.known_name(i) in invocation.ARTIFACTS
                        for i in flatten_items(a.inventory.items)))


def charges(w):
    # objnam.c puts the charge field AFTER "named #EMPT". Take only
    # a real parsed field at the end of the current inventory label.
    uses=getattr(w,"uses",None)
    label=w.text or ""
    if (not uses or not re.fullmatch("[0-9]+:[0-9]+",uses)
            or not label.endswith(" ("+uses+")")
            or " called " in label or label.count(" named ")>1):
        return None
    if " named " in label and not label.endswith(" named #EMPT ("+uses+")"):
        return None
    return tuple(map(int,uses.split(":")))


def live(a,w):
    status=charges(w)
    if status is None or status[1]<=0:
        return False
    if w.comment=="EMPT":
        # A stale empty name is overridden only by a real observed
        # recharge of this same wand and a new positive charge field.
        from . import handoff
        mark=getattr(a,"_backtrail_full",None)
        return bool(status[0]==1 and getattr(a,"_wish_recharged",False)
                    and mark and mark[0]==handoff.identity(a,w))
    return not a.inventory.is_known_empty(w)


def place(a):
    b=a.blstats
    return a.current_level().key(),int(b.y),int(b.x)


def stamp(a,w):
    from . import handoff
    a._wishlab_wand=(handoff.identity(a,w),place(a),int(a.blstats.time),int(a.step_count))


def traceable(a,w):
    # A wand of unknown charges can pay the one intentional wish only
    # if this same wand was just used in the ordinary route. Subsequent
    # attempts require a witnessed empty result in the native loop.
    from . import handoff
    mark=getattr(a,"_wishlab_wand",None)
    return bool(mark and mark[0]==handoff.identity(a,w) and mark[1]==place(a)
                and 0<=a.blstats.time-mark[2]<=4 and 0<=a.step_count-mark[3]<=140)


def zap(a,w,stack):
    from . import handoff, mission, power_route, recoil29
    original=handoff.identity(a,stack)
    prior={a.inventory.items.get_letter(i) for i in a.inventory.items}
    origin=place(a)
    when=int(a.blstats.time)
    step=int(a.step_count)
    a._wishlab_split=None
    a._wishlab_observed=None
    a._wishlab_waiting=True
    try:
        a.zap(w,None)
        message=a.message or ""
        a.inventory.items.update(force=True)
    finally:
        a._wishlab_waiting=False
    key=getattr(a,"_wishlab_observed",None)
    if (key is None or key[0] in prior or key[1]!=original[1]
            or place(a)!=origin or not 0<=a.blstats.time-when<=2
            or not 1<=a.step_count-step<=100 or getattr(a,"_wish_pending",None)
            or not recoil29.fresh(a._observation,a.blstats) or any(a._observation.get("misc",(1,)))):
        return message
    pair=handoff.matching(a,original)
    extra=handoff.matching(a,key)
    if (pair is not None and pair.count==2 and pair.text==stack.text
            and extra is not None and extra.count in (1,2)
            and all(mission.readable(a,i) and recoil29.matches(a,i) for i in (extra,pair))):
        a._wishlab_split=(original,pair.text,key,extra.text,int(extra.count),
                          origin,int(a.blstats.time),int(a.step_count))
    return message


def first(a,stack):
    receipt=getattr(a,"_wishlab_split",None)
    if receipt is None:
        return stack
    # Single opportunity. Any interruption falls back to original play.
    a._wishlab_split=None
    from . import handoff, mission, power_route, recoil29, tele_route
    pair,old,key,label,n,origin,turn,step=receipt
    b=a.blstats
    if (b.dungeon_number or b.prop_mask or a.resumed_game or place(a)!=origin
            or int(b.time)!=turn or int(a.step_count)!=step or not available(a)
            or getattr(a,"_wish_pending",None) or not power_route.tc_active(a)
            or not recoil29.fresh(a._observation,b) or any(a._observation.get("misc",(1,)))
            or stack is not tele_route.tele_scrolls(a) or stack.count!=2 or stack.text!=old
            or handoff.identity(a,stack)!=pair or key[0]==pair[0] or key[1]!=pair[1]):
        return stack
    spare=handoff.matching(a,key)
    if (spare is None or spare.count!=n or spare.text!=label
            or not all(mission.readable(a,i) and recoil29.matches(a,i) for i in (stack,spare))):
        return stack
    return spare
