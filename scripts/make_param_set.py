"""Check local drafts, prepare private H15 review, or export after human approval."""

import argparse
import csv
import hashlib
import io
import json
import os
import random
from pathlib import Path
from tempfile import TemporaryDirectory

from tinymath.data.param import framework as framework_module
from tinymath.data.param.framework import (
    assert_private_isolation,
    check_partition,
    generate,
    load_templates,
    question_only,
    validate_templates,
)
from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, write_jsonl
from tinymath.utils.manifest import write_manifest

ROOT = Path(__file__).resolve().parents[1]


def source_records(private_root: Path) -> list[dict[str, str]]:
    paths = [*private_root.glob("templates_dev/*.py"), *private_root.glob("templates_test/*.py")]
    support = private_root / "private_support.py"
    if support.exists():
        paths.append(support)
    return [
        {
            "path": p.relative_to(private_root).as_posix(),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted(paths)
    ] + [
        {
            "path": "runtime/tinymath/data/param/framework.py",
            "sha256": hashlib.sha256(Path(framework_module.__file__).read_bytes()).hexdigest(),
        }
    ]


def require_review(
    root: Path,
    review_path: Path,
    sources: list[dict[str, str]],
    seed: int,
) -> None:
    state_path = root / "state/tasks/H15.yaml"
    if not state_path.exists():
        raise PermissionError("H15 human review must be done before final export")
    state = load_yaml(state_path)
    if state.get("status") != "done":
        raise PermissionError("H15 human review must be done before final export")
    encoded = review_path.read_bytes()
    digest = hashlib.sha256(encoded).hexdigest()
    if digest not in state.get("evidence", ""):
        raise PermissionError("H15 evidence must identify the exact private review manifest SHA256")
    if json.loads(encoded).get("seed") != seed:
        raise PermissionError("export seed differs from the reviewed draft")
    if json.loads(encoded)["sources"] != sources:
        raise PermissionError("private templates changed since human review")


def review_packet(path: Path, sources, dev, test, rows, seed: int) -> None:
    path.mkdir(parents=True, exist_ok=False)
    payload = {
        "sources": sources,
        "source_digest": config_hash({"sources": sources}),
        "templates": [
            {"template_id": t.template_id, "topic": t.topic, "steps": t.steps, "text": t.text}
            for t in [*dev, *test]
        ],
        "seed": seed,
    }
    atomic_write_text(
        path / "review_manifest.json",
        json.dumps(payload, sort_keys=True, indent=2) + "\n",
    )
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=["id", "question", "labeler_1_answer", "labeler_2_answer", "notes"]
    )
    writer.writeheader()
    for row in random.Random(seed).sample(rows, 20):
        writer.writerow({"id": row["id"], "question": row["question"]})
    atomic_write_text(path / "twenty_questions.csv", buffer.getvalue())
    # Gold is deliberately absent from the hand-solving sheet and all console output.
    print("Private review packet created; review all templates and solve the 20 sampled questions.")
    digest = hashlib.sha256((path / "review_manifest.json").read_bytes()).hexdigest()
    print("Review manifest SHA256:", digest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, default=ROOT / "src/tinymath/data/param")
    parser.add_argument("--out", type=Path, default=ROOT / "data/param")
    parser.add_argument("--seed", type=int, default=0)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--review-packet", type=Path)
    parser.add_argument("--review-manifest", type=Path)
    args = parser.parse_args()
    assert_private_isolation(ROOT / "src/tinymath")
    sources = source_records(args.private_root)
    if not args.check and args.review_packet is None:
        if args.review_manifest is None:
            parser.error("final export requires --review-manifest and completed H15")
        require_review(ROOT, args.review_manifest, sources, args.seed)
        handoff = ROOT / "handoffs/HO-09.md"
        if handoff.exists():
            metadata = load_yaml_frontmatter(handoff)
            if metadata.get("status") in ("READY", "DRAFT"):
                raise PermissionError("revoke live HO-09 before changing exports")
    dev = load_templates(args.private_root / "templates_dev")
    test = load_templates(args.private_root / "templates_test")
    check_partition(dev, test)
    if len(dev) != 10 or not 30 <= len(test) <= 40:
        raise ValueError("draft target is 10 dev templates and 30-40 test templates")
    trials = validate_templates([*dev, *test])
    dev_rows = generate(dev, 5, args.seed, "dev")
    test_rows = generate(test, 6, args.seed, "test")
    questions = question_only([*dev_rows, *test_rows])
    if args.review_packet is not None:
        review_packet(args.review_packet, sources, dev, test, questions, args.seed)
    elif not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
        outputs = {
            "param_dev.jsonl": dev_rows,
            "param_test.jsonl": test_rows,
            "param_heldout_questions.jsonl": questions,
        }
        export_records(args.out, outputs)
    print(
        json.dumps(
            {
                "dev_templates": len(dev),
                "test_templates": len(test),
                "dev_instances": len(dev_rows),
                "test_instances": len(test_rows),
                "independent_checks": trials,
            },
            sort_keys=True,
        )
    )


def export_records(output: Path, outputs: dict[str, list]) -> None:
    """Repair interrupted identical exports; refuse replacement with changed data."""
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".param-export-", dir=output) as temporary:
        staging = Path(temporary)
        for name, rows in outputs.items():
            if Path(name).name != name:
                raise ValueError("output names must be simple filenames")
            write_jsonl(staging / name, rows)
            destination = output / name
            if destination.exists() and destination.read_bytes() != (staging / name).read_bytes():
                raise FileExistsError(
                    "existing parameterized export differs; inspect before replacing"
                )
        manifest = write_manifest(staging).read_text()
        for name in outputs:
            if not (output / name).exists():
                os.replace(staging / name, output / name)
        atomic_write_text(output / "MANIFEST.json", manifest)


def load_yaml_frontmatter(path: Path) -> dict:
    import yaml

    return yaml.safe_load(path.read_text().split("---", 2)[1]) or {}


if __name__ == "__main__":
    main()
