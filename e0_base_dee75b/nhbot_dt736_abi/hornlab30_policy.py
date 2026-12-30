"""Give the Castle sentry sight and one immediate reassessment before resuming the dig."""


def medium(item, names, wand, lamp, scroll, explicit, empty):
    """Use a portable light first. A cursed light scroll would darken the room."""
    if (item.shop_status != item.NOT_SHOP or item.status == item.CURSED or item.equipped
            or "(lit)" in item.text or "empty " in item.text or not names):
        return None
    if lamp and names <= {"oil lamp","magic lamp","brass lantern"}:
        return 0,"lamp"
    if wand and names == {"light"} and not empty:
        return 1,"wand"
    if scroll and names == {"light"} and explicit:
        return 2,"scroll"
    return None


def source(a):
    import nle.nethack as nh
    from . import bullwork30, power, power_route
    choices = []
    for index,it in enumerate(a.inventory.items):
        if "(lit)" in (it.text or ""):
            return None
        if not it.text or it.category not in (nh.WAND_CLASS,nh.TOOL_CLASS,nh.SCROLL_CLASS):
            continue
        wand = it.category == nh.WAND_CLASS
        result = medium(it,{o.name for o in it.objs},wand,it.category == nh.TOOL_CLASS,
                        it.category == nh.SCROLL_CLASS,power_route.buc_known(it),
                        wand and power._empty(a,it))
        if (result and not power_route.known_cursed(it) and bullwork30.fresh(a,it)):
            choices.append((result[0],index,result[1],it))
    if choices:
        return min(choices)[2:]


def ready(a):
    from . import homeward, mission, utils
    from .glyph import G
    b = a.blstats
    p = a.character.prop
    return (not b.prop_mask and not p.polymorph and not p.blind and not p.stun and not p.confusion
            and not p.hallu and not p.stoned and b.hunger_state < 3 and b.carrying_capacity <= 1
            and not a._observation["misc"].any() and not utils.any_in(a.glyphs,G.SWALLOW)
            and not hasattr(a,"_shrine12") and "start" not in a.global_logic.homeward.tries
            and not (a.last_observation["inv_glyphs"]==homeward.REAL).any()
            and not getattr(a,"_wish_pending",None) and not getattr(a,"wish_text",None)
            and mission.can_use_route(a))


def light(c):
    """Once, only on a recognized Castle's quiet west landing before its long item tests."""
    a,d = c.agent,c.dive
    b = a.blstats
    key = 0,int(b.depth)
    if (not d.diving or getattr(d,"_hornlab_light",None) or not 25 <= b.depth <= 29
            or b.dungeon_number != 0 or b.depth != b.level_number or c.castle_key != key
            or b.x > 9 or a.current_level().key()!=key or d._visit_start[0]!=key
            or not 0 <= b.time-d._visit_start[1] <= 24 or d.on_medusa_level()
            or getattr(d,"_echo",{}).get(key,{}).get("illuminate")
            or b.hitpoints < max(30,0.65*b.max_hitpoints) or b.hunger_state >= 2
            or c.given_up or c._floating() or a._hurt_recently(4) or d.shot_recently()
            or b.time-d._eel_hold_turn <= 4 or d.on_scare_scroll()
            or not ready(a) or a.no_free_hand() or a.hands_welded()):
        return False
    choice = source(a)
    if not choice:
        return False
    import nle.nethack as nh
    from nle.nethack import actions as A
    from . import jf_config, power_route, utils
    from .glyph import G, SS
    lv = a.current_level()
    y,x = int(b.y),int(b.x)
    region = (slice(max(0,y-5),y+6),slice(max(0,x-5),x+6))
    terrain = lv.objects[region]
    glyphs = a.glyphs[region]
    if (not jf_config.LATE_FIXES or lv.shop[y,x] or lv.shop_interior[y,x]
            or d._wet_neighbours(y,x) or d.mino_guard._minos()
            or a.monster_tracker.monster_mask[region].any()
            or utils.any_in(glyphs,G.INVISIBLE_MON,G.PETS)
            or ((glyphs>=nh.GLYPH_WARNING_OFF)&(glyphs<nh.GLYPH_WARNING_OFF+nh.WARNCOUNT)).any()
            or ((terrain==-1)|(terrain==SS.S_darkroom)).sum()<16
            or (terrain==SS.S_room).sum()>=16
            or power_route.tc_known(a) or power_route._wish_route_pending(a)):
        return False
    kind,it = choice
    d._hornlab_light = (key,int(b.time),kind)
    a.log(f"HORNLAB illuminate {kind} D{b.depth} T{b.time} at {(y,x)}")
    if kind == "scroll":
        power_route._read(a,it,"illuminate the Castle's western maze")
    elif kind == "wand":
        a.zap(it,".")
        a.inventory.items.update(force=True)
    else:
        letter = a.inventory.items.get_letter(it)
        def keys():
            if "What do you want to use or apply?" in (a.single_message or ""):
                yield letter
        with a.atom_operation():
            a.step(A.Command.APPLY,keys())
        a.inventory.items.update(force=True)
    return True


def stamp(a):
    b = a.blstats
    return (a.current_level().key(),int(b.y),int(b.x),int(b.time),int(a.step_count))


def unchanged(start,end):
    return start[:3]==end[:3] and 0<=end[3]-start[3]<=1 and end[4]>start[4]


def follow(m,first,start):
    """Without an instrument the guard returns to a lower action immediately.
    Replan once from fresh observation. Never queue a blind second key.
    """
    if first[0] not in ("zap","read"):
        return
    a,d = m.agent,m.dive
    b = a.blstats
    prior = getattr(d,"_hornlab_follow",[])
    if (not d.diving or not 23 <= b.depth <= 29 or b.dungeon_number!=0 or b.depth!=b.level_number
            or len(prior)>=3 or (prior and prior[-1][1]==b.time)
            or not unchanged(start,stamp(a)) or a.current_level().key()!=(0,b.depth)
            or d.on_medusa_level() or d.on_scare_scroll() or b.time-d._eel_hold_turn<=4
            or not ready(a) or a._critically_low_hp() or m._prayer_first()
            or not m._in_scope()):
        return
    from . import bullwork30, utils
    from .glyph import G
    m._note()
    targets = m._minos()
    if (len(targets)!=1 or targets[0][0]>4 or a.monster_tracker.peaceful_monster_mask.any()
            or utils.any_in(a.glyphs,G.PETS,G.INVISIBLE_MON)):
        return
    choice = m._plan()
    if choice is None:
        return
    kind,arg,why = choice
    if kind=="zap":
        wand,direction,target = arg
        aim = m._line(target)
        if not aim or aim[0]!=direction or m._frozen(target):
            return
        sy,sx = aim[2]
        for i in range(1,aim[1]):
            p = b.y+i*sy,b.x+i*sx
            if (not a.current_level().walkable[p] or a.monster_tracker.monster_mask[p]
                    or a.current_level().shop[p] or a.current_level().shop_interior[p]):
                return
        # A fresh appearance can be tried once. Do not retry a refused shot.
        if (first[0]=="zap" and first[1][0].glyphs==wand.glyphs
                or not wand.is_unambiguous() and wand.glyphs[0] in a._last_resort_zapped):
            return
        item = wand
    elif kind in ("zapself","zapdown","read","drop_scare"):
        item = arg
        if kind=="read" and (not item.is_unambiguous() or first[0]=="read"):
            return
    elif kind=="dig":
        if (not m._frozen(targets[0]) or m._maybe_castle() or start[0] in d.undiggable
                or start[0] in d._door_heard or b.depth==29
                or any(getattr(row[3],"mname","")!="minotaur" for row in a.get_visible_monsters())):
            return
        item = None
    elif kind=="climb":
        item = None
    else:
        return
    if item is not None and (item.shop_status!=item.NOT_SHOP or item.status==item.CURSED
                             or not bullwork30.fresh(a,item)):
        return
    d.__dict__.setdefault("_hornlab_follow",[]).append((start[0],int(b.time),kind))
    a.log(f"HORNLAB reassess {first[0]} to {kind} at D{b.depth} T{b.time}")
    m._act(choice)
