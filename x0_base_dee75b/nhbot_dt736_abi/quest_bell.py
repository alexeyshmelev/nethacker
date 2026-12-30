# A single audience with the correct leader. Never infer admission from
# experience, dialogue, or location on Home. The engine can still expel us.
# Native quest.c handles hidden alignment. do.c enforces the descent gate.
import nle.nethack as nh
from nle.nethack import actions as A
from . import utils
from .character import Character as C
from .glyph import G, Hunger, MON, SS
from .item import Item, flatten_items
from .level import Level

HOME = (Level.QUEST,1)
ALIGNMENT = {C.LAWFUL:1,C.NEUTRAL:0,C.CHAOTIC:-1}
# Leader and nemesis are role-specific. In particular, the Rogue leader is
# the Tourist nemesis. A global list of friendly names is insufficient.
PEOPLE = {
    C.ARCHEOLOGIST:("Lord Carnarvon","Minion of Huhetotl"),
    C.BARBARIAN:("Pelias","Thoth Amon"),
    C.CAVEMAN:("Shaman Karnov","Chromatic Dragon"),
    C.HEALER:("Hippocrates","Cyclops"),
    C.KNIGHT:("King Arthur","Ixoth"),
    C.MONK:("Grand Master","Master Kaen"),
    C.PRIEST:("Arch Priest","Nalzok"),
    C.RANGER:("Orion","Scorpius"),
    C.ROGUE:("Master of Thieves","Master Assassin"),
    C.SAMURAI:("Lord Sato","Ashikaga Takauji"),
    C.TOURIST:("Twoflower","Master of Thieves"),
    C.VALKYRIE:("Norn","Lord Surtur"),
    C.WIZARD:("Neferet the Green","Dark One"),
}
BELL = nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                                if nh.objdescr.from_idx(i).oc_name == "Bell of Opening")
DENIED = ("mysterious force prevents you from descending","not yet ready","not pure enough",
          "not sufficiently","not worthy","come back when","unworthy","you are banished")
MAX_TURNS,MAX_STEPS,MAX_DECISIONS = 3400,14500,3000


def is_bell(i):
    return (i.category == nh.TOOL_CLASS and i.shop_status == Item.NOT_SHOP
            and i.is_unambiguous() and i.object.name == "Bell of Opening"
            and i.count == 1 and BELL in i.glyphs)


def carrying(a):
    return any(is_bell(i) for i in flatten_items(a.inventory.items))


def here(a):
    return int(a.blstats.y),int(a.blstats.x)


def distance(u,v):
    return max(abs(u[0]-v[0]),abs(u[1]-v[1]))


def aligned(a):
    # Character was parsed on the first turn. Current alignment comes from
    # the live BLStats field. A changed alignment cannot qualify.
    c = a.character
    return (c.role in PEOPLE and c.alignment in ALIGNMENT
            and int(a.blstats.alignment) == ALIGNMENT[c.alignment])


def ordinary(a):
    b = a.blstats
    return (not int(b.prop_mask) and not a.character.prop.polymorph
            and not a.character.prop.hallu and not a.character.prop.blind
            and not utils.any_in(a.glyphs,G.SWALLOW))


def qualify(a):
    b = a.blstats
    if (b.experience_level < 14 or not aligned(a) or getattr(a,"resumed_game",False)
            or not ordinary(a) or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
            or b.hitpoints < 50 or b.hitpoints*4 < 3*b.max_hitpoints or b.armor_class > 0):
        return False
    # The estimate can veto a costly approach. It never proves admission.
    record = getattr(getattr(a,"prayer_model",None),"record",None)
    return (int(b.time) >= 2000 and (record is None or record >= 20)
            and not carrying(a) and not any(i.shop_status == Item.UNPAID
                or "Amulet of Yendor" in (i.text or "") for i in flatten_items(a.inventory.items)))


def nearby(a,radius):
    return any(distance(here(a),(int(m[1]),int(m[2]))) <= radius for m in a.get_visible_monsters())


def people(a,slot):
    if a.character.role not in PEOPLE or not ordinary(a):
        return []
    expected = PEOPLE[a.character.role][slot]
    return [(int(y),int(x)) for y,x in zip(*utils.isin(a.glyphs,G.MONS).nonzero())
            if (y,x) != here(a) and MON.permonst(int(a.glyphs[y,x])).mname == expected]


class Mission:
    def __init__(self):
        self.began = None
        self.closed = False
        self.returning = False
        self.reason = ""
        self.approach = None
        self.approach_steps = 0
        self.entered = False
        self.audience = False
        self.directed = False
        self.tried_stairs = False
        self.descended = False
        self.actions = 0
        self.visits = {}
        self.bells = {}
        self.nemesis = {}
        self.piles = {}
        self.inspected = set()
        self.confirmed_checks = set()
        self.bell_attempts = {}
        self.taken = False
        self.upstairs = {}
        self.last = None
        self.stalls = 0

    def leave(self,a,why):
        if not self.returning:
            self.reason = why
            a.log(f"QUEST leaving: {why}")
        self.returning = True

    def observe(self,dive,prev):
        # Called by the regular level updater, including steps preempted by
        # combat. No actions in this method. In particular, retain the exact
        # position of the nemesis before the final combat action.
        a = dive.agent
        b,lv = a.blstats,a.current_level()
        key,now = lv.key(),int(b.time)
        if key != (b.dungeon_number,b.level_number):
            return
        if key[0] != Level.QUEST:
            if self.entered:
                if self.audience and not self.descended and not self.returning:
                    self.leave(a,"expelled after audience")
                if self.began is not None or self.audience or self.returning:
                    self.closed = True
                self.entered = False
            return
        self.entered = True
        if self.closed:
            return
        if key == HOME and self.began is not None:
            text = " ".join((a.message or "",*(a.popup or []))).lower()
            if any(s in text for s in DENIED):
                self.leave(a,"audience or descent refused")
        if key[1] > 1 and self.directed and self.tried_stairs and not self.descended:
            self.descended = True
            a.log("QUEST real Home descent observed")
        if (prev is not None and prev[0][0] == Level.QUEST and prev[0][1]+1 == key[1]
                and self.tried_stairs and key[1] > 1
                and not any(s in (a.message or "").lower() for s in ("fall through","trap door","hole under"))):
            if int(lv.objects[here(a)]) in G.STAIR_UP:
                self.upstairs[key] = here(a)
        if self.began is None or key[1] <= 1 or not ordinary(a):
            return
        if carrying(a):
            if not self.taken:
                a.log("QUEST Bell of Opening in inventory")
            self.taken = True
            self.leave(a,"Bell in inventory")
            return
        if self.returning:
            return
        for y,x in zip(*(a.glyphs == BELL).nonzero()):
            mark = (key,(int(y),int(x)))
            self.bells[mark] = now
            if mark not in self.confirmed_checks:
                self.inspected.discard(mark)
        current = people(a,1)
        if len(current) == 1:
            self.nemesis[key] = current[0],now
        elif key in self.nemesis:
            p,seen = self.nemesis[key]
            if 0 <= now-seen <= 14:
                # The Bell travels on the nemesis. Its death pile may show
                # a corpse, armor or the artifact. Inspect the observed drop,
                # never a guessed artifact square. A miss is not a pickup.
                for cell in (p,*a.neighbors(*p,shuffle=False)):
                    g = int(a.glyphs[cell])
                    mark = (key,cell)
                    if (mark not in self.inspected and
                            ((cell == p and (g in G.BODIES or g in G.OBJECTS or cell == here(a)))
                             or ((g in G.BODIES or g in G.OBJECTS)
                                 and int(a.last_observation["specials"][cell]) & nh.MG_OBJPILE))):
                        self.piles[mark] = (now,0 if cell == p else 1)

    def approach_portal(self,dive):
        # Only a witnessed main-branch portal on the announced floor. One
        # bounded approach even if an earlier visit at low XL was banked.
        a = dive.agent
        b,lv = a.blstats,a.current_level()
        if (self.closed or self.returning or self.began is not None
                or b.dungeon_number != 0 or lv.key() != dive.portal_level
                or not 11 <= b.depth <= 16 or not qualify(a)
                or a.get_visible_monsters() or dive.shot_recently() or a._hurt_recently(4)):
            return False
        portals = list(zip(*(lv.objects == SS.S_magic_portal).nonzero()))
        if len(portals) != 1 or here(a) == portals[0]:
            return False
        target = tuple(map(int,portals[0]))
        if self.approach is None:
            self.approach = (target,int(b.time))
        if (target != self.approach[0] or b.time-self.approach[1] > 40 or self.approach_steps >= 28
                or a.monster_tracker.monster_mask[target]):
            return False
        self.approach_steps += 1
        if distance(here(a),target) == 1:
            self.approach_steps = 28
            dive.step_onto(*target,"eligible Quest portal")
            return True
        return self.walk(dive,a.neighbors(*target,shuffle=False),limit=28-self.approach_steps)

    def walk(self,dive,targets,limit=400):
        a = dive.agent
        lv = a.current_level()
        dis = a.bfs()
        dests = [(int(dis[p]),p) for p in targets if 0 < dis[p] <= limit
                 and not a.monster_tracker.monster_mask[p] and lv.objects[p] not in G.TRAPS]
        if not dests:
            return False
        target = min(dests)[1]
        step = a.path(*here(a),*target,dis=dis)[1]
        if (lv.objects[step] in G.TRAPS or a.monster_tracker.monster_mask[step]
                or (lv.key() == HOME and step == dive.quest_arrival)):
            return False
        a.move(*step)
        return True

    def explore(self,dive):
        a = dive.agent
        before = a.step_count
        dive.exploration(None).until(a,lambda:a.step_count>before).run()
        return a.step_count > before

    def leader(self,dive):
        a = dive.agent
        candidates = people(a,0)
        if not candidates:
            return self.explore(dive)
        if len(candidates) != 1:
            self.leave(a,"ambiguous leader")
            return False
        p = candidates[0]
        if not a.monster_tracker.peaceful_monster_mask[p]:
            self.leave(a,"leader not peaceful")
            return False
        if distance(here(a),p) != 1:
            if self.walk(dive,a.neighbors(*p,shuffle=False)):
                return True
            return self.explore(dive)
        if self.audience or not qualify(a) or nearby(a,3):
            self.leave(a,"audience unavailable")
            return False
        self.audience = True
        origin = here(a)
        name = PEOPLE[a.character.role][0]
        direction = getattr(A.CompassDirection,a.calc_direction(*origin,*p).upper())

        def reply():
            if ("direction" in (a.single_message or "").lower()
                    and a.current_level().key() == HOME and here(a) == origin
                    and a.monster_tracker.peaceful_monster_mask[p]
                    and int(a._observation["glyphs"][p]) == int(a.glyphs[p])
                    and MON.permonst(int(a.glyphs[p])).mname == name):
                self.directed = True
                yield direction

        a.log(f"QUEST one audience with {name}")
        with a.atom_operation():
            a.step(A.Command.CHAT,reply())
        if a.current_level().key() != HOME:
            self.leave(a,"expelled after audience")
            self.closed = True
        elif not self.directed:
            self.leave(a,"no chat direction requested")
        elif any(s in " ".join((a.message or "",*(a.popup or []))).lower() for s in DENIED):
            self.leave(a,"leader refused")
        return True

    def retrieve(self,dive):
        a = dive.agent
        b,lv = a.blstats,a.current_level()
        key,pos = lv.key(),here(a)
        if (not ordinary(a) or b.carrying_capacity or nearby(a,3)
                or a.inventory.items.free_slots() < 1):
            return False
        mark = (key,pos)
        below = any(is_bell(i) for i in a.inventory.items_below_me)
        if (below or (mark not in self.inspected and (mark in self.bells or mark in self.piles))):
            previous = self.bell_attempts.get(mark,0)
            if mark in self.confirmed_checks or previous >= 2 or carrying(a):
                return False
            if (lv.shop[pos] or lv.shop_interior[pos] or lv.petrify_until[pos] > b.time
                    or lv.forbidden[pos] or lv.forbidden_until[pos] > b.time):
                return False
            # Reserve the attempt before LOOK. An interrupted update can
            # restart the controller without advancing the game clock.
            self.bell_attempts[mark] = previous+1
            if previous:
                self.confirmed_checks.add(mark)
            self.inspected.add(mark)
            tick = int(b.time)
            a.inventory.get_items_below_me()
            if (a.current_level().key() != key or here(a) != pos or not ordinary(a)
                    or nearby(a,3) or carrying(a) or a.blstats.carrying_capacity
                    or int(a.blstats.time) != tick or a.inventory.items.free_slots() < 1
                    or lv.petrify_until[pos] > tick or lv.forbidden[pos]
                    or lv.forbidden_until[pos] > tick or lv.shop[pos] or lv.shop_interior[pos]):
                return True
            items = [i for i in a.inventory.items_below_me if is_bell(i)]
            if len(items) == 1:
                a.inventory.pickup(items[0],1)
                a.inventory.items.update(force=True)
                if carrying(a):
                    self.taken = True
                    self.leave(a,"confirmed Bell pickup")
                elif previous:
                    self.leave(a,"Bell pickup failed twice")
            return True
        ordered = [(0,p) for (k,p),t in self.bells.items() if k == key and b.time-t <= 900]
        ordered += [(1+cost,p) for (k,p),(t,cost) in self.piles.items() if k == key and b.time-t <= 150]
        dis = a.bfs()
        goals = sorted((priority,int(dis[p]),p) for priority,p in ordered
                       if (key,p) not in self.inspected and dis[p] > 0)
        if goals:
            return self.walk(dive,[goals[0][2]])
        return False

    def stairs(self,dive,down):
        a = dive.agent
        lv,pos = a.current_level(),here(a)
        key = lv.key()
        goals = set(zip(*utils.isin(lv.objects,G.STAIR_DOWN if down else G.STAIR_UP).nonzero()))
        if not down:
            for p,dest in lv.stair_destination.items():
                if dest is not None and dest[0] == (Level.QUEST,key[1]-1):
                    goals.add(p)
            if key in self.upstairs:
                goals.add(self.upstairs[key])
        if pos in goals:
            if down and key == HOME:
                if not self.directed or self.tried_stairs or not qualify(a):
                    self.leave(a,"Home descent not authorized")
                    return False
                # Mark before the command to survive combat preemption. The
                # ordinary move helper asserts a change even on rejection.
            if down:
                self.tried_stairs = True
            with a.atom_operation():
                a.direction(">" if down else "<")
                after = a.current_level().key()
                if after[0] == Level.QUEST and after[1] == key[1]+(1 if down else -1):
                    landing = here(a)
                    lv.stair_destination[pos] = (after,landing)
                    a.current_level().stair_destination[landing] = (key,pos)
                    if down:
                        self.upstairs[after] = landing
                        self.descended = True
                elif down and key == HOME:
                    self.leave(a,"Home descent did not change floors")
            return True
        if self.walk(dive,goals):
            return True
        return self.explore(dive)

    def step(self,dive):
        a = dive.agent
        b,lv = a.blstats,a.current_level()
        key = lv.key()
        if key[0] != Level.QUEST or key != (b.dungeon_number,b.level_number):
            return False
        if self.closed or self.returning:
            return False
        if self.began is None:
            if key != HOME or not qualify(a) or nearby(a,3):
                return False
            self.began = int(b.time),int(a.step_count)
            self.entered = True
            a.log("QUEST qualified Home attempt")
        if carrying(a):
            self.taken = True
            self.leave(a,"Bell in inventory")
            return False
        if (not ordinary(a) or not aligned(a) or b.experience_level < 14
                or b.hitpoints < 36 or b.hitpoints*2 < b.max_hitpoints
                or b.hunger_state >= Hunger.WEAK or b.carrying_capacity >= 2):
            self.leave(a,"return for safety")
            return False
        if (b.time-self.began[0] >= MAX_TURNS or a.step_count-self.began[1] >= MAX_STEPS
                or self.actions >= MAX_DECISIONS or self.visits.get(key,0) >= 760):
            self.leave(a,"exploration budget")
            return False
        mark = (key,here(a),int(b.time))
        self.stalls = self.stalls+1 if mark == self.last else 0
        self.last = mark
        if self.stalls >= 4:
            self.leave(a,"no native progress")
            return False
        self.actions += 1
        self.visits[key] = self.visits.get(key,0)+1
        dive._task("Quest Bell")
        if key == HOME:
            if self.descended or self.tried_stairs or self.audience and not self.directed:
                self.leave(a,"Home exit after attempt")
                return False
            acted = self.stairs(dive,True) if self.directed else self.leader(dive)
        elif not self.descended:
            self.leave(a,"unexpected Quest level")
            return False
        else:
            acted = self.retrieve(dive) or self.stairs(dive,True)
        if not acted:
            self.leave(a,"no safe forward action")
        return bool(acted)


def observe(dive,prev):
    if not hasattr(dive,"_bell_route"):
        dive._bell_route = Mission()
    dive._bell_route.observe(dive,prev)


def step(dive):
    if not hasattr(dive,"_bell_route"):
        dive._bell_route = Mission()
    route = dive._bell_route
    if dive.agent.blstats.dungeon_number == 0:
        return route.approach_portal(dive)
    return route.step(dive)
