"""Public-observation invocation controller; native gate required before use.

The ritual is one step toward an ascension. Artifact acquisition, Sanctum combat,
the Amulet return and the Planes require separate controllers and ordinary proof.
Rules follow NetHack3.6.6 spell.c deadbook/apply.c and mklev.c mkinvokearea.
"""
import re
import nle.nethack as nh
from nle.nethack import actions as A
from . import utils
from .glyph import G, SS, Hunger
from .item import Item
from .strategy import Strategy

ARTIFACTS = frozenset(("bell of opening", "candelabrum of invocation", "book of the dead"))
CANDLES = frozenset(("wax candle", "tallow candle"))
CANDLE_TEXT = re.compile(r"\((no|[0-7]) candles?( attached|, lit)\)")

def known_name(item):
    return (item.object.name or "").lower() if item.is_unambiguous() else None

def candle_state(holder):
    m = CANDLE_TEXT.search(holder.text or "")
    return (None, False) if m is None else (0 if m[1] == "no" else int(m[1]), m[2] == ", lit")


def fuel(i):
    return (i.category == nh.TOOL_CLASS and i.shop_status == Item.NOT_SHOP
            and i.status != Item.CURSED and not i.equipped
            and "lit" not in (i.text or "") and "partly used" not in (i.text or "")
            and (known_name(i) in CANDLES or
                 (i.comment == "SevenWax" and "candle" in (i.text or "").lower())))


class InvocationController:
    MAX_ACTIONS = 100
    LIMITS = dict(wash=3, purify=1, inspect=3, approach=80, step=3, attach=7, light=2, ring=2, read=2, wait=3, descend=2)

    def __init__(self,agent):
        self.agent = agent
        self.positions = {}
        self.completed = set()
        self.attempts = {}
        self.rung = self.read = None

    def _key(self):
        return tuple(int(v) for v in self.agent.current_level().key())

    def _pos(self):
        b = self.agent.blstats
        return int(b.y), int(b.x)


    def observe(self):
        a = self.agent
        b = a.blstats
        key = self._key()
        pos = self._pos()
        if (key[0] != 1 or b.depth < 40 or a.character.prop.hallu or
                self.positions.get(key) != pos):
            self.rung = self.read = None
        if key[0] != 1 or b.depth < 40 or a.character.prop.hallu:
            return
        ys,xs = (a.glyphs == SS.S_vibrating_square).nonzero()
        if len(ys) == 1:
            self.positions[key] = int(ys[0]),int(xs[0])
        msg = a.message or ""
        if any(s in msg.lower() for s in ("malignant aura","curse you","runes appear scrambled")):
            self.purified = self.identified_bell = None
            if "runes appear scrambled" in msg.lower() and self.read is not None:
                self.scrambled = True
                self.rung = self.read = None
        if re.search(r"You feel a strange vibration (?:under your feet|beneath you)[.]",msg):
            self.positions[key] = pos
        if self.rung is not None:
            site,turn = self.rung
            if (site != (key,pos) or self.positions.get(key) != pos or not 0 <= b.time-turn < 5):
                self.rung = self.read = None
            elif (self.read is not None and 0 < a.step_count-self.read <= 12
                  and "You are standing at the top of a stairwell leading down!" in msg):
                self.completed.add(key)
                self.rung = self.read = None

    def _safe(self):
        from . import mission
        a = self.agent
        b = a.blstats
        if (b.prop_mask or a.character.prop.polymorph or b.hunger_state >= Hunger.WEAK or
                b.hitpoints < max(40,0.7*b.max_hitpoints) or b.carrying_capacity >= 2 or
                a.in_pit() or a.hands_welded() or a._hurt_recently(3) or
                utils.any_in(a.glyphs,G.SWALLOW) or not mission.can_use_route(a)):
            return False
        mask = utils.isin(a.glyphs, G.MONS, G.INVISIBLE_MON)
        y, x = self._pos()
        mask[y, x] = False
        ys, xs = mask.nonzero()
        return not any(max(abs(int(my)-y), abs(int(mx)-x)) <= 6 for my, mx in zip(ys, xs))

    def _artifacts(self):
        items = {}
        for i in self.agent.inventory.items:
            name = known_name(i)
            if name in ARTIFACTS and i.shop_status == Item.NOT_SHOP:
                if i.count != 1 or name in items:
                    return {}
                items[name] = i
        return items


    def _plan(self):
        a = self.agent
        if a.blstats.dungeon_number != 1 or a.blstats.depth < 40:
            return None
        self.observe()
        key = self._key()
        if key not in self.positions or not self._safe():
            return None
        plan = self._next(a,key,self.positions[key])
        if plan and self.attempts.get((key,plan[0]),0) < self.LIMITS[plan[0]]:
            return plan

    def _next(self,a,key,target):
        if key in self.completed:
            return ("descend",None) if self._pos()==target else None
        kit = self._artifacts()
        if len(kit)!=3:
            return None
        holder = kit["candelabrum of invocation"]
        bell = kit["bell of opening"]
        count,lit = candle_state(holder)
        if count is None or (lit and count < 7):
            return None
        if self.rung is None and re.search(r"[(][0-9]+:0[)]",bell.text or ""):
            return None
        candles = [i for i in a.inventory.items if fuel(i)]
        if count + sum(i.count for i in candles) < 7:
            return None
        if self._pos() != target:
            y, x = self._pos()
            if max(abs(target[0]-y), abs(target[1]-x)) == 1:
                return "step", target
            dis = a.bfs()
            # Approach a visible vibrating square through the normal known route;
            # its harmless final trap step does not depend on the generic trap filter.
            spots = [(int(dis[ty,tx]), (ty,tx)) for ty in range(max(0,target[0]-1), min(dis.shape[0],target[0]+2))
                     for tx in range(max(0,target[1]-1), min(dis.shape[1],target[1]+2))
                     if (ty,tx) != target and 0 < int(dis[ty,tx]) <= 80]
            return ("approach", min(spots)[1]) if spots else None

        if count < 7:
            return "attach",candles[0]
        # On the observed square, after the last candle is attached,
        # resolve curses before spending light or Bell charges.
        from . import ritualab30_buc
        action = ritualab30_buc.next_action(self,kit)
        if action != "ready":
            return action
        if not lit:
            self.rung = self.read = None
            return "light",holder
        if self.rung is None:
            return "ring",bell
        if self.read is not None:
            return "wait",None
        if a.blstats.time-self.rung[1] < 3:
            return "read",kit["book of the dead"]
        return None

    def _act(self,plan):
        a = self.agent
        kind,item = plan
        key = self._key()
        self.attempts[key,kind] = self.attempts.get((key,kind),0)+1
        if kind in ("inspect","purify","wash"):
            from . import ritualab30_buc
            return ritualab30_buc.act(self,kind,item)
        if kind == "approach":
            return a.go_to(*item,max_steps=1)
        if kind == "step":
            return a.move(*item)
        if kind in ("wait","descend"):
            return a.direction("." if kind == "wait" else ">")
        letter = a.inventory.items.get_letter(item)
        before = int(a.blstats.time)
        site = (key,self._pos())
        sent = False
        def answers():
            nonlocal sent
            expect = "What do you want to read?" if kind == "read" else "What do you want to use or apply?"
            if expect not in (a.single_message or ""):
                if a._observation["misc"][0]:
                    yield A.Command.ESC
                return
            sent = True
            if kind == "read":
                self.read = int(a.step_count)
            yield letter
            prompt = (a.single_message or "").lower()
            if kind == "attach" and re.match("attach .*candle.* to .*candelabrum[^?]*[?]",prompt):
                yield "y"
            elif a._observation["misc"][0]:
                yield A.Command.ESC
        with a.atom_operation():
            a.step(A.Command.READ if kind == "read" else A.Command.APPLY,answers())
            if kind == "ring" and sent and "issues an unsettling shrill sound" in (a.message or ""):
                self.rung = site,before
        self.observe()
        a.inventory.items.update(force=True)

    def strategy(self):
        def run():
            plan = self._plan()
            if plan is None:
                yield False
                return
            yield True
            original_key = self._key()
            for _ in range(self.MAX_ACTIONS):
                steps = self.agent.step_count
                self._act(plan)
                if self._key() != original_key or self.agent.step_count == steps:
                    return
                plan = self._plan()
                if plan is None:
                    return
        return Strategy(run)
