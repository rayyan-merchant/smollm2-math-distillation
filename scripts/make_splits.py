"""Build and validate the deterministic GSM8K splits."""

import argparse
import json
from pathlib import Path
import random
import re

from tinymath.utils.io import atomic_write_text, read_jsonl, write_jsonl
from tinymath.utils.manifest import write_manifest


def normalize(question):
    return re.sub(r"[^\w]|_", "", question.lower())


def convert(rows, split):
    for index, row in enumerate(rows):
        reasoning, separator, answer = row["answer"].rpartition("####")
        if not separator or not answer.strip():
            raise ValueError(f"Missing gold answer in {split} row {index}")
        yield {
            "id": f"gsm8k_{split}_{index}",
            "question": row["question"],
            "solution": reasoning.strip(),
            "gold_answer": answer.strip().replace(",", ""),
        }


def run(raw, out, seed):
    train = list(convert(read_jsonl(raw / "gsm8k_train.jsonl"), "train"))
    test = list(convert(read_jsonl(raw / "gsm8k_test.jsonl"), "test"))
    if (len(train), len(test)) != (7473, 1319):
        raise ValueError("Unexpected source split counts")

    indices = list(range(len(train)))
    random.Random(seed).shuffle(indices)
    val = [train[index] for index in indices[:500]]
    val_questions = {normalize(row["question"]) for row in val}
    test_questions = {normalize(row["question"]) for row in test}
    if val_questions & test_questions:
        raise ValueError("Validation and test share normalized questions")

    held_out = val_questions | test_questions
    kept = []
    removed = []
    for index in sorted(indices[500:]):
        row = train[index]
        if normalize(row["question"]) in held_out:
            removed.append(row["id"])
        else:
            kept.append(row)

    eligible = [row["id"] for row in kept if 2 <= len(row["solution"].splitlines()) <= 4]
    fewshot = random.Random(43).sample(eligible, 5)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", kept), ("val", val), ("test", test)):
        write_jsonl(out / f"gsm8k_{name}.jsonl", rows)
    atomic_write_text(out / "fewshot_ids.json", json.dumps(fewshot, indent=2) + "\n")
    manifest = write_manifest(out)
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    metadata.update({"seed": seed, "fewshot_seed": 43, "removed_train_ids": removed})
    atomic_write_text(manifest, json.dumps(metadata, sort_keys=True, indent=2) + "\n")
    print(f"train={len(kept)} val={len(val)} test={len(test)} removed={len(removed)} fewshot={len(fewshot)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("data/splits"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run(args.raw, args.out, args.seed)
