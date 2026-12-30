"""Convert surplus known medicine into lasting HP and spare carrying capacity."""
import nle.nethack as nh
from .character import Character
from .glyph import Hunger, SS

def eligible(a):
    b = a.blstats
    if (b.dungeon_number != 0 or b.depth != 1 or b.time > 160 or b.experience_level > 2
            or a.character.role != Character.HEALER
            or b.hunger_state != Hunger.NOT_HUNGRY or b.prop_mask or a.character.prop.polymorph
            or b.hitpoints != b.max_hitpoints or b.max_hitpoints >= 32
            or getattr(a,"_tonic_spent",0) >= 5 or b.time <= getattr(a,"_tonic_after",-1)):
        return False
    lv=a.current_level()
    p=b.y,b.x
    return (not lv.shop[p] and not lv.shop_interior[p] and lv.objects[p] not in (SS.S_fountain,SS.S_sink)
            and not a._hurt_recently(5) and not a.in_pit() and not a.get_visible_monsters()
            and not a.global_logic.known._unpaid())

def plan(a):
    """Only take fully identified, known-BUC potions from the live pack."""
    if not eligible(a):
        return None
    b=a.blstats
    healing=[]
    extra=[]
    for i in a.inventory.items:
        if (i.category!=nh.POTION_CLASS or not i.is_unambiguous()
                or i.status not in (i.UNCURSED,i.BLESSED) or i.shop_status!=i.NOT_SHOP
                or i.count<1 or "diluted" in i.text):
            continue
        # Do not risk a ghost or djinni here. Keep this option for real emergencies.
        if len(i.glyphs)!=1 or not nh.glyph_is_object(int(i.glyphs[0])):
            continue
        description=nh.objdescr.from_idx(nh.glyph_to_obj(int(i.glyphs[0]))).oc_descr
        if not description or description in ("milky","smoky"):
            continue
        label=" "+(i.text or "").split(" named ")[0].split(" called ")[0]+" "
        if " blessed " not in label and " uncursed " not in label:
            continue
        if i.object.name=="extra healing":
            extra.append(i)
        elif i.object.name=="healing":
            healing.append(i)
    strong=sum(i.count for i in extra)
    if strong>1:
        return max(extra,key=lambda i:i.status==i.BLESSED)
    # Healing 6d4 is replaceable by the Healer's spell. Retain two even with spare mana.
    if strong>=1 and sum(i.count for i in healing)>2:
        return min(healing,key=lambda i:i.status==i.BLESSED)
    return None

def use(a,item):
    b=a.blstats
    before=int(b.max_hitpoints)
    spent=getattr(a,"_tonic_spent",0)
    # Limit attempts even if a milky or smoky occupant prevents the normal result.
    a._tonic_spent=spent+1
    a._tonic_after=int(b.time)
    a.inventory.quaff(item)
    after=int(a.blstats.max_hitpoints)
    a.log(f"TONIC {item.object.name} maxhp {before}->{after} n={spent+1}")
    if after<=before:
        a._tonic_after=int(a.blstats.time)+16
