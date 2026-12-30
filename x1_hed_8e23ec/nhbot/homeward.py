# Return on observed stairs, cross observed portals, offer at a verified altar.
# This is conditional on real possession. No synthetic inventory or game flags.
import re
import nle.nethack as nh
from nle.nethack import actions as A
from .character import Character
from .glyph import G, Hunger, SS
from .item import Item
from .strategy import Strategy
from . import utils

PLANES = 7
NAME = "Amulet of Yendor"
REAL = nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                                if nh.objdescr.from_idx(i).oc_name == NAME)
ALTAR = re.compile(r"There is (?:an?|a high) altar to [^()\n]+\((lawful|neutral|chaotic|unaligned)\) here\.")
ALIGN = {-1:Character.CHAOTIC,0:Character.NEUTRAL,1:Character.LAWFUL}
LIFT = nh.BL_MASK_LEV | getattr(nh,"BL_MASK_FLY",0)


def named(text):
    base = (text or "").split(" (",1)[0].split(" named ",1)[0].split(" called ",1)[0]
    return bool(re.fullmatch(r"(?:the|an?|1) (?:(?:uncursed|blessed|cursed|greased) )*Amulet of Yendor",base))


def genuine(a):
    # Unidentified imitations have the same displayed name. Require a unique
    # live public inv_glyphs row and reject any conflicting letter or frame.
    obs = getattr(a,"_observation",None)
    if obs is None:
        obs = a.last_observation
    if obs is None or not (obs["inv_glyphs"] == REAL).any():
        return None
    b = a.blstats
    raw = obs["blstats"]
    if (tuple(raw[23:25]) != (b.dungeon_number,b.level_number)
            or (raw[0],raw[1],raw[12],raw[20],raw[26]) != (b.x,b.y,b.depth,b.time,b.alignment)
            or int(raw[25]) != int(b.prop_mask) or int(b.prop_mask) & ~LIFT
            or a.character.prop.hallu or a.character.prop.blind or a.character.prop.polymorph
            or utils.any_in(a.glyphs,G.SWALLOW)):
        return None
    rows = (obs["inv_glyphs"] == REAL).nonzero()[0]
    if len(rows) != 1:
        return None
    k = int(rows[0])
    letter = int(obs["inv_letters"][k])
    if not (65 <= letter <= 90 or 97 <= letter <= 122) or (obs["inv_letters"] == letter).sum() != 1:
        return None
    text = bytes(obs["inv_strs"][k]).split(b"\0",1)[0].decode("latin-1")
    if not named(text) or "unpaid" in text or "for sale" in text:
        return None
    return chr(letter)


def plane_map(a,lv):
    # Water bubbles move. No last turn portal or apparent terrain under
    # a moving monster is accepted as evidence of dry Water footing.
    b = a.blstats
    if b.depth not in (-2,-3,-4):
        return
    air = {SS.S_air,SS.S_cloud}
    visible = utils.isin(a.glyphs,air)
    lv.objects[visible] = a.glyphs[visible]
    lv.seen[visible] = True
    afloat = bool(int(b.prop_mask) & LIFT)
    lv.walkable[utils.isin(lv.objects,air)] = afloat or b.depth == -4
    lv.walkable[utils.isin(lv.objects,a._wet_glyphs)] = afloat and b.depth != -4
    if b.depth == -4:
        lv.walkable[lv.objects == -1] = False
        lv.walkable[b.y,b.x] = True


class Homeward:
    def __init__(self,a):
        self.a = a
        self.actions = {}
        self.tries = {}
        self.blocked = -1

    def _anchor(self):
        a,b = self.a,self.a.blstats
        return (int(b.dungeon_number),int(b.level_number),int(b.depth),int(b.y),int(b.x),
                int(b.time),int(b.alignment),int(b.prop_mask),genuine(a))

    def _at_altar(self):
        a,b = self.a,self.a.blstats
        if b.dungeon_number != PLANES or b.depth != -5:
            return False
        lv = a.current_level()
        return (lv.key() == (PLANES,b.level_number) and (b.y,b.x) in lv.altars
                and int(b.alignment) in ALIGN and genuine(a) is not None)

    @Strategy.wrap
    def offer(self):
        a,b = self.a,self.a.blstats
        if not self._at_altar():
            yield False
            return
        key = ("altar",int(b.y),int(b.x),int(b.alignment))
        if self.tries.get(key,0) >= 2:
            yield False
            return
        yield True
        self.tries[key] = self.tries.get(key,0)+1
        anchor = self._anchor()
        with a.atom_operation():
            a.step(A.Command.LOOK)
            text = " ".join((a.message or "",*(a.popup or [])))
            matches = ALTAR.findall(text)
            if (len(matches) != 1 or "There is a high altar to " not in text
                    or self._anchor() != anchor or not self._at_altar()):
                return
            align = Character.name_to_alignment[matches[0]]
            a.current_level().altars[b.y,b.x] = align
            if align != ALIGN[int(b.alignment)]:
                self.tries[key] = 2
                return

            def replies():
                for attempt in range(4):
                    prompt = " ".join((a.single_message or "").split())
                    if self._anchor() != anchor or not self._at_altar():
                        break
                    if prompt.startswith("What do you want to sacrifice?"):
                        yield anchor[-1]
                        return
                    if attempt == 3 or not re.fullmatch(
                            r"There (?:is|are) .+ here; sacrifice (?:it|one)\? \[ynq\] \(n\)", prompt):
                        break
                    yield "n"
                yield A.Command.ESC

            a.step(A.Command.OFFER,replies())

    def _surface(self):
        a,b = self.a,self.a.blstats
        anchor = self._anchor()
        if (anchor[:3] != (0,1,1) or anchor[-1] is None
                or a.current_level().objects[b.y,b.x] not in G.STAIR_UP
                or self.tries.get("exit",0) >= 2):
            return False
        self.tries["exit"] = self.tries.get("exit",0)+1

        def replies():
            prompt = "Beware, there will be no return! Still climb? [yn] (n)"
            if " ".join((a.single_message or "").split()) == prompt and self._anchor() == anchor:
                yield "y"

        with a.atom_operation():
            a.step(A.MiscDirection.UP,replies())
        return True

    def _ring(self,put_on):
        a = self.a
        rings = [i for i in a.inventory.items if i.category == nh.RING_CLASS]
        item = next((i for i in rings if bool(i.equipped) != put_on and i.is_unambiguous()
                     and i.object.name == "levitation" and i.shop_status == Item.NOT_SHOP
                     and i.status in (Item.UNCURSED,Item.BLESSED)),None)
        key = ("lift",a.current_level().key(),put_on)
        if (item is None or self.tries.get(key,0) >= 2 or a.no_free_hand()
                or (put_on and sum(bool(i.equipped) for i in rings) >= 2)):
            return False
        self.tries[key] = self.tries.get(key,0)+1
        letter = a.inventory.items.get_letter(item)
        prompt = "What do you want to put on?" if put_on else "What do you want to remove?"

        def replies():
            if prompt not in (a.single_message or ""):
                return
            yield letter
            if put_on and "Which ring-finger" in (a.single_message or ""):
                yield "l" if any(i.equipped and "on right" in i.text for i in rings) else "r"

        with a.atom_operation():
            a.step(A.Command.PUTON if put_on else A.Command.REMOVE,replies())
        return True

    def _earth(self):
        a,b = self.a,self.a.blstats
        tool = a.global_logic.dive.digging_tool()
        if tool is None or tool.status == Item.CURSED or a.no_free_hand():
            return False
        for y,x in sorted(a.neighbors(b.y,b.x,shuffle=False,diagonal=False)):
            key = ("dig",int(y),int(x))
            if (not (1 <= y < 20 and 1 <= x < 78) or a.glyphs[y,x] not in G.STONE|G.WALL
                    or self.tries.get(key,0) >= 5):
                continue
            self.tries[key] = self.tries.get(key,0)+1
            tool = a.inventory.move_to_inventory(tool)
            letter = a.inventory.items.get_letter(tool)
            direction = getattr(A.CompassDirection,a.calc_direction(b.y,b.x,y,x).upper())

            def replies():
                if "What do you want to use or apply?" not in (a.single_message or ""):
                    return
                yield letter
                if "direction" in (a.single_message or "").lower():
                    yield direction

            with a.atom_operation():
                a.step(A.Command.APPLY,replies())
            return True
        return False

    def _advance(self):
        a,b = self.a,self.a.blstats
        lv,here = a.current_level(),(int(b.y),int(b.x))
        floating = bool(b.prop_mask & LIFT)
        d = a.bfs()

        def move(goals):
            options = [(int(d[p]),p) for p in goals if d[p] > 0 and not a.monster_tracker.monster_mask[p]]
            if not options:
                return False
            a.go_to(*min(options)[1],max_steps=1)
            return True

        if b.dungeon_number != PLANES:
            up = [p for p in zip(*utils.isin(lv.objects,G.STAIR_UP).nonzero())
                  if not lv.stair_destination.get(p) or lv.stair_destination[p][0][0] in (0,1)
                  or (b.depth == 1 and b.dungeon_number == 0)]
            if here in up:
                # doup allows flying and levitating up the stairs.
                if b.depth == 1:
                    return self._surface()
                with a.atom_operation():
                    a.direction("<")
                return True
            if move(up):
                return True
        elif b.depth == -5:
            # dosacrifice accepts an inventory Amulet even when floating.
            align = ALIGN.get(int(b.alignment))
            for want in (align,Character.UNKNOWN):
                if move([p for p,v in lv.altars.items() if v == want
                         and self.tries.get(("altar",*p,int(b.alignment)),0) < 2]):
                    return True
        else:
            if b.depth in (-2,-3) and not floating:
                return self._ring(True)
            for p in sorted(zip(*(lv.objects == SS.S_magic_portal).nonzero())):
                if here == p:
                    continue
                if utils.adjacent(here,p) and not a.monster_tracker.monster_mask[p]:
                    a.global_logic.dive.step_onto(*p,"observed elemental portal")
                    return True
                if move(a.neighbors(*p,shuffle=False)):
                    return True
        if move(zip(*((d>0)&~lv.was_on).nonzero())):
            return True
        if b.depth == -1 and self._earth():
            return True
        if b.depth == -4:
            with a.atom_operation():
                a.step(A.Command.SEARCH)
            return True
        before = a.step_count
        a.global_logic.dive.exploration(0).until(a,lambda:a.step_count>before).run()
        return a.step_count > before

    def ready(self):
        a,b = self.a,self.a.blstats
        key = (int(b.dungeon_number),int(b.level_number))
        allowed = ((key[0] in (0,1) and b.depth >= 1)
                   or (key[0] == PLANES and -5 <= b.depth <= -1))
        if (not allowed or b.time <= self.blocked or self.actions.get(key,0) >= 380
                or genuine(a) is None or a.current_level().key() != key
                or b.hitpoints < max(30,b.max_hitpoints*0.5) or b.hunger_state >= Hunger.WEAK
                or b.carrying_capacity >= 2 or any(m[0] <= 2 for m in a.get_visible_monsters())):
            return False
        return True

    @Strategy.wrap
    def travel(self):
        if not self.ready():
            yield False
            return
        yield True
        a = self.a
        if "start" not in self.tries:
            self.tries["start"] = int(a.blstats.time)
            a.log("Genuine Amulet in inventory, starting observed return")
        # Do not let a lower-priority outbound action slip between moves.
        # Higher-priority preemptors still run after every native action.
        for _ in range(380):
            if not self.ready():
                return
            key = a.current_level().key()
            self.actions[key] = self.actions.get(key,0)+1
            before,turn = a.step_count,int(a.blstats.time)
            if not self._advance() or before == a.step_count:
                self.blocked = turn
                return
            if int(a.blstats.time) == turn and a.current_level().key() == key:
                self.blocked = turn
                return
