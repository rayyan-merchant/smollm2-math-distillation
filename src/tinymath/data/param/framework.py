"""Generic exact-arithmetic generation; benchmark templates remain private/local."""

import hashlib
import importlib.util
import random
import re
import string
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

TOPICS = frozenset({"rates", "percent", "ratios", "unit_conversion", "multi_item_purchase", "time"})


@dataclass(frozen=True)
class Template:
    template_id: str
    topic: str
    steps: int
    text: str
    sampler: Callable[[random.Random], dict[str, Any]]
    solve: Callable[[dict[str, Any]], Fraction]
    check: Callable[[dict[str, Any]], Fraction]

    def __post_init__(self) -> None:
        if not isinstance(self.template_id, str) or not re.fullmatch(
            r"[a-z][a-z0-9_]{0,79}",
            self.template_id,
        ):
            raise ValueError("template_id must be a lowercase identifier")
        if self.topic not in TOPICS or type(self.steps) is not int or not 1 <= self.steps <= 6:
            raise ValueError("invalid topic or step count")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("template text must be nonempty")
        for _, name, spec, conversion in string.Formatter().parse(self.text):
            if name is not None and (not name.isidentifier() or spec or conversion):
                raise ValueError("template fields must be plain slot names")
        if not all(callable(fn) for fn in (self.sampler, self.solve, self.check)):
            raise ValueError("sampler, solve and check must be callable")


def template_seed(template_id: str, seed_base: int, split: str) -> int:
    """Even dev seeds and odd test seeds are disjoint for every base/template."""
    if split not in ("dev", "test"):
        raise ValueError("split must be dev or test")
    if type(seed_base) is not int or not 0 <= seed_base < 2**32:
        raise ValueError("seed_base must be an integer in [0, 2**32)")
    digest = hashlib.sha256(f"{seed_base}:{template_id}".encode()).digest()
    return 2 * int.from_bytes(digest, "big") + (split == "test")


def answer_text(value: Fraction) -> str:
    if not isinstance(value, Fraction) or value <= 0 or (value * 100).denominator != 1:
        raise ValueError("answer must be a positive exact value with at most two decimals")
    cents = int(value * 100)
    whole, remainder = divmod(cents, 100)
    return str(whole) if not remainder else f"{whole}.{remainder:02d}".rstrip("0")


def _instance(template: Template, rng: random.Random) -> tuple[str, str]:
    slots = template.sampler(rng)
    if not isinstance(slots, dict) or any(not isinstance(key, str) for key in slots):
        raise ValueError("sampler must return a string-keyed slot mapping")
    if any(type(value) not in (int, str, Fraction) for value in slots.values()):
        raise ValueError("slots must contain only integers, strings or exact Fractions")
    question = template.text.format(**slots).strip()
    if not question or len(question) > 4000:
        raise ValueError("rendered question is empty or too long")
    answer, checked = template.solve(dict(slots)), template.check(dict(slots))
    if not isinstance(checked, Fraction) or answer != checked:
        raise ValueError(f"{template.template_id}: independent answer check disagrees")
    return question, answer_text(answer)


def validate_templates(templates: Sequence[Template], *, trials: int = 1000) -> int:
    if type(trials) is not int or trials < 1000:
        raise ValueError("acceptance requires at least 1000 random instances per template")
    for template in templates:
        rng = random.Random(template_seed(template.template_id, 0, "dev"))
        for _ in range(trials):
            _instance(template, rng)
    return len(templates) * trials


def generate(
    templates: Sequence[Template],
    n_per_template: int,
    seed_base: int,
    split: str,
) -> list[dict[str, Any]]:
    if type(n_per_template) is not int or n_per_template <= 0:
        raise ValueError("n_per_template must be positive")
    template_seed("validation", seed_base, split)
    ids = [t.template_id for t in templates]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("templates must be nonempty with unique IDs")
    records, seen = [], set()
    for template in sorted(templates, key=lambda t: t.template_id):
        rng = random.Random(template_seed(template.template_id, seed_base, split))
        accepted = 0
        for _ in range(max(1000, n_per_template * 100)):
            question, answer = _instance(template, rng)
            normalized = re.sub(r"\W|_", "", question.casefold())
            if normalized in seen:
                continue
            seen.add(normalized)
            records.append(
                {
                    "id": f"param_{split}_{len(records):06d}",
                    "question": question,
                    "gold_answer": answer,
                    "template_id": template.template_id,
                    "topic": template.topic,
                    "steps": template.steps,
                }
            )
            accepted += 1
            if accepted == n_per_template:
                break
        if accepted != n_per_template:
            raise ValueError(f"{template.template_id}: exhausted unique-instance attempts")
    return records


def check_partition(dev: Sequence[Template], test: Sequence[Template]) -> None:
    if not dev or not test:
        raise ValueError("both partitions require templates")
    if {t.template_id for t in dev} & {t.template_id for t in test}:
        raise ValueError("dev/test template IDs overlap")
    if {t.text for t in dev} & {t.text for t in test}:
        raise ValueError("dev/test template text overlaps")
    if {t.topic for t in [*dev, *test]} != TOPICS:
        raise ValueError("catalog must cover all declared topics")


def load_templates(directory: Path) -> list[Template]:
    """Explicitly load trusted locally authored Python files, never model text."""
    paths = sorted(p for p in directory.glob("*.py") if p.name != "__init__.py")
    if not paths:
        raise FileNotFoundError(f"private template catalog absent: {directory}")
    templates = []
    for path in paths:
        if path.read_text().splitlines()[0] != "# HUMAN-REVIEW REQUIRED":
            raise ValueError("each private template file must carry its review marker")
        spec = importlib.util.spec_from_file_location(
            f"_private_{directory.name}_{path.stem}",
            path,
        )
        if spec is None or spec.loader is None:
            raise ValueError("cannot load private template module")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        entries = getattr(module, "TEMPLATES", None)
        if not isinstance(entries, list) or not all(isinstance(t, Template) for t in entries):
            raise ValueError("private module must export a list of Template records")
        templates.extend(entries)
    return templates


def assert_private_isolation(source_root: Path) -> None:
    """Teacher and pool code must not import/read private template modules."""
    paths = list((source_root / "teacher").rglob("*.py"))
    pool = source_root / "data/pools.py"
    if pool.exists():
        paths.append(pool)
    for path in paths:
        if re.search(r"templates_(?:test|dev)|private_support", path.read_text()):
            raise ValueError(f"private template reference in {path}")


def question_only(rows: Sequence[dict[str, Any]]) -> list[dict[str, str]]:
    exported, ids, questions = [], set(), set()
    for row in rows:
        if set(row) != {"id", "question", "gold_answer", "template_id", "topic", "steps"}:
            raise ValueError("unexpected private instance schema")
        if not re.fullmatch(r"param_(?:dev|test)_\d{6}", row["id"]):
            raise ValueError("unexpected instance ID")
        normalized = re.sub(r"\W|_", "", row["question"].casefold())
        if row["id"] in ids or normalized in questions:
            raise ValueError("duplicate cross-partition question or ID")
        ids.add(row["id"])
        questions.add(normalized)
        exported.append({"id": row["id"], "question": row["question"]})
    return exported
