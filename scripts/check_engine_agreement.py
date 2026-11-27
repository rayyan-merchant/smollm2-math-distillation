"""Prepare, run and compare the fixed 100-item T2.6 validation check."""

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from tinymath.eval.engine_agreement import compare_outputs, generate_engine, validate_request
from tinymath.utils.io import atomic_write_text

ROOT = Path(__file__).resolve().parents[1]


def prepare(path):
    from tinymath.data.loaders import load_split
    from tinymath.eval.evaluator import EvalConfig
    from tinymath.eval.kaggle_probe_task import token_digest
    from tinymath.eval.make_golden import student_revision
    from tinymath.eval.prompts import build_messages, render
    from tinymath.utils.tokens import STUDENT_ID, get_student_tokenizer

    if path.exists():
        raise FileExistsError("Preserve existing agreement requests")
    ready = subprocess.run([sys.executable, str(ROOT / "scripts/coord/check_ready.py"), "T2.6"])
    if ready.returncode != 0:
        raise SystemExit(ready.returncode)
    revision = student_revision()
    tokenizer = get_student_tokenizer(revision)
    cfg = EvalConfig("agreement_val100_s0", "agreement", STUDENT_ID, revision,
                     "zero_shot", "gsm8k_val", 0, engine="hf", batch_size=4, n_items=100)
    items = []
    for row in load_split("gsm8k_val")[:100]:
        messages = build_messages("zero_shot", row["question"])
        prompt = render(tokenizer, messages)
        tokens = tokenizer.encode(prompt, add_special_tokens=False)
        native = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=True)
        native = native["input_ids"] if hasattr(native, "keys") else native
        if tokens != native:
            raise ValueError("Native prompt tokenization differs")
        items.append({"id": row["id"], "prompt": prompt,
                      "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                      "token_ids_sha256": token_digest(tokens)})
    paths = ["configs/prompts.yaml", "src/tinymath/eval/prompts.py",
             "src/tinymath/eval/generation.py", "src/tinymath/eval/scorer.py",
             "data/splits/MANIFEST.json", "configs/revisions.yaml"]
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    request = {"source_commit": source,
               "config": asdict(cfg), "items": items,
               "source_hashes": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                 for name in paths}}
    validate_request(request)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(request, sort_keys=True, separators=(",", ":")))
    print("Prepared 100 fixed validation prompts; no gold or test files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("generate")
    p.add_argument("--request", type=Path, required=True)
    p.add_argument("--engine", choices=["hf", "vllm"], required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("compare")
    p.add_argument("--request", type=Path, required=True)
    p.add_argument("--hf", type=Path, required=True)
    p.add_argument("--vllm", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.out)
        return
    request = json.loads(args.request.read_text())
    if args.action == "generate":
        generate_engine(request, args.engine, args.out)
        return
    if args.out.exists():
        raise FileExistsError("Preserve prior agreement reports")
    report = compare_outputs(request, args.hf, args.vllm)
    atomic_write_text(args.out, json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(f"Agreement: {report['agreeing']}/100 ({report['agreement']:.1%}); required 97%")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
