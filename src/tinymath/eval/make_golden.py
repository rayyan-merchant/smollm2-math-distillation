"""Discover the pinned student default system and regenerate synthetic goldens.

Run as ``python -m tinymath.eval.make_golden --write-config``. This module is
owned by Rija; the requested thin scripts/make_golden.py wrapper still needs an
ownership entry before it can be added.
"""

import argparse
import hashlib
import re
from pathlib import Path
from typing import Any

import yaml

from tinymath.eval.prompts import MATH_SYSTEM, ROOT, V1, ZERO_SHOT, build_messages, render
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text
from tinymath.utils.tokens import STUDENT_ID, get_student_tokenizer

QUESTIONS = (
    "What is 2 + 3?",
    "A box holds 4 rows of 3 beads. How many beads are there?",
    "Half of 18 is how much?",
)
EXEMPLARS = [
    {"id": f"fixture_{index}", "question": question, "solution": solution}
    for index, (question, solution) in enumerate([
        ("What is 1 + 2?", "1 + 2 = 3.\nThe final answer is \\boxed{3}."),
        ("What is 7 - 3?", "7 - 3 = 4.\nThe final answer is \\boxed{4}."),
        ("What is 2 times 4?", "2 * 4 = 8.\nThe final answer is \\boxed{8}."),
        ("What is 12 divided by 3?", "12 / 3 = 4.\nThe final answer is \\boxed{4}."),
        ("What is 3 + 5?", "3 + 5 = 8.\nThe final answer is \\boxed{8}."),
    ])
]


def student_revision(root: Path = ROOT) -> str:
    model = load_yaml(root / "configs/revisions.yaml").get("models", {}).get("student", {})
    revision = model.get("sha")
    if model.get("id") != STUDENT_ID or not isinstance(revision, str) or not re.fullmatch(
        r"[a-f0-9]{40}", revision,
    ):
        raise ValueError("student tokenizer requires the declared model and a full pinned SHA")
    return revision


def discover_default(tokenizer: Any) -> str:
    """Infer the native default from rendered output, never a hand-typed literal."""
    user = {"role": "user", "content": "TINYMATH_USER_PROBE_91827"}
    marker = "TINYMATH_SYSTEM_PROBE_91827"
    implicit = tokenizer.apply_chat_template([user], add_generation_prompt=True, tokenize=False)
    explicit = tokenizer.apply_chat_template(
        [{"role": "system", "content": marker}, user],
        add_generation_prompt=True, tokenize=False,
    )
    if explicit.count(marker) != 1:
        raise ValueError("cannot identify the system message in the pinned chat template")
    prefix, suffix = explicit.split(marker)
    if not suffix or not implicit.startswith(prefix) or not implicit.endswith(suffix):
        raise ValueError("native default system could not be inferred from rendered probes")
    default = implicit[len(prefix):len(implicit) - len(suffix)]
    if not default.strip():
        raise ValueError("pinned tokenizer has no nonempty implicit default system")
    checked = tokenizer.apply_chat_template(
        [{"role": "system", "content": default}, user],
        add_generation_prompt=True, tokenize=False,
    )
    if checked != implicit:
        raise ValueError("explicit extracted default differs from native template behavior")
    return default


def configuration(tokenizer: Any, revision: str) -> dict[str, Any]:
    return {
        "schema_version": 1, "model_id": STUDENT_ID, "model_revision": revision,
        "chat_template_sha256": hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),
        "system_prompts": {"default": discover_default(tokenizer), "math": MATH_SYSTEM},
        "templates": {"zero_shot": ZERO_SHOT, "v1": V1},
    }


def golden_text(tokenizer: Any) -> str:
    lines = ["# TinyMath golden prompts: synthetic fixture questions/exemplars only."]
    for index, question in enumerate(QUESTIONS):
        for label, prompt_id, fewshot, system in [
            ("zero_shot", "zero_shot", None, "default"),
            ("five_shot", "zero_shot", EXEMPLARS, "default"),
            ("v1", "v1", None, "default"),
            ("zero_shot", "zero_shot", None, "math"),
        ]:
            lines.extend([
                f"=== {system}/{label}/{index} ===",
                render(tokenizer, build_messages(prompt_id, question, fewshot, system), system),
            ])
    # The pinned native assistant prefix already ends in a newline.
    return "\n".join(lines)


def _require_unpublished(root: Path) -> None:
    path = root / "handoffs/HO-07.md"
    if not path.exists():
        return
    parts = path.read_text(encoding="utf-8").split("---", 2)
    if len(parts) < 3:
        raise ValueError("cannot inspect existing HO-07; refusing to overwrite prompts")
    metadata = yaml.safe_load(parts[1]) or {}
    if metadata.get("status") in ("DRAFT", "READY"):
        raise ValueError("revoke the live HO-07 before rewriting shared prompt artifacts")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-config", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "tests/golden_prompts.txt")
    args = parser.parse_args()
    if args.check and args.write_config:
        parser.error("--check cannot rewrite the prompt configuration")
    if not args.check:
        _require_unpublished(ROOT)
    revision = student_revision()
    tokenizer = get_student_tokenizer(revision)
    discovered = configuration(tokenizer, revision)
    config_path = ROOT / "configs/prompts.yaml"
    if args.write_config:
        atomic_write_text(
            config_path, yaml.safe_dump(discovered, sort_keys=False, allow_unicode=True),
        )
    elif load_yaml(config_path) != discovered:
        raise ValueError("prompt configuration does not match pinned tokenizer discovery")
    expected = golden_text(tokenizer)
    if args.check:
        if args.out.read_text(encoding="utf-8") != expected:
            raise ValueError("golden prompts differ from the pinned tokenizer rendering")
    else:
        atomic_write_text(args.out, expected)
    print(config_path)
    print(args.out)


if __name__ == "__main__":
    main()
