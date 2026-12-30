"""Preserve training kill evidence and take clear shots at closing threats."""
import re
from nle.nethack import actions as A
from .glyph import G
from . import utils
from .combat.monster_utils import EXPLODING_MONSTERS, ONLY_RANGED_SLOW_MONSTERS

STEP = ((-1,0),(0,-1),(0,1),(1,0))
RAYS = {(-1,0):A.CompassDirection.N,(1,0):A.CompassDirection.S,
        (0,-1):A.CompassDirection.W,(0,1):A.CompassDirection.E,
        (-1,-1):A.CompassDirection.NW,(-1,1):A.CompassDirection.NE,
        (1,-1):A.CompassDirection.SW,(1,1):A.CompassDirection.SE}
ROW = re.compile(r"([a-zA-Z])\s+-\s*force bolt\s+1\s+attack\s+(\d+)%\s+(\d+)%")


def early(a):
    b = a.blstats
    d = a.global_logic.dive
    return (a.character.role==a.character.WIZARD and b.dungeon_number==0
            and 1<=b.depth<=4 and b.level_number==b.depth and not a.resumed_game
            and not d.diving and not d.rescue and not d.pick_trip
            and not b.prop_mask and not a.character.prop.polymorph and not a._terrain_view)


def note(a,dy,dx):
    # The existing tracker accepts a compass string. It verifies the kill
    # message and preserves older corpse ages. This does not invent a meal.
    if (dy,dx) in RAYS:
        b = a.blstats
        a._note_attack(direction=a.calc_direction(b.y,b.x,b.y+dy,b.x+dx))
        a._arc_notes = getattr(a,"_arc_notes",0)+1
        if 0<int(b.time)-getattr(a,"_arc_step_turn",-99)<=2:
            a._arc_follow = getattr(a,"_arc_follow",0)+1
            a._arc_step_turn = -99


def dist(p,q):
    return max(abs(p[0]-q[0]),abs(p[1]-q[1]))


def clear(a,lv,start,target):
    n = dist(start,target)
    dy,dx = target[0]-start[0],target[1]-start[1]
    if not 1<=n<=6 or (dy and dx and abs(dy)!=abs(dx)):
        return None
    sy,sx = dy//n,dx//n
    h,w = a.glyphs.shape
    origin = a.blstats.y,a.blstats.x
    mt = a.monster_tracker
    for i in range(1,14):
        y,x = start[0]+i*sy,start[1]+i*sx
        if not (0<=y<h and 0<=x<w):
            break
        q = y,x
        g = a.glyphs[q]
        if (lv.shop[q] or lv.shop_interior[q] or q in lv.altars or not lv.seen[q]
                or mt.peaceful_monster_mask[q] or g in G.PETS or g in G.INVISIBLE_MON):
            return None
        if q==target:
            if g not in G.MONS or not mt.monster_mask[q]:
                return None
            continue
        if q==origin and lv.objects[q] in G.VISIBLE_FLOOR:
            continue
        if mt.monster_mask[q]:
            return None
        if g in G.WALL and i>n:
            break
        if g not in G.VISIBLE_FLOOR or not lv.walkable[q]:
            return None
    return sy,sx


def plan(a,action,monsters,legacy):
    b,c = a.blstats,a.character
    t = int(b.time)
    d = a.global_logic.dive
    if (not early(a) or not 1<=len(monsters)<=3
            or action[0] not in ("move","go_to","wait","ranged","melee","kick")
            or t<getattr(a,"_arc_after",0) or t>=19500 or b.energy<10 or b.strength<4
            or (legacy and getattr(a,"_arc_checks",0)>=96)
            or b.hunger_state>=3 or (b.hunger_state==2 and b.intelligence<15)
            or b.carrying_capacity or b.hitpoints<10 or a.prayer_failed or a.no_free_hand()
            or a._is_reading_message_or_popup or any(a._observation["misc"])
            or a.inventory.engraving_below_me or a.in_pit() or d.levitating()
            or t<getattr(a,"_cast_refused_until",-1)
            or a._last_turn-a.last_cast_fail_turn.get("force bolt",-1000)<3):
        return None
    if not legacy and (not c.known_spells.get("force bolt")
                       or c.spell_fail_chance.get("force bolt",1)>.15):
        return None
    start = int(b.y),int(b.x)
    if getattr(a,"_beartrap_at",None)==(0,b.depth,*start):
        return None
    lv = a.current_level()
    if (lv.key()!=(0,b.depth) or lv.shop[start] or lv.shop_interior[start] or start in lv.altars
            or a.global_logic.known._unpaid()
            or utils.any_in(a.glyphs,G.INVISIBLE_MON,G.SWALLOW,G.GUARD,G.SHOPKEEPER)):
        return None
    live = {(int(m[1]),int(m[2])) for m in monsters}
    if live!={(int(m[1]),int(m[2])) for m in a.get_visible_monsters()}:
        return None
    mt = a.monster_tracker
    if int((mt.monster_mask & ~mt.peaceful_monster_mask).sum())!=len(live):
        return None
    targets = []
    for _,y,x,mon,_ in monsters:
        q = int(y),int(x)
        speed = int(getattr(mon,"mmove",0))
        danger = int(getattr(mon,"difficulty",0))
        if (speed<=0 or mon.mname in EXPLODING_MONSTERS or mon.mname in ONLY_RANGED_SLOW_MONSTERS
                or mon.mname=="unknown" or a.glyphs[q] not in G.MONS
                or a.glyphs[q] in G.PETS or a.monster_tracker.peaceful_monster_mask[q]
                or lv.shop[q] or lv.shop_interior[q]):
            return None
        targets.append((dist(start,q),-speed,-danger,q))
    targets.sort()
    closest = targets[0][0]
    if closest>5 or (len(targets)==1 and -targets[0][1]<=12 and -targets[0][2]<3):
        return None
    # Keep every existing spell action and all native ranged decisions in
    # engines that already cast. Older branches only parse Healer spells.
    for n,_,_,target in targets:
        if n>closest:
            break
        direction = clear(a,lv,start,target)
        if direction is not None:
            if legacy and getattr(a,"_arc_shots",0)<48:
                return ("arc",*direction)
            return None
    if (legacy or action[0] not in ("move","go_to","wait") or closest<2 or d.shot_recently()
            or a._hurt_recently(3) or getattr(a,"_arc_moves",0)>=24
            or t<getattr(a,"_arc_move_after",0) or lv.objects[start] not in G.VISIBLE_FLOOR):
        return None
    h,w = a.glyphs.shape
    dis = a.bfs()
    options = []
    for dy,dx in STEP:
        q = start[0]+dy,start[1]+dx
        if not (0<=q[0]<h and 0<=q[1]<w):
            continue
        if (dis[q]!=1 or not lv.walkable[q] or not lv.seen[q] or lv.shop[q] or lv.shop_interior[q]
                or a.glyphs[q] not in G.VISIBLE_FLOOR or lv.objects[q] not in G.VISIBLE_FLOOR
                or q in lv.altars or q in lv.sessile or lv.forbidden[q]
                or lv.forbidden_until[q]>=t or lv.petrify_until[q]>=t
                or a.monster_tracker.monster_mask[q] or a.monster_tracker.peaceful_monster_mask[q]):
            continue
        # A normal pursuer can move once. A fast one can move twice.
        # Do not let a step into line grant any visible opponent a free hit.
        if any(dist(q,p)<max(closest,1+(-speed+11)//12) for _,speed,_,p in targets):
            continue
        for n,speed,neg_danger,target in targets:
            if n>closest:
                break
            if clear(a,lv,q,target) is not None:
                options.append((speed,neg_danger,-dist(q,target),q,("move",dy,dx)))
    if options:
        step = min(options)[-1]
        if step!=action:
            return step
    return None


def select(rows):
    if (not rows or len(rows)<3 or rows[0]!="Choose which spell to cast"
            or not rows[1].startswith("Name")):
        return None
    found = [m for line in rows[2:] if (m:=ROW.fullmatch(line))]
    if len(found)==1 and int(found[0][2])<=15 and int(found[0][3])>0:
        return found[0][1]
    return None


def fire(a,dy,dx):
    # Legacy cast() uses a compass string as a keystroke. Require a live
    # spell menu, a retained spell and then the actual direction prompt.
    t = int(a.blstats.time)
    a._arc_after = t+50
    a._arc_checks = getattr(a,"_arc_checks",0)+1
    def answer():
        rows = a.single_popup
        key = select(rows)
        if not key:
            if rows:
                yield A.Command.ESC
            return
        yield key
        if "In what direction?" not in a.single_message:
            return
        note(a,dy,dx)
        a._arc_shots = getattr(a,"_arc_shots",0)+1
        a._arc_after = t+1
        yield RAYS[dy,dx]
    with a.atom_operation():
        a.step(A.Command.CAST,answer())
