"""Preserve an escape from a very early controlled descent.

The normal strategy needs two scrolls. A third lets the hero survive
a low-level landing and return to train. Never spend the two outbound
scrolls on preparation. Never use a second charging scroll on this wand.
"""
import re


def effort(a, wand, stack):
    from . import backtrail30, handoff, power_route, recoil29, tele_route
    b=a.blstats
    d=a.global_logic.dive
    # Called only by the existing guarded departure. A quiet early floor
    # can afford more turns than a mid-dive or Castle landing.
    if (b.depth>3 or d.diving or not backtrail30.training(a)
            or b.hitpoints<b.max_hitpoints or a.in_pit() or d.levitating()
            or getattr(a,"_recoil_used",False) or getattr(a,"_tele_zaps",0)<1
            or not getattr(a,"_charging_asked",False) or b.time<1):
        return False
    lv=a.current_level()
    p=(int(b.y),int(b.x))
    from .glyph import G
    if (lv.objects[p] not in G.FLOOR or lv.shop[p] or lv.shop_interior[p] or p in lv.altars
            or lv.forbidden[p] or lv.petrify_until[p]>b.time or lv.forbidden_until[p]>b.time
            or any(i.shop_status==i.UNPAID for i in a.inventory.items)
            or any(g in G.INVISIBLE_MON for g in a.glyphs[max(0,p[0]-7):p[0]+8,max(0,p[1]-7):p[1]+8].flat)
            or (a.monster_tracker.monster_mask & ~a.monster_tracker.peaceful_monster_mask).any()):
        return False
    skey=handoff.identity(a,stack)
    wkey=handoff.identity(a,wand)
    from . import wishlab30
    label=wand.text or ""
    uses=wishlab30.charges(wand)
    state=getattr(a,"_kedge",None)
    if uses is None and state is None and not wishlab30.traceable(a,wand):
        return False
    if uses is not None and uses[1]!=0:
        return False
    signature=(lv.key(),p,skey,stack.text,wkey,label)
    t=int(b.time)
    if state is None:
        a._kedge=state=dict(signature=signature,start=t,step=int(a.step_count),turn=t-1,n=0)
    if (state["signature"]!=signature or state["n"]>=96 or not 1<=t-state["turn"]<=2
            or not 0<=t-state["start"]<100 or not 0<=a.step_count-state["step"]<420):
        return False
    # Only the actual (0:0) label authorizes a recharge. Do not rely on
    # a guessed charge count or unidentified scroll. A second recharge
    # would explode even when the wand is completely empty.
    if uses==(0,0) and not tele_route._recharged(a,wand):
        scroll=tele_route.charging_scroll(a)
        if (scroll is not None and scroll.shop_status==scroll.NOT_SHOP
                and scroll.status==scroll.BLESSED and " blessed " in " "+scroll.text.split(" named ")[0].split(" called ")[0]+" "
                and scroll.is_unambiguous() and scroll.object==tele_route.CHARGING_SCROLL
                and recoil29.matches(a,scroll) and not power_route.known_cursed(scroll)):
            state["n"]=96
            tele_route._read_charging(a,wand,scroll)
            a._kedge_blue=(wkey,int(a.blstats.time),int(a.step_count))
            return True
    # NetHack zappable gives a spent wand one last wish with probability
    # 1/121 per turn. Exit at the first response other than Nothing happens.
    # No attempts between turns, while hungry or under visible attack.
    if re.search(r"[(][0-9]+:-[0-9]+[)]",label):
        return False
    state["turn"]=t
    state["n"]+=1
    old=getattr(a,"wish_text",None)
    a._backtrail_spent=True
    a.wish_text=tele_route.WISH_TELE_SCROLLS
    try:
        message=wishlab30.zap(a,wand,stack)
    finally:
        a.wish_text=old
    left=handoff.matching(a,skey)
    if left is not None and recoil29.matches(a,left) and left.count>=2:
        a._tele_letter=skey[0]
        if (left.count==2 and left.text==signature[3] and "Nothing happens" in message
                and "wrest" not in message and "wish for an object" not in message
                and 1<=a.blstats.time-t<=2 and state["n"]<96):
            a._backtrail_spent=False
    return True


def equip(d):
    # This runs only inside recoil.train, after an actual return and the
    # original quiet, safe floor and emergency checks. Normal training on
    # D1 has its own inventory routine. Diving does not run that routine.
    from . import power, power_route, recoil29, tele_route
    a=d.agent
    b=a.blstats
    r=getattr(a,"_recoil_return",None)
    if (not r or not d.diving or not getattr(a,"_recoil_used",False)
            or not getattr(a,"_tele_route_done",False) or getattr(a,"_kedge_armored",False)
            or not 0<=b.time-r["start"]<=20 or len(list(a.inventory.items))>=49
            or a.get_visible_monsters() or a._hurt_recently(5) or d.shot_recently()
            or b.armor_class<=-5 or a.no_free_hand() or a.hands_welded()
            or getattr(a,"wish_text",None) or getattr(a,"_wish_pending",None)):
        return False
    from . import wishlab30
    if not wishlab30.available(a):
        return False
    wand=tele_route.wishing_wand(a)
    if (wand is None or wand.shop_status!=wand.NOT_SHOP or wand.status==wand.CURSED
            or power_route.known_cursed(wand) or not recoil29.matches(a,wand)
            or not wishlab30.live(a,wand)
            or power.wish_text(a)!=power.WISH_GDSM):
        return False
    a._kedge_armored=True
    old=getattr(a,"wish_text",None)
    a.wish_text=power.WISH_GDSM
    try:
        a.zap(wand,None)
        a.inventory.items.update(force=True)
    finally:
        a.wish_text=old
    return True
