"""Metrics and an output-free validation probe for the V2 training pilot."""

import hashlib
import math
import statistics
import time
from pathlib import Path

from tinymath.utils.config import config_hash
from tinymath.utils.io import read_jsonl, sha256_file

PILOT_STEPS = 200
PROBE_QUESTIONS = 20
PROBE_MAX_NEW_TOKENS = 240


class PilotMeasurements:
    def __init__(self, cuda, clock=time.monotonic):
        self.cuda = cuda
        self.clock = clock
        self.steps = []
        self.losses = {}
        self.supervised_tokens = 0
        self.started = None

    def on_step_begin(self, args, state, control, **kwargs):
        self.cuda.synchronize()
        self.started = self.clock()
        self.supervised_tokens = 0

    def record_microbatch(self, labels):
        self.supervised_tokens += int((labels[:, 1:] != -100).sum().item())

    def on_step_end(self, args, state, control, **kwargs):
        self.cuda.synchronize()
        seconds = self.clock() - self.started
        if state.global_step != len(self.steps) + 1 or seconds <= 0 or not self.supervised_tokens:
            raise ValueError("training pilot step or measurement differs")
        self.steps.append({"step": state.global_step, "seconds": seconds,
                           "supervised_tokens_including_eos": self.supervised_tokens})

    def on_log(self, args, state, control, logs=None, **kwargs):
        if logs and "loss" in logs:
            step, loss = state.global_step, logs["loss"]
            if step in self.losses or not math.isfinite(loss) or loss < 0:
                raise ValueError("invalid training pilot step loss")
            self.losses[step] = loss

    def summary(self, *, examples, batch_size, epochs, physical_gpus):
        if len(self.steps) != PILOT_STEPS or set(self.losses) != set(range(1, PILOT_STEPS + 1)):
            raise ValueError("training pilot must measure all 200 optimizer steps")
        elapsed = sum(row["seconds"] for row in self.steps)
        tokens = sum(row["supervised_tokens_including_eos"] for row in self.steps)
        first = statistics.mean(self.losses[i] for i in range(1, 21))
        last = statistics.mean(self.losses[i] for i in range(PILOT_STEPS - 19, PILOT_STEPS + 1))
        full_steps = math.ceil(examples / batch_size) * epochs
        projection = full_steps * elapsed / PILOT_STEPS
        return {
            "optimizer_steps": PILOT_STEPS,
            "mean_optimizer_step_seconds": elapsed / PILOT_STEPS,
            "supervised_tokens_including_eos": tokens,
            "supervised_tokens_per_second": tokens / elapsed,
            "peak_allocated_bytes": self.cuda.max_memory_allocated(),
            "peak_reserved_bytes": self.cuda.max_memory_reserved(),
            "first_20_mean_loss": first,
            "last_20_mean_loss": last,
            "loss_decreased": last < first,
            "projected_full_optimizer_steps": full_steps,
            "projected_full_training_seconds": projection,
            "projected_full_training_gpu_hours": projection * physical_gpus / 3600,
            "steps": [{**row, "loss": self.losses[row["step"]]} for row in self.steps],
        }


def load_validation_sample(root, question_file=None):
    """Load the fixed probe from the locked split or its pinned question-only export."""
    import json

    splits = Path(root) / "data/splits"
    source = splits / "gsm8k_val.jsonl"
    manifest_path = splits / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_bytes())
    entries = [entry for entry in manifest["files"] if entry["path"] == source.name]
    if len(entries) != 1:
        raise ValueError("locked validation manifest entry missing or duplicated")
    validation_sha = entries[0]["sha256"]
    if question_file is None:
        if sha256_file(source) != validation_sha:
            raise ValueError("validation split differs from the locked manifest")
        rows = [(row["id"], row["question"]) for row in read_jsonl(source)]
        if len(rows) != 500 or len({pid for pid, _ in rows}) != 500:
            raise ValueError("expected 500 unique locked GSM8K validation IDs")
        return sorted(rows)[:PROBE_QUESTIONS], validation_sha

    pin = json.loads((Path(root) / "configs/train/t42_validation_probe.json").read_bytes())
    if (pin["split_manifest_sha256"] != sha256_file(manifest_path)
            or pin["validation_split_sha256"] != validation_sha):
        raise ValueError("question-only probe does not match the locked split")
    payload = Path(question_file).read_bytes()
    if hashlib.sha256(payload).hexdigest() != pin["questions_sha256"]:
        raise ValueError("question-only probe hash differs")
    rows = json.loads(payload)
    if (not isinstance(rows, list) or len(rows) != PROBE_QUESTIONS
            or any(not isinstance(row, dict) or set(row) != {"id", "question"}
                   or any(not isinstance(value, str) or not value for value in row.values())
                   for row in rows)):
        raise ValueError("expected exactly 20 question-only validation records")
    sample = [(row["id"], row["question"]) for row in rows]
    ids = [pid for pid, _ in sample]
    if ids != sorted(set(ids)) or config_hash({"ids": ids}) != pin["sample_ids_sha256"]:
        raise ValueError("question-only validation sample IDs differ")
    return sample, validation_sha


def validation_probe(sample, validation_sha, model, tokenizer, torch, *, check_time):
    """Generate on the verified sample without scoring or saving text."""
    from tinymath.eval.prompts import build_messages, render

    device = next(model.parameters()).device
    model.eval()
    generated_lengths = []
    with torch.no_grad():
        for _, question in sample:
            check_time()
            prompt = render(tokenizer, build_messages("zero_shot", question, system="default"))
            ids = tokenizer.encode(prompt, add_special_tokens=False)
            prompt_ids = torch.tensor([ids], dtype=torch.long, device=device)
            output = model.generate(
                input_ids=prompt_ids, attention_mask=torch.ones_like(prompt_ids),
                do_sample=False, max_new_tokens=PROBE_MAX_NEW_TOKENS, use_cache=True,
                pad_token_id=tokenizer.pad_token_id, eos_token_id=tokenizer.eos_token_id,
            )
            length = int(output.shape[-1]) - len(ids)
            if not 1 <= length <= PROBE_MAX_NEW_TOKENS:
                raise ValueError("validation probe output length differs")
            generated_lengths.append(length)
    check_time()
    return {"split": "gsm8k_val", "outputs": len(generated_lengths),
            "sample_ids_sha256": config_hash({"ids": [pid for pid, _ in sample]}),
            "validation_split_sha256": validation_sha,
            "generated_tokens": sum(generated_lengths)}
