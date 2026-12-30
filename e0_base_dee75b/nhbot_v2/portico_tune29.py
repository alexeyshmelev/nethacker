"""Solve the Stronghold feedback puzzle using only NLE messages.

dungeon.c chooses five symbols independently. music.c only returns a
count in place (gears) and a count displaced (tumblers). Duplicates
must consume each matching position at most once.
"""
from collections import Counter
from itertools import product
import re

SYMBOLS = "ABCDEFG"
LIMIT = 10


def possibilities():
    return ["".join(s) for s in product(SYMBOLS, repeat=5)]


def score(target, guess):
    right = sum(a == b for a, b in zip(target, guess))
    shared = sum(min(target.count(c), guess.count(c)) for c in set(guess))
    return right, shared - right


def choose(pool):
    """Minimize expected survivors over deterministic spread-out guesses."""
    if len(pool) == 7**5:
        return SYMBOLS[:5]
    if len(pool) < 3:
        return pool[0]
    k = min(17, len(pool))
    def rank(code):
        buckets = Counter(score(t, code) for t in pool).values()
        return sum(n*n for n in buckets), max(buckets), code
    return min((pool[j*(len(pool)-1)//(k-1)] for j in range(k)), key=rank)


def feedback(message):
    """Neither an interrupted command nor deafness is a zero-match report."""
    if "extract a strange sound" not in message or "vibrations" in message:
        return None
    gears = re.findall(r"(\d+) gears? turn", message)
    tumblers = re.findall(r"(\d+) tumblers? click", message)
    if len(gears) > 1 or len(tumblers) > 1:
        return None
    g, t = int(gears[0]) if gears else 0, int(tumblers[0]) if tumblers else 0
    if g + t > 5 or g == 5:
        return None
    if (not gears and "gear" in message) or (not tumblers and "tumbler" in message):
        return None
    return g, t


def play(a, item, code):
    """Apply without improvisation. Never queue puzzle keys outside getlin."""
    from nle.nethack import actions as A
    letter = a.inventory.items.get_letter(item)
    sent = []

    def answer():
        if "What do you want to use or apply?" not in a.single_message:
            return
        yield letter
        if "Improvise?" not in a.single_message:
            return
        yield "n"
        if "Play the passtune?" in a.single_message:
            sent.append("known")
            yield "y"
        elif "What tune are you playing?" in a.single_message and code:
            for c in code + "\r":
                if not a._observation["misc"][1]:
                    return
                if c == "\r":
                    sent.append("trial")
                yield c

    with a.atom_operation():
        a.step(A.Command.APPLY, answer())
    return sent[0] if sent else None
