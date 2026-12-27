"""Turn budget shared across training, inventory, emergency food and Castle access."""
import nle.nethack as nh
from .character import Character
from .glyph import Hunger, G
from .item import Item, flatten_items
from .level import Level
from .strategy import Strategy
from . import passage_budget, power, readiness

SLOW_START = (Character.HEALER, Character.TOURIST, Character.WIZARD,
              Character.ROGUE, Character.PRIEST, Character.KNIGHT)
MEALS = ("food ration", "cram ration", "K-ration", "C-ration", "lembas wafer",
         "pancake", "apple", "carrot", "orange", "pear", "melon", "banana",
         "fortune cookie", "cream pie", "candy bar", "lump of royal jelly")


def reserves(a):
    """Directly usable food only. Opening a tin or unpacking a bag costs time."""
    b = a.blstats
    if b.prop_mask or b.carrying_capacity >= 3 or a.character.prop.polymorph:
        return []
    return [i for i in a.inventory.items
            if i.category == nh.FOOD_CLASS and i.is_unambiguous()
            and i.object.name in MEALS and i.status != Item.CURSED
            and i.shop_status == Item.NOT_SHOP]


def meal_can_replace_guard(a):
    carried = a.edible_carried_food()
    if not carried:
        return False
    if a.blstats.hunger_state < Hunger.WEAK or not a.global_logic.dive._near_hostiles(3):
        return True
    # fight2 outranks the eater. A ration does not protect a hero about to faint.
    left = a.uhunger_weak_estimate() if a.blstats.hunger_state == Hunger.WEAK else 0
    return bool(left is not None and left > 12 and reserves(a))


def meals(a):
    food = a.edible_carried_food()
    if len(food) < 2 or a.blstats.hunger_state < Hunger.WEAK:
        return food
    direct = {id(i) for i in reserves(a)}
    return sorted(food,key=lambda i:id(i) not in direct)


def mobile(a):
    b = a.blstats
    return (not b.prop_mask and not b.carrying_capacity and not a.character.prop.polymorph
            and not a.prayer_failed and b.hunger_state < Hunger.HUNGRY
            and b.hitpoints >= 24 and 5*b.hitpoints >= 4*b.max_hitpoints
            and not a.hands_welded() and not a.in_pit() and not a._hurt_recently(5)
            and not a.global_logic.dive.shot_recently() and not a.get_visible_monsters()
            and a._prayer_holds_ok() and (a.is_safe_to_pray(850) or bool(reserves(a))))


def _branch_kit(d):
    # The engine checks for an identified, top-level, non-shop digging wand
    # without a known empty mark. A welded or blocked pick is not a reason to hunt.
    return d.digging_tool() is not None or d._tool_blocked() or d.digging_wand() is not None


def _branch_choice(d, probe):
    """Known entrance, unique complement, or a single reversible pair of candidates."""
    a = d.agent
    lv = a.current_level()
    if lv.dungeon_number != Level.DUNGEONS_OF_DOOM:
        return None
    stairs = [tuple(map(int, p)) for p in d._stairs_down(lv)]
    if not 1 <= len(stairs) <= 2:
        return None
    mines, unknown, main = [], [], []
    for p in stairs:
        dest = lv.stair_destination.get(p)
        if dest is None:
            unknown.append(p)
        elif dest[0] == (Level.GNOMISH_MINES, 1):
            mines.append(p)
        elif dest[0] == (0, lv.level_number+1):
            main.append(p)
        else:
            return None
    if len(mines) == 1:
        choices = mines
    elif len(main) == len(unknown) == 1 or (probe and len(unknown) == 2):
        choices = unknown
    else:
        return None
    dist = a.bfs()
    for p in choices:
        if ((lv.key(),p) in d._branch_skip or lv.shop[p] or lv.shop_interior[p]
                or lv.forbidden[p] or not 0 <= int(dist[p]) <= 32):
            return None
    return tuple(sorted(choices, key=lambda p:(int(dist[p]),p)))


def _branch_offer(gl, pace):
    """A short detour only while the entrance floor still caps random threats at four."""
    a,d = gl.agent,gl.dive
    b = a.blstats
    now,xl = int(b.time),int(b.experience_level)
    if (gl._pick_trip_done or gl._pick_trip_start is not None or d.diving or d.pick_trip
            or b.dungeon_number or b.depth not in (2,3) or xl not in (5,6)
            or b.depth+1+xl > 9 or b.experience_points >= (290 if xl==5 else 570)
            or now < getattr(gl,"_branch_review",0)):
        return False
    gl._branch_review = now+11
    role = a.character.role
    fragile = role in pace.FRAGILE
    if (not fragile and role not in (Character.RANGER, Character.CAVEMAN, Character.PRIEST)):
        return False
    age = now-gl._since_xl
    if age < (80 if fragile else 320) or (not fragile and b.armor_class > 5):
        return False
    if (b.hitpoints < 32 or 20*b.hitpoints < 17*b.max_hitpoints or b.armor_class > 8
            or not mobile(a) or not can_use_route(a) or gl.known._unpaid()
            or _branch_kit(d) or d._local_tool_spot() is not None):
        return False
    insured = pace.insurance(a)
    ready = a.is_safe_to_pray(850)
    if not ready and not (insured and reserves(a)):
        return False
    if b.armor_class > 6 and not (insured and ready):
        return False
    if not (insured or b.armor_class <= 4 or a.has_pet or
            (role == Character.WIZARD and b.energy >= 10)):
        return False
    pair = ready and (insured or b.armor_class <= 4)
    options = _branch_choice(d,pair)
    if not options:
        return False
    if getattr(gl,"_d2_active",False):
        gl._d2_active = False
        gl._relocate_until = 0
    gl._pick_trip_start = now
    gl._from_depth = int(b.depth)
    gl._stair = options[0]
    gl._branch_options = options
    gl._branch_tried = set()
    gl._branch_returned = False
    gl._branch_landed = False
    gl._branch_steps = 0
    gl._branch_wait = 0
    gl._branch_insured = insured
    a.log(f"BRANCH departing XL{xl} from D{b.depth} via {options}")
    return True


def _branch_end(gl, reason):
    if not gl._pick_trip_done:
        gl._pick_trip_done = True
        gl.dive.pick_trip = False
        gl.agent.log(f"BRANCH end {reason} after {gl.agent.blstats.time-gl._pick_trip_start} turns")


def _branch_tick(gl):
    """Count game turns while other strategies, including combat, have priority."""
    a,d = gl.agent,gl.dive
    b = a.blstats
    elapsed = int(b.time)-gl._pick_trip_start
    if _branch_kit(d):
        return _branch_end(gl,"equipment")
    if (d.diving or elapsed >= 420 or b.experience_level not in (5,6)
            or b.depth+b.experience_level > 9 or a.prayer_failed or d.shot_recently()
            or b.hunger_state >= Hunger.HUNGRY or b.prop_mask or b.carrying_capacity
            or b.hitpoints < 23 or 3*b.hitpoints < 2*b.max_hitpoints or a.in_pit()
            or a.character.prop.polymorph or a.hands_welded() or not can_use_route(a)):
        return _branch_end(gl,"safety")
    if b.dungeon_number == Level.GNOMISH_MINES and b.level_number == 1:
        if gl._stair not in gl._branch_tried or b.depth != gl._from_depth+1:
            return _branch_end(gl,"unexpected landing")
        if not gl._branch_landed:
            gl._branch_landed = True
            a.log("BRANCH searching Mines 1")
        return
    if (gl._branch_landed or b.dungeon_number or elapsed >= 90 or
            b.depth not in (gl._from_depth, gl._from_depth+1)):
        return _branch_end(gl,"route closed")
    if b.depth != gl._from_depth and (gl._branch_returned or len(gl._branch_options) != 2
                                       or gl._branch_tried != {gl._branch_options[0]}):
        return _branch_end(gl,"unexpected floor")


def _d2_ready(gl, pace):
    a, d = gl.agent, gl.dive
    b = a.blstats
    if (b.depth != 1 or b.dungeon_number or b.experience_level != 6
            or a.character.role not in pace.FRAGILE or gl._pick_trip_done
            or gl._pick_trip_start is not None or hasattr(gl, "_relocate_until")
            or b.time - gl._since_xl < 630 or b.experience_points >= 570
            or b.armor_class > 9 or b.hitpoints < 32 or 20*b.hitpoints < 17*b.max_hitpoints
            or not pace.slow(gl) or gl._grind_level() not in (None, 1)
            or not pace.can_walk(gl) or d.digging_tool() is not None or d._tool_blocked()
            or not a._prayer_holds_ok() or not can_use_route(a)):
        return False
    # A hunger prayer may feed us for less than 850 turns. Require a usable
    # HP prayer at a shorter gap or both an emergency item and carried food.
    insured = pace.insurance(a)
    ready = a.is_safe_to_pray(550)
    if not ready and not (insured and reserves(a)):
        return False
    if b.armor_class > 7 and (not ready or not insured or 10*b.hitpoints < 9*b.max_hitpoints):
        return False
    lv = a.current_level()
    downs = d._stairs_down(lv)
    if len(downs) != 1:
        return False
    p = tuple(map(int, downs[0]))
    dest = lv.stair_destination.get(p)
    if (dest is not None and dest[0] != (0, 2)) or lv.shop[p] or lv.shop_interior[p] or lv.forbidden[p]:
        return False
    return 0 <= int(a.bfs()[p]) <= 55


def _d2_tick(gl):
    """Expire on real game turns even while survival or item management preempts travel."""
    a, d = gl.agent, gl.dive
    b = a.blstats
    t = int(b.time)
    if not gl._d2_active:
        return
    landed = gl._d2_landed
    leave = (t >= gl._relocate_until or d.diving or d.pick_trip or b.experience_level != 6
             or b.dungeon_number != 0 or b.depth not in (1, 2) or (landed and b.depth != 2)
             or b.prop_mask or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
             or a.prayer_failed or a.hands_welded() or a.character.prop.polymorph
             or d.shot_recently() or b.hitpoints < 23 or 3*b.hitpoints < 2*b.max_hitpoints
             or (b.depth == 1 and (5*b.hitpoints < 4*b.max_hitpoints or a._hurt_recently(4)))
             or d.digging_tool() is not None)
    if leave:
        gl._d2_active = False
        gl._relocate_until = 0
        a.log("TRAIN D2 window closed")
    elif not landed and b.depth == 2:
        gl._d2_landed = True
        gl._relocate_until = t + (620 if b.armor_class > 7 else 1000)
        a.log("TRAIN D2 window landed")


def update_training(gl):
    """Advance the training route once per game turn. Fights retain normal priority."""
    a,d = gl.agent,gl.dive
    b = a.blstats
    turn,xl = int(b.time),int(b.experience_level)
    if getattr(gl,"_budget_tick",None)==turn:
        return
    gl._budget_tick = turn
    if getattr(gl,"_budget_xl",None)!=xl:
        gl._budget_xl,gl._since_xl = xl,turn
    from . import compass
    if gl._pick_trip_start is not None and not gl._pick_trip_done:
        _branch_tick(gl)
        return
    if hasattr(gl, "_d2_active"):
        _d2_tick(gl)
        if gl._d2_active and gl._d2_landed:
            _branch_offer(gl,compass)
        return
    if _branch_offer(gl,compass) or gl._pick_trip_done:
        return
    if (d.diving or xl not in (5,6,7) or b.dungeon_number or b.depth>3
            or a.character.role not in SLOW_START or gl._pick_trip_done
            or turn<getattr(gl,"_next_review",0) or turn-gl._since_xl<350):
        return
    gl._next_review = turn+21
    if (xl == 6 and b.depth == 1 and a.character.role in compass.FRAGILE
            and not hasattr(gl, "_relocate_until") and gl._grind_level() in (None, 1)):
        if compass.excursion(gl) and _d2_ready(gl, compass):
            gl._d2_active, gl._d2_landed = True, False
            gl._relocate_until = turn + 145
            a.log("TRAIN D2 window opened")
        return
    if not mobile(a) or d.digging_tool() is not None or gl.known._unpaid():
        return
    # Move a stalled D1 trainee to a difficulty-four floor at most once.
    # XL6 plus depth 2 gives difficulty four. XP5 would not benefit on D2.
    if (b.depth==1 and xl>=6 and turn-gl._since_xl>=1200
            and not hasattr(gl,"_relocate_until") and b.armor_class<=7
            and gl._grind_level() in (None,1) and not a.prayer_failed):
        gl._relocate_until = turn+1100
        a.log("STRIDE one training cycle on D2")


def training_floor(gl,base):
    if base not in (None,1) or not hasattr(gl,"_relocate_until"):
        return base
    b = gl.agent.blstats
    if gl._pick_trip_done or b.experience_level not in (6,7) or b.time>=gl._relocate_until:
        return base
    return 2


def going(gl):
    return gl._pick_trip_start is not None and not gl._pick_trip_done and not gl.dive.diving


def head_to_stair(d):
    """Each descent is committed before moving. A mistaken descent has one reverse step."""
    a = d.agent
    gl = a.global_logic
    while going(gl) and not a.blstats.dungeon_number:
        b = a.blstats
        _branch_tick(gl)
        if not going(gl):
            return
        gl._branch_steps += 1
        if (gl._branch_steps > 76 or a._hurt_recently(4) or a.get_visible_monsters()
                or 5*b.hitpoints < 4*b.max_hitpoints or not a._prayer_holds_ok()):
            return _branch_end(gl,"approach unsafe")
        pos = int(b.y),int(b.x)
        lv = a.current_level()
        if b.depth == gl._from_depth+1:
            first,other = gl._branch_options
            if (lv.stair_destination.get(pos) != ((0,gl._from_depth),first)
                    or (lv.objects[pos] != -1 and lv.objects[pos] not in G.STAIR_UP)):
                return _branch_end(gl,"unconfirmed return")
            gl._branch_returned = True
            gl._stair = other
            a.log("BRANCH main stair, returning for complement")
            a.move("<")
            continue
        target = gl._stair
        choices = _branch_choice(d, len(gl._branch_options)==2 and not gl._branch_returned)
        if (target in gl._branch_tried or not choices or target not in choices
                or (gl._branch_returned and choices != (target,))):
            return _branch_end(gl,"invalid target")
        if pos != target:
            a.go_to(*target,max_steps=1)
            if pos == (a.blstats.y,a.blstats.x) and not a.blstats.dungeon_number:
                return _branch_end(gl,"blocked")
            continue
        y,x = pos
        nearby = a.glyphs[max(y-1,0):y+2,max(x-1,0):x+2]
        if (not gl._branch_insured and b.armor_class > 4
                and not (a.character.role == Character.WIZARD and b.energy >= 10)
                and not any(g in G.PETS for g in nearby.flat)):
            if gl._branch_wait >= 3 or not a.has_pet:
                return _branch_end(gl,"pet left behind")
            gl._branch_wait += 1
            a.search(1)
            continue
        gl._branch_tried.add(target)
        a.move(">")


def speed_source(a):
    b = a.blstats
    role = a.character.role
    if (getattr(a,"_speed_used",False) or role in (Character.ARCHEOLOGIST,Character.MONK,Character.SAMURAI)
            or (b.experience_level>=7 and role in (Character.BARBARIAN,Character.CAVEMAN,Character.KNIGHT,Character.VALKYRIE))
            or b.dungeon_number not in (0,Level.GNOMISH_MINES) or b.depth>=22 or b.hitpoints<12):
        return None
    for i in a.inventory.items:
        if (i.category==nh.WAND_CLASS and i.is_unambiguous() and i.object.name=="speed monster"
                and i.status!=Item.CURSED and i.shop_status==Item.NOT_SHOP and not power._empty(a,i)
                and readiness.quiet(a) and not a.no_free_hand() and not a.in_pit()):
            return i
    return None


@Strategy.wrap
def boost(a):
    wand = speed_source(a)
    if wand is None:
        yield False
        return
    yield True
    a._speed_used = True
    a.log("STRIDE identified speed wand")
    a.zap(wand,".")
    a.inventory.items.update(force=True)


def castle_evidence(d,hard=False):
    """Never spend a listening turn. Ignore messages from the arrival action."""
    a = d.agent
    b = a.blstats
    key = a.current_level().key()
    if (b.dungeon_number!=0 or not 25<=b.depth<=29 or d.castle.castle_key is not None
            or not d.diving or d._visit_start[0]!=key):
        return False
    if hard or b.depth==29:
        return True
    med = d.medusa_level
    if (med is None or med[0]!=0 or med[1]>=key[1] or d._visit_pos[0]!=key
            or d._visit_pos[1][1]>9 or b.time-d._visit_start[1]>7):
        return False
    history = a._message_history
    first = getattr(d,"_visit_history",len(history))
    count = sum(any(s in (m or "") for s in ("You hear a door open","You hear a door crash open"))
                for m in history[first:])
    return count>=2 or (count==1 and d.digging_tool() is None)


def observe_castle(d,hard=False):
    if not castle_evidence(d,hard):
        return
    key = d.agent.current_level().key()
    d.undiggable.add(key)
    if d.medusa_level==key:
        d.medusa_level = None
    d.castle.on_bottom(key)


def can_use_route(a):
    return not any(i.shop_status==Item.UNPAID or "amulet of yendor" in (i.text or "").lower()
                   for i in flatten_items(a.inventory.items))


def spare_finger(a):
    """Free one known safe slot after a controlled transformation, on dry ground only."""
    from . import power_route, castle_cross
    b = a.blstats
    if (getattr(a,"_ring_freed",False) or b.dungeon_number!=0 or b.depth<25
            or a.global_logic.dive.castle.castle_key!=a.current_level().key() or not castle_cross.wallwalker(a)
            or a.character.prop.blind or a.character.prop.hallu or a.character.prop.stun
            or a.character.prop.confusion or b.carrying_capacity or a.hands_welded()
            or a.current_level().objects[b.y,b.x] not in passage_budget.DRY
            or a.get_visible_monsters() or not can_use_route(a) or power_route.tc_active(a)):
        return None
    for r in sorted(power_route.worn_rings(a),key=lambda i:i.is_unambiguous() and i.object.name=="polymorph control"):
        if (r.is_unambiguous() and r.object.name in ("polymorph control","adornment",
                "increase accuracy","increase damage","protection from shape changers")
                and r.status!=Item.CURSED and power_route.buc_known(r) and not power_route.known_cursed(r)):
            return r
    return None
