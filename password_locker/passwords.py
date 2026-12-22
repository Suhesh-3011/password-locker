"""Password generator, strength estimate and reuse check."""

import math
import re
import secrets
from collections import Counter

SETS = {
    "upper": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "lower": "abcdefghijklmnopqrstuvwxyz",
    "digits": "0123456789",
    "symbols": "!@#$%^&*()-_=+[]{};:,.?/~",
}
LOOKALIKES = "O0Il1|"
LEVELS = (
    (28, "Very weak", "#ff6b6b"),
    (45, "Weak", "#ff9f5a"),
    (60, "Fair", "#f5c451"),
    (80, "Strong", "#7bd88f"),
    (math.inf, "Very strong", "#3ddc97"),
)
WEAK_BITS = 45


def generate(length, kinds, avoid_lookalikes=False):
    """Random password with at least one character of each chosen kind."""
    sets = [SETS[k] for k in SETS if k in kinds]
    if avoid_lookalikes:
        sets = ["".join(c for c in s if c not in LOOKALIKES) for s in sets]
    if not sets:
        return ""
    chars = [secrets.choice(s) for s in sets]
    chars += [secrets.choice("".join(sets)) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def strength_bits(password):
    if not password:
        return 0
    pool = 0
    for pattern, size in (("[a-z]", 26), ("[A-Z]", 26), ("[0-9]", 10), ("[^a-zA-Z0-9]", 33)):
        if re.search(pattern, password):
            pool += size
    bits = len(password) * math.log2(pool)
    if len(set(password)) == 1:
        bits = min(bits, 10)
    if re.search("password|123456|qwerty|letmein|admin", password, re.I):
        bits = min(bits, 20)
    return bits


def strength(password):
    """(percent, label, colour) for a strength meter."""
    if not password:
        return 0, "", "#2c3a47"
    bits = strength_bits(password)
    label, color = next((name, color) for limit, name, color in LEVELS if bits < limit)
    return min(100, round(bits)), f"{label} · ~{round(bits)} bits", color


def is_weak(password):
    return strength_bits(password) < WEAK_BITS


def reused(entries):
    """The set of passwords used by more than one entry."""
    counts = Counter(e["password"] for e in entries if e["password"])
    return {p for p, n in counts.items() if n > 1}
