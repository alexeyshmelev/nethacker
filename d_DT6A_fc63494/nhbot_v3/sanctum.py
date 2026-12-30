# Entry requires both the observed ritual and a genuine one-level descent.
# Combat stays in fight2. Only a fresh inventory observation establishes possession.
import re
import nle.nethack as nh
from . import homeward, utils
from .glyph import G, Hunger, MON, SS
from .item import Item

PRIEST = MON.fn("high priest")
NAME = re.compile("(?:the )?(?:invisible )?high priest(?:ess)? of moloch")


def pos(a):
    return int(a.blstats.y),int(a.blstats.x)


def distance(p,q):
    return max(abs(p[0]-q[0]),abs(p[1]-q[1]))


def anchor(a):
    b = a.blstats
    return (a.current_level().key(),pos(a),int(b.depth),int(b.time))


def offered(i):
    return (i.category == nh.AMULET_CLASS and i.shop_status == Item.NOT_SHOP
            and i.count == 1 and homeward.named(i.text))


def prepare(a):
    ritual = getattr(a.global_logic,"invocation",None)
    key,here,depth,turn = anchor(a)
    if (ritual is None or key[0]!=1 or key!=(a.blstats.dungeon_number,a.blstats.level_number)
            or depth<40 or key not in ritual.completed or ritual.positions.get(key)!=here
            or ritual.attempts.get((key,"descend"),0)<1 or a.blstats.prop_mask
            or a.character.prop.hallu or a.character.prop.polymorph):
        return
    if not hasattr(a,"_shrine12"):
        a._shrine12 = Shrine()
    a._shrine12.ticket = (key,here,depth,turn,int(a.step_count))


class Shrine:
    def __init__(self):
        self.ticket = self.key = self.arrival = self.started = self.priest = None
        self.last_query = -100
        self.queries = self.steps = self.looks = self.pickups = self.searches = 0
        self.targets = {}
        self.checked = {}
        self.shrine_attempts = {}
        self.seen_real = False

    def present(self,a):
        b = a.blstats
        return (self.key is not None and self.key==a.current_level().key()
                and self.key==(b.dungeon_number,b.level_number)
                and not (a.character.prop.blind or a.character.prop.hallu or a.character.prop.polymorph)
                and not utils.any_in(a.glyphs,G.SWALLOW))

    def observe(self,dive,prev):
        a = dive.agent
        b = a.blstats
        key,here,depth,now = anchor(a)
        if self.ticket is not None:
            old,start,z,t,steps = self.ticket
            self.ticket = None
            ritual = a.global_logic.invocation
            if (prev==(old,start) and old in ritual.completed and ritual.positions.get(old)==start
                    and old[0]==1 and key==(1,old[1]+1) and key==(b.dungeon_number,b.level_number)
                    and depth==z+1 and 0<=now-t<=8 and 0<a.step_count-steps<=36
                    and not any(s in (a.message or "").lower() for s in
                                ("fall through","trap door","hole under","level teleport"))):
                if self.key is None:
                    self.key,self.arrival,self.started = key,here,now
                    a.log("SANCTUM observed descent from opened stairwell")
                if self.key==key:
                    dive.undiggable.add(key)
        if not self.present(a):
            return
        if homeward.genuine(a) is not None:
            if not self.seen_real:
                a.log("SANCTUM genuine Amulet observed in current inventory")
            self.seen_real = True
            return
        self.seen_real = False
        if now-self.started>1600:
            return
        # A visible unshuffled object is a target, never a possession receipt.
        for y,x in zip(*(a.glyphs==homeward.REAL).nonzero()):
            self.targets[int(y),int(x)] = (0,now)
        priests = list(zip(*(a.glyphs==PRIEST).nonzero()))
        if len(priests)==1:
            p = tuple(map(int,priests[0]))
            if a.monster_tracker.monster_mask[p] and not a.monster_tracker.peaceful_monster_mask[p]:
                self.priest = (p,now)
            else:
                self.priest = None
        elif not priests and self.priest is not None:
            p,t = self.priest
            if 0<=now-t<=12:
                for q in (p,*a.neighbors(*p,shuffle=False)):
                    g = int(a.glyphs[q])
                    pile = (g in G.BODIES or g in G.OBJECTS)
                    if ((q==p and (q==here or pile)) or
                            (pile and int(a.last_observation["specials"][q]) & nh.MG_OBJPILE)):
                        if self.targets.get(q,(9,))[0]!=0:
                            self.targets[q] = (1 if q==p else 2,now)
            else:
                self.priest = None

    def reconsider(self,tracker):
        # priest.c changes peacefulness in place when the hero enters the temple.
        # The usual movement matcher can miss this. Request the ordinary monster
        # list and require an explicit current hostile name at that exact square.
        a = tracker.agent
        if not self.present(a) or self.queries>=16:
            return
        key,here,depth,t = anchor(a)
        if t==self.last_query or not 0<=t-self.started<=1600:
            return
        priests = list(zip(*(a.glyphs==PRIEST).nonzero()))
        if len(priests)!=1:
            return
        p = tuple(map(int,priests[0]))
        if not tracker.monster_mask[p] or not tracker.peaceful_monster_mask[p]:
            return
        entered = "you have entered moloch" in (a.message or "").lower()
        if not entered and (distance(p,here)>3 or t-self.last_query<2):
            return
        self.queries += 1
        self.last_query = t
        row = tracker.take_all_monsters().get(p,"").strip().lower()
        if (self.present(a) and anchor(a)==(key,here,depth,t) and a.glyphs[p]==PRIEST
                and tracker.monster_mask[p] and NAME.fullmatch(row)):
            tracker.peaceful_monster_mask[p] = False

    def quiet(self,dive):
        a = dive.agent
        b = a.blstats
        if (not self.present(a) or b.prop_mask or not 0<=b.time-self.started<=1600
                or b.hunger_state>=Hunger.WEAK or b.carrying_capacity
                or b.hitpoints<max(45,0.65*b.max_hitpoints) or a.in_pit()
                or a._hurt_recently(3) or dive.shot_recently() or homeward.genuine(a) is not None
                or a.get_visible_monsters()):
            return False
        y,x = pos(a)
        mt = a.monster_tracker
        near = (mt.monster_mask & ~mt.peaceful_monster_mask)[max(0,y-3):y+4,max(0,x-3):x+4]
        return not near.any()

    def clean(self,a,p):
        lv = a.current_level()
        tile,g = int(lv.objects[p]),int(a.glyphs[p])
        if (lv.forbidden[p] or lv.forbidden_until[p]>a.blstats.time or lv.shop[p]
                or lv.shop_interior[p] or lv.petrify_until[p]>a.blstats.time
                or a.monster_tracker.monster_mask[p] or g in G.PETS or g in G.BOULDER
                or tile in G.TRAPS or g in G.TRAPS):
            return False
        return bool(lv.walkable[p] and (tile in G.FLOOR or tile in G.STAIR_UP or tile in G.ALTAR
                     or tile in G.DOOR_OPENED or (tile==-1 and (g in G.BODIES or g in G.OBJECTS
                         or (p==pos(a) and bool(a.inventory.items_below_me))))))

    def inspect(self,dive,priority):
        a = dive.agent
        p = pos(a)
        slots = a.inventory.items.free_slots()
        previous = self.shrine_attempts.get(p,0)
        # One renewed look at a live target only. Apparent Amulets
        # can be imitations. Never mark possession on a display name.
        renew = (previous == 1 and priority == 0
                 and any(offered(i) for i in a.inventory.items_below_me or ())
                 and not any(offered(i) for i in a.inventory.items))
        if (self.looks>=12 or self.pickups>=3 or slots<1 or previous>=2
                or (self.checked.get(p,9)<=priority and not renew)
                or not self.clean(a,p) or not self.quiet(dive)):
            return False
        self.shrine_attempts[p] = previous+1
        before = anchor(a)
        self.checked[p] = priority
        self.looks += 1
        a.inventory.get_items_below_me()
        if before!=anchor(a):
            self.invalid_look_step = a.step_count
            return True
        if not self.quiet(dive) or not self.clean(a,p):
            return True
        items = [i for i in a.inventory.items_below_me or () if offered(i)]
        count = min(3,slots,a.inventory.items.free_slots(),len(items))
        if count>0:
            self.pickups += 1
            a.inventory.pickup(items[:count],[1]*count)
            a.inventory.items.update(force=True)
            self.observe(dive,None)
        return True

    def step(self,dive):
        a = dive.agent
        if (self.steps>=360 or a.step_count==getattr(self,"invalid_look_step",-1)
                or not self.quiet(dive)):
            return False
        lv,here,t = a.current_level(),pos(a),int(a.blstats.time)
        if any(offered(i) for i in a.inventory.items_below_me or ()):
            if self.inspect(dive,0):
                return True
        if here in self.targets:
            priority,seen = self.targets[here]
            if t-seen<=150 and self.inspect(dive,priority):
                return True
        dis = a.bfs()
        goals = []
        if self.looks<12 and self.pickups<3 and a.inventory.items.free_slots()>0:
            goals = [(rank,int(dis[p]),p) for p,(rank,seen) in self.targets.items()
                     if 0<=t-seen<=150 and self.checked.get(p,9)>rank and dis[p]>0 and self.clean(a,p)]
        altars = list(zip(*(lv.objects==SS.S_altar).nonzero()))
        priests = list(zip(*(a.glyphs==PRIEST).nonzero()))
        for p in priests:
            if distance(here,p)>1:
                goals.extend((3,int(dis[q]),q) for q in a.neighbors(*p,shuffle=False)
                             if dis[q]>0 and self.clean(a,q))
        goals.extend((4,int(dis[p]),p) for p in altars if dis[p]>0 and not lv.was_on[p] and self.clean(a,p))
        # Search only beside actual mapped walls near a shrine marker. The
        # ordinary explorer remains responsible for doors and unknown terrain.
        if not goals and self.searches<36 and (altars or priests):
            for y,x in zip(*(dis>=0).nonzero()):
                p = int(y),int(x)
                if (lv.search_count[p]>=12 or not self.clean(a,p)
                        or not any(int(lv.objects[q]) in G.WALL for q in a.neighbors(*p,shuffle=False,diagonal=False))):
                    continue
                gap = min(distance(p,z) for z in altars+priests)
                if gap<=8:
                    goals.append((5,6*gap+int(dis[p])+2*int(lv.search_count[p]),p))
        if not goals:
            return False
        rank,_,goal = min(goals)
        if goal==here and rank==5:
            self.steps += 1
            self.searches += 1
            a.search(3)
            return True
        step = a.path(*here,*goal,dis=dis)[1]
        if not self.clean(a,step):
            return False
        self.steps += 1
        a.move(*step)
        return True
