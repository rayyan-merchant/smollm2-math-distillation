"""Convert GSM8K training solutions and export both human-pool variants.

Run ``python -m tinymath.data.gsm8k_convert`` from the repository root.
"""

import argparse
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from tinymath.data.loaders import load_split
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text, write_jsonl
from tinymath.utils.manifest import write_manifest
from tinymath.utils.tokens import STUDENT_ID, count_tokens, get_student_tokenizer

_ANSWER_LINE = re.compile(
    r"^[ \t]*####[ \t]+(?P<answer>[^\r\n]+?)[ \t]*(?=\r?$)", re.MULTILINE,
)
_BOXED_LINE = re.compile(r"^The final answer is \\boxed\{([^{}\r\n]+)\}\.$", re.MULTILINE)
_CALCULATOR = re.compile(r"<<[^>]*>>")
TRAIN_ROWS = 6973


def _convert(solution: str, *, annotated: bool) -> str:
    if not isinstance(solution, str):
        raise TypeError("solution must be a string")
    text = solution if annotated else _CALCULATOR.sub("", solution)
    matches = list(_ANSWER_LINE.finditer(text))
    if len(matches) != 1:
        raise ValueError("solution requires exactly one nonempty #### answer line")
    match = matches[0]
    if text[match.end():].strip():
        raise ValueError("the #### answer line must be the final nonempty line")
    answer = match.group("answer").strip()
    if not answer or "{" in answer or "}" in answer:
        raise ValueError("final answer must be nonempty and contain no braces")
    final = f"The final answer is \\boxed{{{answer}}}."
    return text[:match.start()] + final + text[match.end():]


def convert_solution(solution: str) -> str:
    """Remove calculator spans and replace the final marker, keeping line breaks."""
    return _convert(solution, annotated=False)


def convert_solution_annotated(solution: str) -> str:
    """Keep calculator spans and replace the final marker, keeping line breaks."""
    return _convert(solution, annotated=True)


def _pool_record(row: dict[str, Any], *, annotated: bool, revision: str) -> dict[str, Any]:
    # Locked splits store the reasoning and answer separately.
    original = f"{row['solution']}\n#### {row['gold_answer']}"
    converter = convert_solution_annotated if annotated else convert_solution
    solution = converter(original)
    answers = _BOXED_LINE.findall(solution)
    if not answers or answers[-1] != row["gold_answer"]:
        raise ValueError(f"{row['id']}: converted final answer differs from source gold")
    if not annotated and "<<" in solution:
        raise ValueError(f"{row['id']}: unclosed calculator annotation")
    return {
        "id": f"human_{row['id']}",
        "source": "human",
        "problem_id": row["id"],
        "problem": row["question"],
        "solution": solution,
        "final_answer": answers[-1],
        "gold_answer": row["gold_answer"],
        # Conversion checks formatting. Answer verification belongs to T3.6.
        "verified": False,
        "n_completion_tokens": count_tokens(solution, revision=revision),
        "meta": {
            "split": "gsm8k_train", "gold_kind": "gold", "annotated": annotated,
            "student_revision": revision,
        },
    }


def build_human_exports(
    output_dir: str | Path | None = None,
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Export validated train-only records and publish their content manifest last."""
    root = Path(os.environ.get("TINYMATH_ROOT", Path(__file__).resolve().parents[3]))
    rows = load_split("gsm8k_train")
    if len(rows) != TRAIN_ROWS:
        raise ValueError(f"expected {TRAIN_ROWS} GSM8K training rows, got {len(rows)}")
    pins = load_yaml(root / "configs/revisions.yaml")
    student = pins["models"]["student"]
    if student["id"] != STUDENT_ID:
        raise ValueError("student tokenizer must use the declared SmolLM2 model")
    revision = student["sha"]
    get_student_tokenizer(revision)
    variants = {
        "human_train.jsonl": [
            _pool_record(row, annotated=False, revision=revision) for row in rows
        ],
        "human_train_annotated.jsonl": [
            _pool_record(row, annotated=True, revision=revision) for row in rows
        ],
    }
    output = Path(output_dir) if output_dir is not None else root / "data/pools"
    destination = (
        Path(manifest_path) if manifest_path is not None
        else root / "reports/pools/human_conversion_manifest.json"
    )
    output.mkdir(parents=True, exist_ok=True)
    # Hash only these exports, so later pool subdirectories are outside this manifest.
    with TemporaryDirectory(prefix=".human-conversion-", dir=output) as temporary:
        staging = Path(temporary)
        for name, records in variants.items():
            write_jsonl(staging / name, records)
        report = json.loads(write_manifest(staging).read_text(encoding="utf-8"))
        report.update({
            "split": "gsm8k_train", "student_revision": revision,
            "dataset_revision": pins["datasets"]["gsm8k"]["sha"],
            "counts": {
                name: {"rows": len(records), "total_completion_tokens": sum(
                    record["n_completion_tokens"] for record in records
                )} for name, records in variants.items()
            },
        })
        for name in variants:
            os.replace(staging / name, output / name)
        atomic_write_text(destination, json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(build_human_exports(args.out, args.manifest), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
