"""Budget training, travel and recovery from actual experience gained and available resources."""
from collections import deque
import numpy as np
import nle.nethack as nh
from .character import Character
from .item import Item
from .glyph import G, Hunger, SS
from .strategy import Strategy
from . import journey, readiness, phase_plan, passage_budget

FRAGILE = (Character.HEALER, Character.TOURIST, Character.WIZARD, Character.ROGUE)


def adaptive(a):
    """The Healer has known medicine. Avoid spending the same risk budget on every role."""
    return a.character.role == Character.HEALER


def excursion(gl):
    """Reconsider a sterile training floor only after spending the role's full training budget."""
    a = gl.agent
    if adaptive(a):
        return True
    b = a.blstats
    return (b.time-gl._since_xl >= 1200 and b.armor_class <= 7
            and b.experience_points < 520 and slow(gl) and not a.prayer_failed)


def update(gl):
    """Update once per game turn from live observations, even if the hero skipped time."""
    a = gl.agent
    b = a.blstats
    now, xp, xl = int(b.time), int(b.experience_points), int(b.experience_level)
    if a.character.role not in FRAGILE or xl < 4 or xl > 7:
        return
    if getattr(gl, "_pace_xl", None) != xl:
        gl._pace_xl, gl._pace_start, gl._earned = xl, now, now
        gl._window = deque()
        gl._sweeps = 0
    q = gl._window
    if not q or xp != q[-1][1]:
        gl._earned = now
    if not q or xp != q[-1][1] or now - q[-1][0] >= 20:
        q.append((now, xp))
    while len(q) >= 2 and q[1][0] <= now - 540:
        q.popleft()
    if not b.dungeon_number and b.depth <= 3:
        level = a.current_level()
        if not hasattr(level, "_visited_near"):
            level._visited_near = np.full(level.walkable.shape, -10000, np.int32)
        y,x = int(b.y),int(b.x)
        level._visited_near[max(0,y-3):y+4,max(0,x-5):x+6] = now


def slow(gl):
    """A long interval without XP or poor XP per turn over a whole window."""
    b = gl.agent.blstats
    if getattr(gl, "_pace_xl", None) != b.experience_level or not getattr(gl,"_window",None):
        return False
    start, xp = gl._window[0]
    elapsed = b.time - start
    return (b.time-gl._earned >= 215 or
            (elapsed >= 490 and 100*(b.experience_points-xp) < 3*elapsed))


def insurance(a):
    """An exit first. A known emergency dose is useful but cannot cross water."""
    if phase_plan.supplies(a)[0]:
        return True
    b = a.blstats
    for i in a.inventory.items:
        if i.shop_status != Item.NOT_SHOP or i.status == Item.CURSED or not i.is_unambiguous():
            continue
        if i.category == nh.POTION_CLASS and i.object.name in ("extra healing","full healing"):
            return True
        if i.category == nh.SCROLL_CLASS and i.object.name == "teleportation" and not b.prop_mask:
            return True
    return False


def prepared(d):
    """Replace a long unproductive tail, never the first part of the level."""
    a = d.agent
    gl, b = a.global_logic, a.blstats
    xl = int(b.experience_level)
    if (xl not in (6,7) or b.dungeon_number or b.depth>3 or d.diving or d.pick_trip
            or a.character.role not in FRAGILE or not slow(gl) or b.hitpoints < 36
            or b.hitpoints*5 < 4*b.max_hitpoints or b.hunger_state >= Hunger.HUNGRY
            or b.prop_mask or b.carrying_capacity or a.prayer_failed):
        return False
    elapsed = b.time - gl._pace_start
    if elapsed < 680 or (xl==7 and b.experience_points >= 1110):
        return False
    tool = d.digging_tool() is not None
    if not tool and (xl<7 or elapsed<1450 or b.armor_class>6):
        return False
    if tool and (b.armor_class>7 or (xl==6 and b.experience_points>=562)):
        return False
    if (not journey.mobile(a) or not a.is_safe_to_pray(850) or gl.known._unpaid()
            or not journey.can_use_route(a)):
        return False
    return insurance(a) or (b.armor_class<=4 and b.hitpoints>=46 and bool(journey.reserves(a)))


def ready(d):
    """Delay only an ordinary low-health departure when recovery is affordable. Hard cap 112 turns."""
    a = d.agent
    b = a.blstats
    if (a.character.role not in FRAGILE or d.diving or b.dungeon_number or b.depth>4
            or a.prayer_failed or b.prop_mask or b.hunger_state>=Hunger.HUNGRY
            or b.hitpoints*5>=3*b.max_hitpoints or b.experience_level<5
            or b.depth+b.experience_level>9 or b.time>=getattr(d,"_wait_until",float("inf"))):
        return True
    if insurance(a) or not (journey.reserves(a) or a.is_safe_to_pray(900)):
        return True
    if not hasattr(d,"_wait_until"):
        d._wait_until = int(b.time)+112
        a.log("COMPASS wait before committing to descent")
    return False


def can_walk(gl):
    a,d = gl.agent,gl.dive
    b = a.blstats
    if getattr(gl, "_d2_active", False) or (hasattr(gl, "_d2_active") and b.depth == 2
                                           and (gl._grind_level() or 1) == 1):
        return False  # yield to travel including a return interrupted by a sweep
    return (not d.diving and not d.pick_trip and not journey.going(gl)
            and b.dungeon_number == 0 and b.depth <= 3 and b.experience_level in (4,5,6,7)
            and a.character.role in FRAGILE and b.hitpoints >= 20
            and 4*b.hitpoints >= 3*b.max_hitpoints and not a.prayer_failed
            and not b.carrying_capacity and not b.prop_mask and not a.in_pit()
            and b.hunger_state < Hunger.HUNGRY and not a._hurt_recently(6)
            and not d.shot_recently() and not a.get_visible_monsters()
            and (a.inventory.engraving_below_me or "").lower() != "elbereth"
            and not gl.known._unpaid() and not a.hands_welded() and not a.character.prop.polymorph)


def route(gl):
    """Make a bounded sweep through familiar dry ground when ordinary wall searches stop paying."""
    a = gl.agent
    b = a.blstats
    if (gl.dive.diving or not slow(gl) or b.time-gl._earned<145 or gl._sweeps>=5
            or b.time<getattr(gl,"_next_sweep",0) or not can_walk(gl)
            or (gl._grind_level() or 1) != b.depth or not readiness.quiet(a,6)):
        return None
    lv = a.current_level()
    if not hasattr(lv,"_visited_near") or lv.objects[b.y,b.x] not in passage_budget.DRY:
        return None
    dist = a.bfs()
    room = ((lv.objects==SS.S_room) | (lv.objects==SS.S_darkroom)) & lv.walkable & lv.was_on
    candidates = (room & (dist>=10) & (dist<=33) & ~lv.shop & ~lv.shop_interior
                  & (lv._visited_near < b.time-130) & ~lv.forbidden & (lv.forbidden_until<=b.time)
                  & (lv.petrify_until<=b.time))
    if not candidates.any():
        return None
    options = []
    for y,x in zip(*candidates.nonzero()):
        y,x = int(y),int(x)
        if not (1<=y<room.shape[0]-1 and 1<=x<room.shape[1]-1):
            continue
        age = min(660,int(b.time-lv._visited_near[y,x]))
        width = int(room[y-1:y+2,x-1:x+2].sum())
        if width < 3:
            continue
        options.append((age+width*11-6*abs(20-int(dist[y,x])),y,x))
    for _,y,x in sorted(options, reverse=True)[:5]:
        path = a.path(int(b.y),int(b.x),y,x,dis=dist)[1:]
        if all(safe(a,lv,p) for p in path):
            return path
    return None


def safe(a,lv,p):
    return (lv.was_on[p] and lv.walkable[p] and not lv.shop[p] and not lv.shop_interior[p]
            and not lv.forbidden[p] and lv.forbidden_until[p]<=a.blstats.time
            and lv.petrify_until[p]<=a.blstats.time and p not in lv.stair_destination
            and (lv.objects[p] in passage_budget.DRY or lv.objects[p] in G.DOOR_OPENED)
            and a.glyphs[p] not in G.PETS and a.glyphs[p] not in G.TRAPS
            and not a.monster_tracker.monster_mask[p] and not a.monster_tracker.peaceful_monster_mask[p])


@Strategy.wrap
def sweep(gl):
    path = route(gl)
    if not path:
        yield False
        return
    yield True
    a = gl.agent
    lv = a.current_level()
    gl._next_sweep = int(a.blstats.time)+175
    gl._sweeps += 1
    a.log(f"COMPASS revisit room after {a.blstats.time-gl._earned} turns without experience")
    here = int(a.blstats.y),int(a.blstats.x)
    for pos in path[:33]:
        b = a.blstats
        if (lv is not a.current_level() or (b.y,b.x)!=here or not can_walk(gl)
                or not safe(a,lv,pos) or a.bfs()[pos]!=1 or not slow(gl)):
            return
        a.move(*pos)
        here = pos


def better_than_healing(plan):
    if plan is None:
        return False
    kind,_,reason,_ = plan
    return (kind in ("read","zapself","climb","zapdown") or
            (kind=="zap" and (reason=="displace pursuer" or reason.startswith("known sleep at "))))
