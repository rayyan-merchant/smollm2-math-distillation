"""Run one frozen, training-only WSP calibration arm on local CPU.

Private outputs contain generated text and must stay outside version control.
This runner intentionally has no validation/test split option and no GPU path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import score_item
from tinymath.eval.wsp import (
    REVISION,
    WEIGHTS_SHA,
    resolve_calibration_condition,
    sha,
    token_length_summary,
)


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--exclusions", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--prompt-manifest", type=Path, required=True)
    parser.add_argument("--fewshot-ids", type=Path, required=True)
    parser.add_argument("--edit-spec", type=Path)
    parser.add_argument("--condition", choices=("WSP-C0", "WSP-C1", "WSP-C2"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    edit_spec = json.loads(args.edit_spec.read_text()) if args.edit_spec else None
    condition = resolve_calibration_condition(edit_spec, args.condition)
    if args.out.exists():
        raise ValueError("refusing to overwrite private calibration evidence")
    if torch.cuda.is_available():
        raise ValueError("this entry point is CPU-only; GPU authorization is separate")
    torch.set_grad_enabled(False)
    torch.set_num_threads(4)
    torch.manual_seed(0)

    ledger = json.loads(args.exclusions.read_text())
    sample = json.loads(args.sample.read_text())
    prompt_manifest = json.loads(args.prompt_manifest.read_text())
    fewshot = json.loads(args.fewshot_ids.read_text())
    train = load_jsonl(args.train)
    pool = load_jsonl(args.pool)
    train_by_id = {row["id"]: row for row in train}
    pool_by_problem = {row["problem_id"]: row for row in pool}
    ids = sample["ids"]
    exclusions = set(ledger["excluded_ids"])
    if (len(train) != 6973 or len(train_by_id) != 6973
            or set(train_by_id) != set(pool_by_problem)):
        raise ValueError("original training inventory mismatch")
    if (sample.get("selection", {}).get("seed") != 0 or len(ids) != 50
            or len(set(ids)) != 50 or not set(ids) <= set(train_by_id)
            or set(ids) & exclusions or set(ids) & set(fewshot)):
        raise ValueError("frozen calibration sample violates exclusion policy")
    if sample.get("training_inventory_sha256") != sha(args.pool):
        raise ValueError("calibration sample is bound to another training inventory")
    if ledger.get("counts", {}).get("unique_excluded_training_ids") != 105:
        raise ValueError("incomplete current exclusion ledger")

    if sha(args.snapshot / "model.safetensors") != WEIGHTS_SHA:
        raise ValueError("pinned model checkpoint hash mismatch")
    load_started = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(
        args.snapshot, local_files_only=True, trust_remote_code=False,
    )
    if tokenizer.eos_token_id != 2:
        raise ValueError("pinned tokenizer EOS differs from the accepted configuration")
    tokenizer.padding_side = "left"
    tokenizer.pad_token_id = 2
    prompt_rows = {row["id"]: row for row in prompt_manifest["records"]}
    if (prompt_manifest.get("sample_manifest_sha256") != sha(args.sample)
            or prompt_manifest.get("chat_template_sha256")
            != hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
            or set(prompt_rows) != set(ids)):
        raise ValueError("frozen prompt manifest binding differs")
    model = AutoModelForCausalLM.from_pretrained(
        args.snapshot, local_files_only=True, trust_remote_code=False,
        use_safetensors=True, dtype=torch.bfloat16,
        attn_implementation="eager",
    ).to("cpu")
    model.eval()
    model.requires_grad_(False)
    if any(parameter.requires_grad for parameter in model.parameters()):
        raise ValueError("calibration must run without gradients")
    model_load_elapsed = time.perf_counter() - load_started

    edit_metrics = None
    if args.edit_spec:
        spec = edit_spec
        layer_index = spec["layer_index"]
        columns = spec["neuron_indices"]
        strength = spec["strength"]
        if (spec.get("base_model_weights_sha256") != WEIGHTS_SHA
                or spec.get("operation") != "attenuate_down_proj_columns"
                or type(layer_index) is not int or not 0 <= layer_index < len(model.model.layers)
                or not isinstance(columns, list) or len(columns) != 64
                or len(set(columns)) != len(columns)
                or any(type(i) is not int or not 0 <= i < model.config.intermediate_size
                       for i in columns)
                or not isinstance(strength, (int, float)) or not 0 < strength <= .25):
            raise ValueError("invalid or unbound calibration edit specification")
        weight = model.model.layers[layer_index].mlp.down_proj.weight
        before_tensor = weight.detach().clone()
        before_columns = before_tensor[:, columns].contiguous()
        with torch.no_grad():
            edited_columns = (weight[:, columns].float() * (1.0 - strength)).to(weight.dtype)
            weight[:, columns] = edited_columns
        changed = int(torch.count_nonzero(weight.detach() != before_tensor).item())
        total = model.num_parameters()
        if changed == 0 or changed > total // 1000:
            raise ValueError("actual changed parameters violate the sparse edit cap")
        after_columns = weight.detach()[:, columns].contiguous()
        def byte_view(tensor):
            return tensor.view(torch.uint8).cpu().numpy().reshape(-1).copy()

        edit_metrics = {
            "layer_index": layer_index, "neuron_indices": columns,
            "strength": strength, "changed_elements": changed,
            "changed_fraction": changed / total,
            "absolute_frobenius": float(torch.linalg.vector_norm(
                weight.detach().float() - before_tensor.float()
            ).item()),
            "relative_frobenius": float(torch.linalg.vector_norm(
                weight.detach().float() - before_tensor.float()
            ).item() / torch.linalg.vector_norm(before_tensor.float()).item()),
            "before_tensor_sha256": hashlib.sha256(
                before_tensor.view(torch.uint8).cpu().numpy().tobytes()
            ).hexdigest(),
            "after_tensor_sha256": hashlib.sha256(
                weight.detach().view(torch.uint8).cpu().numpy().tobytes()
            ).hexdigest(),
            "patch_file": "edit.patch.npz",
        }
        args.out.mkdir(parents=True)
        np.savez_compressed(
            args.out / "edit.patch.npz", neuron_indices=np.asarray(columns, dtype=np.int32),
            before_bytes=byte_view(before_columns), after_bytes=byte_view(after_columns),
            shape=np.asarray(before_columns.shape, dtype=np.int32),
            dtype=np.asarray([str(weight.dtype)]),
        )
        edit_metrics["patch_sha256"] = sha(args.out / "edit.patch.npz")
    else:
        args.out.mkdir(parents=True)
    predictions_path = args.out / "predictions.jsonl"
    started = time.perf_counter()
    counts = {"correct": 0, "valid": 0, "format_failure": 0,
              "truncated": 0, "repeated": 0, "tokens": []}
    ids_in_order = []
    with predictions_path.open("x") as output_file, torch.inference_mode():
        for start in range(0, len(ids), 4):
            batch_ids = ids[start:start + 4]
            records = [train_by_id[item] for item in batch_ids]
            prompts = [render(tokenizer, build_messages("zero_shot", row["question"]))
                       for row in records]
            for row, prompt in zip(records, prompts):
                expected = prompt_rows[row["id"]]
                actual_ids = tokenizer.encode(prompt, add_special_tokens=False)
                if (digest(prompt.encode()) != expected["prompt_sha256"]
                        or digest(json.dumps(actual_ids, separators=(",", ":")).encode())
                        != expected["input_token_ids_sha256"]):
                    raise ValueError("runtime prompt/tokenization differs from frozen preflight")
            tokenized = tokenizer(
                prompts, add_special_tokens=False, padding=True, truncation=False,
                return_tensors="pt",
            )
            input_ids, attention = tokenized["input_ids"], tokenized["attention_mask"]
            config = GenerationConfig(
                do_sample=False, num_beams=1, num_return_sequences=1,
                max_new_tokens=512, min_new_tokens=0, eos_token_id=2,
                pad_token_id=2, bos_token_id=1, use_cache=True,
                cache_implementation="dynamic", repetition_penalty=1.0,
                no_repeat_ngram_size=0, forced_bos_token_id=None,
                forced_eos_token_id=None, suppress_tokens=None,
                begin_suppress_tokens=None, disable_compile=True,
            )
            generated = model.generate(
                input_ids=input_ids, attention_mask=attention, generation_config=config,
            )
            width = input_ids.shape[1]
            for row, prompt, prompt_ids, mask, output_ids in zip(
                records, prompts, input_ids, attention, generated,
            ):
                tail = [int(value) for value in output_ids[width:].tolist()]
                eos_at = tail.index(2) + 1 if 2 in tail else None
                finish = "stop" if eos_at is not None else "length"
                if eos_at is not None:
                    tail = tail[:eos_at]
                text = tokenizer.decode(tail, skip_special_tokens=True)
                try:
                    score = score_item(text, row["gold_answer"], finish, benchmark="gsm8k")
                except Exception as error:
                    failed_record = {
                        "id": row["id"], "prompt_sha256": digest(prompt.encode()),
                        "generated_token_ids": tail, "output": text,
                        "finish_reason": finish, "n_output_tokens": len(tail),
                        "scoring_error": type(error).__name__,
                    }
                    output_file.write(json.dumps(failed_record, ensure_ascii=False) + "\n")
                    output_file.flush()
                    raise
                valid = not score.format_failure
                repeated = False
                grams: dict[tuple[int, ...], list[int]] = {}
                for index in range(max(0, len(tail) - 7)):
                    gram = tuple(tail[index:index + 8])
                    positions = grams.setdefault(gram, [])
                    if not positions or index >= positions[-1] + 8:
                        positions.append(index)
                    if len(positions) >= 3:
                        repeated = True
                        break
                counts["correct"] += int(score.correct)
                counts["valid"] += int(valid)
                counts["format_failure"] += int(score.format_failure)
                counts["truncated"] += int(score.truncated)
                counts["repeated"] += int(repeated)
                counts["tokens"].append(len(tail))
                ids_in_order.append(row["id"])
                record = {
                    "id": row["id"], "prompt_sha256": digest(prompt.encode()),
                    "input_token_ids_sha256": digest(json.dumps(
                        [int(v) for v, keep in zip(prompt_ids.tolist(), mask.tolist()) if keep],
                        separators=(",", ":"),
                    ).encode("ascii")),
                    "generated_token_ids": tail, "output": text,
                    "finish_reason": finish, "n_output_tokens": len(tail),
                    "correct": score.correct, "valid_numeric_answer": valid,
                    "format_failure": score.format_failure, "truncated": score.truncated,
                    "repeated_8gram": repeated,
                }
                output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            output_file.flush()

    elapsed = time.perf_counter() - started
    token_lengths = token_length_summary(counts["tokens"])
    summary = {
        "schema": "tinymath-vwsp-calibration-arm-v1",
        "condition": condition,
        "model_revision": REVISION,
        "model_weights_sha256": sha(args.snapshot / "model.safetensors"),
        "tokenizer_revision": REVISION,
        "tokenizer_config_sha256": sha(args.snapshot / "tokenizer_config.json"),
        "train_inventory_sha256": sha(args.train), "human_pool_sha256": sha(args.pool),
        "calibration_manifest_sha256": sha(args.sample),
        "exclusion_ledger_sha256": sha(args.exclusions),
        "fewshot_ids_sha256": sha(args.fewshot_ids),
        "prompt_config_sha256": sha(Path("configs/prompts.yaml")),
        "prompt_manifest_sha256": sha(args.prompt_manifest),
        "edit_spec_sha256": sha(args.edit_spec) if args.edit_spec else None,
        "edit_metrics": edit_metrics,
        "system": "default", "prompt_id": "zero_shot", "scorer": "legacy-v1",
        "runtime": {"python": platform.python_version(), "torch": torch.__version__,
                    "transformers": __import__("transformers").__version__,
                    "device": "cpu", "dtype": str(model.dtype), "attention": "eager",
                    "batch_size": 4, "max_new_tokens": 512, "do_sample": False,
                    "seed": 0, "threads": torch.get_num_threads(), "cache": "dynamic"},
        "generation_count": len(ids_in_order), "ids_in_manifest_order": ids_in_order,
        "metrics": {"correct": counts["correct"], "valid_numeric": counts["valid"],
                    "format_failures": counts["format_failure"], "truncated": counts["truncated"],
                    "repeated": counts["repeated"],
                    "mean_output_tokens": token_lengths["mean"],
                    "median_output_tokens": token_lengths["median"],
                    "p95_output_tokens": token_lengths["p95_nearest_rank"],
                    "max_output_tokens": token_lengths["max"]},
        "measured_generation_wall_seconds": elapsed,
        "measured_model_and_tokenizer_load_seconds": model_load_elapsed,
        "output_sha256": sha(predictions_path),
        "questions_or_gold_in_output_artifact": False,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"generation_count": len(ids_in_order), "metrics": summary["metrics"],
                      "measured_generation_wall_seconds": elapsed,
                      "output_sha256": summary["output_sha256"],
                      "summary_path": str(args.out / "summary.json")}, indent=2))


if __name__ == "__main__":
    main()
