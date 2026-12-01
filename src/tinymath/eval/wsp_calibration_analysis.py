"""Replay saved WSP training traces and stream down-projection statistics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from tinymath.eval.prompts import build_messages, render
from tinymath.eval.wsp import REVISION, WEIGHTS_SHA, sha


def repeated_spans(tokens: list[int]) -> set[int]:
    seen: dict[tuple[int, ...], list[int]] = {}
    for start in range(len(tokens) - 7):
        gram = tuple(tokens[start:start + 8])
        positions = seen.setdefault(gram, [])
        if not positions or start >= positions[-1] + 8:
            positions.append(start)
        if len(positions) == 3:
            return {i for offset in positions for i in range(offset, offset + 8)}
    return set()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("refusing to overwrite private activation summary")
    if torch.cuda.is_available():
        raise ValueError("CPU trace replay only; no GPU job is authorized here")
    if sha(args.snapshot / "model.safetensors") != WEIGHTS_SHA:
        raise ValueError("pinned original checkpoint hash differs")

    sample = json.loads(args.sample.read_text())
    prompt_manifest = json.loads(args.prompts.read_text())
    sample_hash = sha(args.sample)
    prompt_hash = sha(args.prompts)
    pred_rows = [json.loads(line) for line in args.predictions.read_text().splitlines() if line]
    if (len(pred_rows) != 50 or [row["id"] for row in pred_rows] != sample["ids"]
            or sample_hash != prompt_manifest["sample_manifest_sha256"]):
        raise ValueError("saved C0 traces are incomplete or differ from frozen sample")
    if any(row["prompt_sha256"] != p["prompt_sha256"] for row, p in zip(
            pred_rows, prompt_manifest["records"])):
        raise ValueError("prediction/prompt hashes differ")

    train = {row["id"]: row for row in
             (json.loads(line) for line in args.train.read_text().splitlines() if line)}
    tokenizer = AutoTokenizer.from_pretrained(
        args.snapshot, local_files_only=True, trust_remote_code=False,
    )
    tokenizer.padding_side = "left"
    tokenizer.pad_token_id = 2
    model = AutoModelForCausalLM.from_pretrained(
        args.snapshot, local_files_only=True, trust_remote_code=False,
        use_safetensors=True, dtype=torch.bfloat16, attn_implementation="eager",
    ).to("cpu")
    model.eval()
    model.requires_grad_(False)
    layers = model.model.layers
    width = model.config.intermediate_size
    rep_sum = np.zeros((len(layers), width), dtype=np.float64)
    rep_sq = np.zeros_like(rep_sum)
    rep_examples = np.zeros(len(layers), dtype=np.int64)
    other_sum = np.zeros_like(rep_sum)
    other_sq = np.zeros_like(rep_sum)
    other_examples = np.zeros(len(layers), dtype=np.int64)
    active: dict = {}

    def hook_for(layer_index: int):
        def hook(_module, inputs, _output):
            x = inputs[0].detach().float()
            for batch_index, state in enumerate(active["rows"]):
                repeat_positions = state["repeat_positions"]
                other_positions = state["other_positions"]
                if repeat_positions:
                    values = x[batch_index, repeat_positions].abs().mean(dim=0).cpu().numpy()
                    rep_sum[layer_index] += values
                    rep_sq[layer_index] += values * values
                    rep_examples[layer_index] += 1
                if other_positions:
                    values = x[batch_index, other_positions].abs().mean(dim=0).cpu().numpy()
                    other_sum[layer_index] += values
                    other_sq[layer_index] += values * values
                    other_examples[layer_index] += 1
        return hook

    handles = [layer.mlp.down_proj.register_forward_hook(hook_for(i))
               for i, layer in enumerate(layers)]
    try:
        with torch.inference_mode():
            for batch_start in range(0, len(pred_rows), 4):
                batch = pred_rows[batch_start:batch_start + 4]
                records = [train[row["id"]] for row in batch]
                prompts = [render(tokenizer, build_messages("zero_shot", row["question"]))
                           for row in records]
                prompt_inputs = tokenizer(
                    prompts, add_special_tokens=False, padding=True, truncation=False,
                    return_tensors="pt",
                )
                pids = prompt_inputs["input_ids"]
                pmask = prompt_inputs["attention_mask"]
                prompt_width = pids.shape[1]
                tails = [row["generated_token_ids"] for row in batch]
                prefixes = [tail[:-1] for tail in tails]
                max_prefix = max((len(prefix) for prefix in prefixes), default=0)
                sequence = torch.full((len(batch), prompt_width + max_prefix), 2, dtype=torch.long)
                mask = torch.zeros_like(sequence)
                sequence[:, :prompt_width] = pids
                mask[:, :prompt_width] = pmask
                states = []
                for i, (tail, prefix) in enumerate(zip(tails, prefixes)):
                    plen = int(pmask[i].sum().item())
                    if plen == 0 or not tail:
                        raise ValueError("empty prompt or output trace")
                    if prefix:
                        sequence[i, prompt_width:prompt_width + len(prefix)] = torch.tensor(prefix)
                        mask[i, prompt_width:prompt_width + len(prefix)] = 1
                    repeated = repeated_spans(tail)
                    relative = list(range(len(tail)))
                    rep_rel = [position for position in relative if position in repeated]
                    other_rel = [position for position in relative if position not in repeated]
                    states.append({
                        "repeat_positions": [prompt_width - 1 + x for x in rep_rel],
                        "other_positions": [prompt_width - 1 + x for x in other_rel],
                    })
                active["rows"] = states
                position_ids = mask.cumsum(-1) - 1
                position_ids.masked_fill_(mask == 0, 0)
                model.model(
                    input_ids=sequence, attention_mask=mask,
                    position_ids=position_ids, use_cache=False, return_dict=True,
                )
    finally:
        for handle in handles:
            handle.remove()

    if not np.all(rep_examples == 24) or not np.all(other_examples == 50):
        raise ValueError("replayed activation group counts differ from observed repetition groups")

    rep_mean = rep_sum / rep_examples[:, None]
    other_mean = other_sum / other_examples[:, None]
    rep_var = np.maximum(rep_sq / rep_examples[:, None] - rep_mean ** 2, 0)
    other_var = np.maximum(other_sq / other_examples[:, None] - other_mean ** 2, 0)
    pooled = np.sqrt((rep_var + other_var) / 2 + 1e-8)
    contrast = (rep_mean - other_mean) / pooled
    norms = np.stack([
        layer.mlp.down_proj.weight.detach().float().norm(dim=0).cpu().numpy()
        for layer in layers
    ])
    impact = np.maximum(rep_mean - other_mean, 0) * norms
    layer_scores = []
    for index in range(len(layers)):
        order = np.argsort(impact[index])[::-1][:64]
        layer_scores.append({
            "layer": index,
            "top64_positive_delta_times_column_norm_sum": float(impact[index, order].sum()),
            "top_neurons": [{"index": int(j), "mean_abs_repeat": float(rep_mean[index, j]),
                             "mean_abs_other": float(other_mean[index, j]),
                             "standardized_difference": float(contrast[index, j]),
                             "down_proj_column_norm": float(norms[index, j]),
                             "impact_score": float(impact[index, j])} for j in order],
        })
    layer_scores.sort(key=lambda row: row["top64_positive_delta_times_column_norm_sum"],
                      reverse=True)
    result = {
        "schema": "tinymath-vwsp-activation-replay-v1", "model_revision": REVISION,
        "weights_sha256": WEIGHTS_SHA, "sample_manifest_sha256": sample_hash,
        "prompt_manifest_sha256": prompt_hash, "prediction_file_sha256": sha(args.predictions),
        "method": (
            "teacher-forced replay of saved training-only traces; no new tokens generated"
        ),
        "hook": (
            "each Llama MLP down_proj input; per-example absolute activation means; "
            "streaming sums and sumsquares"
        ),
        "groups": {"repeated_positions": 24, "nonrepeated_positions": 50,
                   "repeat_metric": (
                       "first exact 8-token ngram with 3 non-overlapping occurrences; "
                       "mark its 24 tokens"
                   )},
        "parameter_count": model.num_parameters(), "layers": len(layers),
        "intermediate_size": width, "ranked_layers": layer_scores,
        "selection_warning": (
            "Activation association is correlational; calibration edit remains exploratory "
            "and must be selected without validation data."
        ),
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"out": str(args.out), "ranked_layers": [
        {"layer": row["layer"], "top64_score": row["top64_positive_delta_times_column_norm_sum"]}
        for row in layer_scores[:5]], "sha256": sha(args.out)}, indent=2))


if __name__ == "__main__":
    main()
