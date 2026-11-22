"""Noun-agreement checks with vocabulary drawn from benchmark templates.

No complete benchmark questions or gold answers are embedded.
"""

import random
import re
from itertools import product

# Singular/nonnoun words ending in s; keep exceptions explicit and small.
S_END_ALLOWLIST = frozenset({"is", "was", "has", "plus", "minus", "bus", "gas", "glass"})
COUNT_NOUNS = frozenset({
    "dollar", "seed", "washer", "clip", "minute", "meter", "tile", "hour",
    "piece", "lantern", "knot", "stand", "cord", "badge", "funnel", "label",
    "tray", "token", "bead", "bolt", "day", "gram", "kilogram", "card", "map",
    "shell", "stone", "ticket", "unit", "square", "position", "herb", "cup",
    "panel", "seal", "centimeter", "liter", "milliliter", "tag", "lamp", "frame",
    "poster", "segment", "break", "proposal", "announcement",
})
MODIFIERS = (
    "damaged|more|blue|large|purple|red|small|yellow|thin|thick|round|square|"
    "pale|dark|additional|full|green|violet|orange|paper|planting"
)
ONE_PLURAL = re.compile(r"\b1 (?P<noun>\w+s)\b", re.IGNORECASE)
NUMBER_NOUN = re.compile(
    rf"(?<![\w.])(?P<count>\d+)\s+(?:(?:{MODIFIERS})\s+){{0,2}}(?P<noun>[a-z]+)\b",
    re.IGNORECASE,
)
ONE_ARE = re.compile(r"\b1\s+are\b", re.IGNORECASE)


def grammar_findings(text: str) -> set[tuple[str, int, str]]:
    """Return compact findings, never the private rendered question text."""
    findings = set()
    for match in ONE_PLURAL.finditer(text):
        noun = match["noun"].lower()
        if noun not in S_END_ALLOWLIST:
            findings.add(("one_plural", 1, noun))
    for match in NUMBER_NOUN.finditer(text):
        count, noun = int(match["count"]), match["noun"].lower()
        if count == 1 and noun.endswith("s") and noun not in S_END_ALLOWLIST:
            findings.add(("one_plural", count, noun))
        elif count > 1 and noun in COUNT_NOUNS:
            findings.add(("many_singular", count, noun))
    if ONE_ARE.search(text):
        findings.add(("one_are", 1, "are"))
    return findings


class UpperEndpointRng:
    """Only for grammar stress cases, never benchmark generation."""

    def randint(self, lower, upper):
        return upper


def scan_catalog_grammar(templates, *, decorate_slots=None, large_c_limits=None):
    """Render the full c/d/e Cartesian grid; never evaluate stress-case answers.

    1..12 intentionally includes values outside some samplers' valid bounds.
    These are grammar-only probes, not generated benchmark instances. For
    remaining templates the caller supplies their actual upper c bound, derived
    by running the unchanged sampler with UpperEndpointRng.
    """
    limits = large_c_limits or {}
    failures, rendered = {}, 0
    for template in templates:
        base = template.sampler(UpperEndpointRng())
        # Also check ordinary sampler output so missing decoration cannot hide.
        for rng in (random.Random(0), UpperEndpointRng()):
            slots = template.sampler(rng)
            findings = grammar_findings(template.text.format(**slots))
            if findings:
                failures.setdefault(template.template_id, set()).update(findings)
        limit = max(12, limits.get(template.template_id, 12))
        for c, d, e in product(range(1, limit + 1), range(1, 13), range(1, 13)):
            slots = {**base, "c": c, "d": d, "e": e}
            if decorate_slots is not None:
                decorate_slots(slots)
            findings = grammar_findings(template.text.format(**slots))
            if findings:
                failures.setdefault(template.template_id, set()).update(findings)
            rendered += 1
    return failures, rendered
