"""Extract the pinned NLE action table without importing or executing its code.

Usage:
    python knowledge/extract_actions.py --source /path/to/nle/nethack/actions.py

Only enum constants, the two enum merges, and the ACTIONS concatenation are
interpreted. Unknown expressions fail closed. No NLE dependency is required.
The source is an input, not vendored game code. Metadata and annotations are
kept separate from mechanically extracted action indices and keycodes.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import tokenize
from typing import Any


NLE_REPOSITORY = "https://github.com/NetHack-LE/nle"
NLE_TAG = "v1.3.0"
NLE_COMMIT = "70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655"
ACTION_GIT_BLOB = "7f3ea5f86dff0797db3fe6a7df564b5d0f215b34"
SOURCE_PATH = "nle/nethack/actions.py"
SCHEMA = "nethacker.actions/v1"


# Command parameters are a human-audited starting taxonomy, not an exhaustive
# grammar. APPLY, CAST and INVOKE dispatch on the selected object/spell.
PARAMETERS = {
    "EXTCMD": ["command_text"], "ADJUST": ["inventory_item", "letter"],
    "ANNOTATE": ["text"], "APPLY": ["inventory_item", "object_specific"],
    "CALL": ["selection", "text"], "CAST": ["spell", "direction_or_target"],
    "CHAT": ["direction", "dialogue"], "CLOSE": ["direction"],
    "DIP": ["inventory_item", "inventory_item_or_terrain", "confirmation"],
    "DROP": ["inventory_item", "count"], "DROPTYPE": ["class", "menu", "count"],
    "EAT": ["inventory_or_floor_item", "confirmation"],
    "ENGRAVE": ["inventory_item_or_fingers", "append_confirmation", "text"],
    "ENHANCE": ["skill_menu", "confirmation"], "FIGHT": ["direction"],
    "FIRE": ["direction_or_target"], "FORCE": ["confirmation"],
    "GLANCE": ["map_cursor"], "INVENTTYPE": ["class"],
    "INVOKE": ["inventory_item", "object_specific"], "JUMP": ["map_cursor"],
    "KICK": ["direction"], "KNOWNCLASS": ["class"],
    "LOOT": ["container", "menu", "inventory_items", "count"],
    "MONSTER": ["form_specific"], "MOVE": ["direction"],
    "MOVEFAR": ["direction"], "OFFER": ["inventory_or_floor_item"],
    "OPEN": ["direction"], "OPTIONS": ["menu", "option_specific"],
    "PAY": ["confirmation", "payment_menu"], "PICKUP": ["menu", "count"],
    "PRAY": ["confirmation"], "PUTON": ["inventory_item", "hand"],
    "QUAFF": ["inventory_item_or_terrain", "confirmation"],
    "QUIT": ["confirmation"], "QUIVER": ["inventory_item"],
    "READ": ["inventory_item", "effect_specific"], "REMOVE": ["inventory_item"],
    "RIDE": ["direction", "confirmation"], "RUB": ["inventory_item", "object_specific"],
    "RUSH": ["direction"], "RUSH2": ["direction"], "SAVE": ["confirmation"],
    "SEESPELLS": ["spell_menu"], "SEETRAP": ["direction"],
    "TAKEOFF": ["inventory_item"], "TAKEOFFALL": ["menu"],
    "TELEPORT": ["confirmation", "map_cursor"],
    "THROW": ["inventory_item", "count", "direction_or_target"],
    "TIP": ["container", "confirmation"], "TRAVEL": ["map_cursor"],
    "UNTRAP": ["direction", "confirmation"], "WEAR": ["inventory_item"],
    "WHATDOES": ["key"], "WHATIS": ["map_cursor", "symbol_or_text"],
    "WIELD": ["inventory_item"], "ZAP": ["inventory_item", "direction_or_target"],
}

CATEGORIES = {
    "movement": "FIGHT MOVE MOVEFAR RUSH RUSH2 JUMP TRAVEL TELEPORT RIDE",
    "terrain": "OPEN CLOSE KICK SEARCH FORCE UNTRAP SIT",
    "combat": "FIRE THROW CAST ZAP MONSTER TURN TWOWEAPON SWAP",
    "inventory": "ADJUST DROP DROPTYPE PICKUP LOOT TIP QUIVER",
    "equipment": "WIELD WEAR TAKEOFF TAKEOFFALL PUTON REMOVE",
    "resource_use": "APPLY DIP EAT ENGRAVE INVOKE QUAFF READ RUB WIPE",
    "character": "CHAT ENHANCE OFFER PRAY",
    "commerce": "PAY",
    "information": "ATTRIBUTES CONDUCT GLANCE HISTORY INVENTORY INVENTTYPE KNOWN KNOWNCLASS LOOK OVERVIEW SEEALL SEEAMULET SEEARMOR SEEGOLD SEERINGS SEESPELLS SEETOOLS SEETRAP SEEWEAPON VERSION VERSIONSHORT WHATDOES WHATIS EXTLIST",
    "interface": "EXTCMD ANNOTATE AUTOPICKUP CALL ESC OPTIONS QUIT REDRAW SAVE SHELL",
}
CATEGORY_BY_NAME = {name: group for group, names in CATEGORIES.items() for name in names.split()}


def _literal(node: ast.expr) -> int:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if len(node.args) != 1 or node.keywords:
            raise ValueError("unsupported constant call")
        argument = node.args[0]
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str) and len(argument.value) == 1:
            value = ord(argument.value)
        else:
            value = _literal(argument)
        if node.func.id == "ord":
            if not isinstance(argument, ast.Constant) or not isinstance(argument.value, str):
                raise ValueError("ord requires one character")
            return value
        if node.func.id == "M":
            return 0x80 | value
        if node.func.id == "C":
            return 0x1F & value
    raise ValueError(f"unsupported constant expression: {ast.dump(node)}")


def _members(expression: ast.expr, enums: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    if isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Add):
        return _members(expression.left, enums) + _members(expression.right, enums)
    if isinstance(expression, ast.Call) and isinstance(expression.func, ast.Name):
        if expression.func.id in {"tuple", "list"} and len(expression.args) == 1 and not expression.keywords:
            return _members(expression.args[0], enums)
    if isinstance(expression, ast.Name) and expression.id in enums:
        # IntEnum iteration omits aliases within one class, but ACTIONS retains
        # equal-valued members from different classes.
        seen: set[int] = set()
        result = []
        for item in enums[expression.id]:
            if item["keycode"] not in seen:
                result.append(item)
                seen.add(item["keycode"])
        return result
    raise ValueError(f"unsupported ACTIONS expression: {ast.dump(expression)}")


def _key(value: int) -> str:
    if value == 13:
        return "ENTER"
    if value == 27:
        return "ESC"
    if value == 32:
        return "SPACE"
    if value < 32:
        return "CTRL-" + chr(value + 64)
    if value >= 128:
        return "META-" + chr(value & 127)
    return chr(value)


def extract(source: str, *, verify_pin: bool = True) -> dict[str, Any]:
    raw = source.encode("utf-8")
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if verify_pin and blob != ACTION_GIT_BLOB:
        raise ValueError(f"source blob mismatch: expected {ACTION_GIT_BLOB}, got {blob}")
    comments = {token.start[0]: token.string.lstrip("# ") for token in tokenize.generate_tokens(io.StringIO(source).readline) if token.type == tokenize.COMMENT}
    enums: dict[str, list[dict[str, Any]]] = {}
    table: list[dict[str, Any]] | None = None
    for node in ast.parse(source).body:
        if isinstance(node, ast.ClassDef) and any(isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id == "enum" and base.attr == "IntEnum" for base in node.bases):
            entries = []
            for assignment in node.body:
                if isinstance(assignment, ast.Assign) and len(assignment.targets) == 1 and isinstance(assignment.targets[0], ast.Name):
                    entries.append({"class": node.name, "name": assignment.targets[0].id, "keycode": _literal(assignment.value), "source_line": assignment.lineno, "description": comments.get(assignment.end_lineno, "")})
            enums[node.name] = entries
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            value = node.value
            if isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) and isinstance(value.func.value, ast.Name) and value.func.value.id == "enum" and value.func.attr == "IntEnum":
                if len(value.args) != 2 or not isinstance(value.args[1], ast.Dict):
                    raise ValueError("unsupported enum merge")
                merged = []
                for key, entry in zip(value.args[1].keys, value.args[1].values):
                    if key is not None or not isinstance(entry, ast.Attribute) or entry.attr != "__members__" or not isinstance(entry.value, ast.Name) or entry.value.id not in enums:
                        raise ValueError("unsupported enum member source")
                    merged.extend({**member, "class": name} for member in enums[entry.value.id])
                enums[name] = merged
            if name == "ACTIONS":
                table = _members(value, enums)
    if table is None:
        raise ValueError("ACTIONS assignment not found")
    active_aliases: dict[int, list[str]] = {}
    indices: dict[int, list[int]] = {}
    for index, item in enumerate(table):
        active_aliases.setdefault(item["keycode"], []).append(item["class"] + "." + item["name"])
        indices.setdefault(item["keycode"], []).append(index)
    source_aliases: dict[int, list[str]] = {}
    for enum_name, members in enums.items():
        for member in members:
            source_aliases.setdefault(member["keycode"], []).append(enum_name + "." + member["name"])
    actions = []
    for index, item in enumerate(table):
        cls, name, keycode = item["class"], item["name"], item["keycode"]
        if cls in {"CompassDirection", "CompassDirectionLonger", "MiscDirection"}:
            category = "movement"
        elif cls == "MiscAction":
            category = "interface"
        elif cls == "TextCharacters":
            category = "prompt_character"
        else:
            category = CATEGORY_BY_NAME.get(name, "unclassified")
        actions.append({"index": index, **item, "key": _key(keycode), "aliases": active_aliases[keycode], "source_enum_aliases": source_aliases[keycode], "same_key_indices": indices[keycode], "category": category, "parameters": PARAMETERS.get(name, []) if cls == "Command" else [], "parameter_status": "curated_non_exhaustive", "normal_command": cls == "Command", "runtime_note": "disabled in NLE" if name == "SHELL" else "context-dependent key, parse prompts before sending"})
    used = {item["class"] for item in table}
    excluded = [{**item, "key": _key(item["keycode"])} for cls in ("UnsafeActions", "WizardCommand") if cls not in used for item in enums.get(cls, [])]
    return {
        "schema": SCHEMA,
        "source": {"repository": NLE_REPOSITORY, "tag": NLE_TAG, "commit": NLE_COMMIT, "path": SOURCE_PATH, "url": f"{NLE_REPOSITORY}/blob/{NLE_COMMIT}/{SOURCE_PATH}", "git_blob_sha1": blob, "sha256": hashlib.sha256(raw).hexdigest(), "pin_verified": blob == ACTION_GIT_BLOB},
        "semantics": {"index_is_not_keycode": True, "actions_are_contextual_keystrokes": True, "parameters_are_exhaustive": False, "wizard_commands_in_action_table": False, "mapping_scope": "exact ACTIONS tuple, including duplicate keycodes across enum classes"},
        "action_count": len(actions), "unique_keycode_count": len(indices),
        "command_count": sum(item["class"] == "Command" for item in actions),
        "actions": actions, "excluded_enum_members": excluded,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("actions.json"))
    args = parser.parse_args()
    catalogue = extract(args.source.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{catalogue['action_count']} action indices, {catalogue['unique_keycode_count']} keycodes, {catalogue['command_count']} Command members -> {args.out}")


if __name__ == "__main__":
    main()
