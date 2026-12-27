"""Spend only surplus starting potions on permanent hit points."""
import nle.nethack as nh

from .character import Character
from .glyph import G, Hunger
from .item import Item
from .level import Level
from .strategy import Strategy


def _safe_extra(item):
    if (item.category != nh.POTION_CLASS or not item.is_unambiguous()
            or item.object.name != "extra healing" or item.shop_status != Item.NOT_SHOP
            or item.equipped or item.at_ready or len(item.glyphs) != 1
            or item.status not in (Item.BLESSED, Item.UNCURSED) or item.count < 1):
        return False

    # ItemManager promotes UNKNOWN to UNCURSED. Require the game to say it.
    blessed = item.status == Item.BLESSED
    label = "blessed" if blessed else "uncursed"
    if item.count == 1:
        expected = ("a" if blessed else "an") + f" {label} potion of extra healing"
    else:
        expected = f"{item.count} {label} potions of extra healing"
    if item.text != expected:
        return False

    # The appearance glyph, not the identified name, determines ghost/djinni risk.
    glyph = int(item.glyphs[0])
    if not nh.glyph_is_object(glyph):
        return False
    appearance = nh.objdescr.from_idx(nh.glyph_to_obj(glyph)).oc_descr
    return bool(appearance) and appearance not in ("milky", "smoky")


class HealerVitality:
    def __init__(self, agent):
        self.agent = agent
        self.attempts = 0
        self.last_turn = -1
        self.expected_max = 0

    def choose(self):
        agent = self.agent
        bl = agent.blstats
        limit={Character.HEALER:2,Character.TOURIST:1}.get(agent.character.role,0)
        if (self.attempts >= limit or bl.time > 100 or bl.time <= self.last_turn
                or agent.resumed_game
                or agent.character.prop.polymorph or agent.no_free_hand()
                or bl.hitpoints != bl.max_hitpoints or bl.max_hitpoints < self.expected_max
                or bl.hunger_state >= Hunger.HUNGRY
                or agent.last_observation["blstats"][nh.NLE_BL_CONDITION]):
            return None

        level = agent.current_level()
        pos = (bl.y, bl.x)
        if (level.key() != (Level.DUNGEONS_OF_DOOM, 1) or level.shop[pos]
                or level.shop_interior[pos] or agent.global_logic.dive.diving):
            return None
        # The opening staircase may still be hidden by our own glyph.
        at_start = level.stair_destination.get(pos) == ((Level.PLANE, 1), (None, None))
        if not at_start and level.objects[pos] not in G.FLOOR:
            return None
        tracker = agent.monster_tracker
        if (tracker.monster_mask & ~tracker.peaceful_monster_mask).any():
            return None

        # InventoryItems holds only carried, top-level stacks in letter order.
        extras = [item for item in agent.inventory.items if _safe_extra(item)]
        if sum(item.count for item in extras) <= limit:
            return None
        return max(extras, key=lambda item: item.status)

    @Strategy.wrap
    def strategy(self):
        item = self.choose()
        if item is None:
            yield False
            return
        yield True
        agent = self.agent
        bl = agent.blstats
        # Commit before quaff can trigger a higher-priority strategy. A missing
        # HP increase blocks the second dose even after an interrupted action.
        self.attempts += 1
        self.last_turn = int(bl.time)
        self.expected_max = int(bl.max_hitpoints) + (5 if item.status == Item.BLESSED else 2)
        agent.log(f"HEALER_VITALITY dose={self.attempts} expected_max={self.expected_max}")
        agent.inventory.quaff(item, smart=False)
