# Complete NLE action interface

Source: [v1.3.0, 70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655](https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/nethack/actions.py)

All indices below are exact. Parameter annotations are curated and incomplete. In prompts, the same key can select an item or enter text instead of executing its normal command.

| Index | Enum member | Keycode | Key | Parameters |
|---:|---|---:|---|---|
| 0 | CompassDirection.N | 107 | k | none listed |
| 1 | CompassDirection.E | 108 | l | none listed |
| 2 | CompassDirection.S | 106 | j | none listed |
| 3 | CompassDirection.W | 104 | h | none listed |
| 4 | CompassDirection.NE | 117 | u | none listed |
| 5 | CompassDirection.SE | 110 | n | none listed |
| 6 | CompassDirection.SW | 98 | b | none listed |
| 7 | CompassDirection.NW | 121 | y | none listed |
| 8 | CompassDirectionLonger.N | 75 | K | none listed |
| 9 | CompassDirectionLonger.E | 76 | L | none listed |
| 10 | CompassDirectionLonger.S | 74 | J | none listed |
| 11 | CompassDirectionLonger.W | 72 | H | none listed |
| 12 | CompassDirectionLonger.NE | 85 | U | none listed |
| 13 | CompassDirectionLonger.SE | 78 | N | none listed |
| 14 | CompassDirectionLonger.SW | 66 | B | none listed |
| 15 | CompassDirectionLonger.NW | 89 | Y | none listed |
| 16 | MiscDirection.UP | 60 | < | none listed |
| 17 | MiscDirection.DOWN | 62 | > | none listed |
| 18 | MiscDirection.WAIT | 46 | . | none listed |
| 19 | MiscAction.MORE | 13 | ENTER | none listed |
| 20 | Command.EXTCMD | 35 | # | command_text |
| 21 | Command.EXTLIST | 191 | META-? | none listed |
| 22 | Command.ADJUST | 225 | META-a | inventory_item, letter |
| 23 | Command.ANNOTATE | 193 | META-A | text |
| 24 | Command.APPLY | 97 | a | inventory_item, object_specific |
| 25 | Command.ATTRIBUTES | 24 | CTRL-X | none listed |
| 26 | Command.AUTOPICKUP | 64 | @ | none listed |
| 27 | Command.CALL | 67 | C | selection, text |
| 28 | Command.CAST | 90 | Z | spell, direction_or_target |
| 29 | Command.CHAT | 227 | META-c | direction, dialogue |
| 30 | Command.CLOSE | 99 | c | direction |
| 31 | Command.CONDUCT | 195 | META-C | none listed |
| 32 | Command.DIP | 228 | META-d | inventory_item, inventory_item_or_terrain, confirmation |
| 33 | Command.DROP | 100 | d | inventory_item, count |
| 34 | Command.DROPTYPE | 68 | D | class, menu, count |
| 35 | Command.EAT | 101 | e | inventory_or_floor_item, confirmation |
| 36 | Command.ENGRAVE | 69 | E | inventory_item_or_fingers, append_confirmation, text |
| 37 | Command.ENHANCE | 229 | META-e | skill_menu, confirmation |
| 38 | Command.ESC | 27 | ESC | none listed |
| 39 | Command.FIGHT | 70 | F | direction |
| 40 | Command.FIRE | 102 | f | direction_or_target |
| 41 | Command.FORCE | 230 | META-f | confirmation |
| 42 | Command.GLANCE | 59 | ; | map_cursor |
| 43 | Command.HISTORY | 86 | V | none listed |
| 44 | Command.INVENTORY | 105 | i | none listed |
| 45 | Command.INVENTTYPE | 73 | I | class |
| 46 | Command.INVOKE | 233 | META-i | inventory_item, object_specific |
| 47 | Command.JUMP | 234 | META-j | map_cursor |
| 48 | Command.KICK | 4 | CTRL-D | direction |
| 49 | Command.KNOWN | 92 | \ | none listed |
| 50 | Command.KNOWNCLASS | 96 | ` | class |
| 51 | Command.LOOK | 58 | : | none listed |
| 52 | Command.LOOT | 236 | META-l | container, menu, inventory_items, count |
| 53 | Command.MONSTER | 237 | META-m | form_specific |
| 54 | Command.MOVE | 109 | m | direction |
| 55 | Command.MOVEFAR | 77 | M | direction |
| 56 | Command.OFFER | 239 | META-o | inventory_or_floor_item |
| 57 | Command.OPEN | 111 | o | direction |
| 58 | Command.OPTIONS | 79 | O | menu, option_specific |
| 59 | Command.OVERVIEW | 15 | CTRL-O | none listed |
| 60 | Command.PAY | 112 | p | confirmation, payment_menu |
| 61 | Command.PICKUP | 44 | , | menu, count |
| 62 | Command.PRAY | 240 | META-p | confirmation |
| 63 | Command.PUTON | 80 | P | inventory_item, hand |
| 64 | Command.QUAFF | 113 | q | inventory_item_or_terrain, confirmation |
| 65 | Command.QUIT | 241 | META-q | confirmation |
| 66 | Command.QUIVER | 81 | Q | inventory_item |
| 67 | Command.READ | 114 | r | inventory_item, effect_specific |
| 68 | Command.REDRAW | 18 | CTRL-R | none listed |
| 69 | Command.REMOVE | 82 | R | inventory_item |
| 70 | Command.RIDE | 210 | META-R | direction, confirmation |
| 71 | Command.RUB | 242 | META-r | inventory_item, object_specific |
| 72 | Command.RUSH | 103 | g | direction |
| 73 | Command.RUSH2 | 71 | G | direction |
| 74 | Command.SAVE | 83 | S | confirmation |
| 75 | Command.SEARCH | 115 | s | none listed |
| 76 | Command.SEEALL | 42 | * | none listed |
| 77 | Command.SEEAMULET | 34 | " | none listed |
| 78 | Command.SEEARMOR | 91 | [ | none listed |
| 79 | Command.SEEGOLD | 36 | $ | none listed |
| 80 | Command.SEERINGS | 61 | = | none listed |
| 81 | Command.SEESPELLS | 43 | + | spell_menu |
| 82 | Command.SEETOOLS | 40 | ( | none listed |
| 83 | Command.SEETRAP | 94 | ^ | direction |
| 84 | Command.SEEWEAPON | 41 | ) | none listed |
| 85 | Command.SHELL | 33 | ! | none listed |
| 86 | Command.SIT | 243 | META-s | none listed |
| 87 | Command.SWAP | 120 | x | none listed |
| 88 | Command.TAKEOFF | 84 | T | inventory_item |
| 89 | Command.TAKEOFFALL | 65 | A | menu |
| 90 | Command.TELEPORT | 20 | CTRL-T | confirmation, map_cursor |
| 91 | Command.THROW | 116 | t | inventory_item, count, direction_or_target |
| 92 | Command.TIP | 212 | META-T | container, confirmation |
| 93 | Command.TRAVEL | 95 | _ | map_cursor |
| 94 | Command.TURN | 244 | META-t | none listed |
| 95 | Command.TWOWEAPON | 88 | X | none listed |
| 96 | Command.UNTRAP | 245 | META-u | direction, confirmation |
| 97 | Command.VERSION | 246 | META-v | none listed |
| 98 | Command.VERSIONSHORT | 118 | v | none listed |
| 99 | Command.WEAR | 87 | W | inventory_item |
| 100 | Command.WHATDOES | 38 | & | key |
| 101 | Command.WHATIS | 47 | / | map_cursor, symbol_or_text |
| 102 | Command.WIELD | 119 | w | inventory_item |
| 103 | Command.WIPE | 247 | META-w | none listed |
| 104 | Command.ZAP | 122 | z | inventory_item, direction_or_target |
| 105 | TextCharacters.PLUS | 43 | + | none listed |
| 106 | TextCharacters.MINUS | 45 | - | none listed |
| 107 | TextCharacters.SPACE | 32 | SPACE | none listed |
| 108 | TextCharacters.APOS | 39 | ' | none listed |
| 109 | TextCharacters.QUOTE | 34 | " | none listed |
| 110 | TextCharacters.NUM_0 | 48 | 0 | none listed |
| 111 | TextCharacters.NUM_1 | 49 | 1 | none listed |
| 112 | TextCharacters.NUM_2 | 50 | 2 | none listed |
| 113 | TextCharacters.NUM_3 | 51 | 3 | none listed |
| 114 | TextCharacters.NUM_4 | 52 | 4 | none listed |
| 115 | TextCharacters.NUM_5 | 53 | 5 | none listed |
| 116 | TextCharacters.NUM_6 | 54 | 6 | none listed |
| 117 | TextCharacters.NUM_7 | 55 | 7 | none listed |
| 118 | TextCharacters.NUM_8 | 56 | 8 | none listed |
| 119 | TextCharacters.NUM_9 | 57 | 9 | none listed |
| 120 | TextCharacters.DOLLAR | 36 | $ | none listed |

## Duplicate keycodes

| Key | Indices | Aliases |
|---|---|---|
| " | 77, 109 | Command.SEEAMULET, TextCharacters.QUOTE |
| $ | 79, 120 | Command.SEEGOLD, TextCharacters.DOLLAR |
| + | 81, 105 | Command.SEESPELLS, TextCharacters.PLUS |

## Defined outside the action tuple

These enum members are not extra legal action indices. `NetHackChallenge` disables wizard mode.

| Enum member | Keycode | Key |
|---|---:|---|
| UnsafeActions.HELP | 63 | ? |
| UnsafeActions.PREVMSG | 16 | CTRL-P |
| WizardCommand.WIZDETECT | 5 | CTRL-E |
| WizardCommand.WIZGENESIS | 7 | CTRL-G |
| WizardCommand.WIZIDENTIFY | 9 | CTRL-I |
| WizardCommand.WIZLEVELPORT | 22 | CTRL-V |
| WizardCommand.WIZMAP | 6 | CTRL-F |
| WizardCommand.WIZWHERE | 15 | CTRL-O |
| WizardCommand.WIZWISH | 23 | CTRL-W |
