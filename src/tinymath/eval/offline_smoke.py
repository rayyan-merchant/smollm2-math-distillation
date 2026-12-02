"""Exercise core TinyMath components on synthetic CPU-only fixtures.

This is an implementation smoke test, not model or experiment evidence. It does
not load private data, access held-out splits, download models, call an API, or
start a GPU job.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from tinymath.data.gsm8k_convert import convert_solution
from tinymath.data.pools import build_fixture_pools
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import extract_answer, is_correct
from tinymath.teacher.preparation import (
    FixtureLimits,
    ScriptedTransport,
    build_fixture_requests,
    run_fixture,
)
from tinymath.train.sft import prepare_example


class TinyTokenizer:
    """Small deterministic tokenizer substitute used only by this smoke."""

    chat_template = None
    eos_token_id = 2

    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize=False):
        text = "".join(f"<{m['role']}>\n{m['content']}\n" for m in messages)
        if add_generation_prompt:
            return text + "<assistant>\n"
        return text.replace("<assistant>\n", "<assistant>\n", 1) + "</s>"

    def encode(self, text, *, add_special_tokens=False):
        if text.endswith("</s>"):
            return [ord(char) % 250 + 3 for char in text[:-4]] + [self.eos_token_id]
        return [ord(char) % 250 + 3 for char in text]


def _mock_teacher(question: str) -> dict:
    plan = build_fixture_requests(
        [{
            "scope": "synthetic_cpu_preparation_only",
            "split": "gsm8k_train",
            "id": "synthetic_problem_1",
            "question": question,
        }],
        lambda q: [{"role": "user", "content": q}],
        candidates=1,
    )
    request = plan["requests"][0]
    outcome = {
        "custom_id": request["custom_id"],
        "response_id": "synthetic_response_1",
        "usage": {"input_tokens": 4, "output_tokens": 6},
        "model": "gpt-6-luna",
        "status": "completed",
        "text": "The final answer is 4.",
        "finish_reason": "stop",
        "latency_s": 0.01,
    }
    transport = ScriptedTransport({request["custom_id"]: [outcome]})
    state = run_fixture(plan, transport, FixtureLimits())
    return {"plan": plan, "state": state, "text": outcome["text"]}


def run_smoke(output_dir: Path | None = None) -> dict:
    """Run one mock data/prompt/teacher/train/evaluate/report path on CPU."""
    try:
        import torch
        from torch import nn
    except ImportError as error:  # pragma: no cover - environment-dependent
        raise RuntimeError("PyTorch is required for the synthetic CPU training smoke") from error

    torch.manual_seed(0)
    question = "A toy fixture adds 2 and 2. What is the result?"
    source_solution = "Add the two values.\n#### 4"
    converted = convert_solution(source_solution)
    teacher = _mock_teacher(question)
    answer = extract_answer(teacher["text"]).answer
    correct = is_correct(answer, "4", benchmark="gsm8k")
    pool_row = {
        "id": "synthetic_pool_candidate_1",
        "problem_id": "synthetic_problem_1",
        "problem": question,
        "source": "teacher_api",
        "solution": teacher["text"],
        "gold_answer": "4",
        "n_completion_tokens": 6,
        "finish_reason": "stop",
        "meta": {
            "scope": "synthetic_cpu_preparation_only",
            "split": "gsm8k_train",
            "gold_kind": "gold",
        },
    }
    pool = build_fixture_pools(
        [pool_row],
        cap_tokens=32,
        extract_fn=extract_answer,
        score_fn=lambda solution, gold, finish_reason, benchmark: is_correct(
            extract_answer(solution).answer, gold, benchmark=benchmark,
        ),
        decontam_fn=lambda rows: rows,
        extract_equations_fn=lambda _text: [],
        check_equation_fn=lambda _equation: "ok",
        encode_fn=lambda _texts: [],
        n=1,
        seed=0,
    )

    tokenizer = TinyTokenizer()
    encoded = prepare_example(
        {"id": "synthetic_human_1", "problem": question, "solution": converted},
        tokenizer,
        build_messages_fn=lambda problem, system: build_messages(
            "zero_shot", problem, system=system,
        ),
        render_fn=render,
        max_length=1024,
    )
    batch = torch.tensor([encoded["input_ids"]], dtype=torch.long)
    labels = torch.tensor([encoded["labels"]], dtype=torch.long)

    model = nn.Sequential(nn.Embedding(256, 16), nn.Linear(16, 256))
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    before = [parameter.detach().clone() for parameter in model.parameters()]
    model.train()
    logits = model(batch)
    loss = nn.functional.cross_entropy(
        logits[:, :-1].reshape(-1, logits.shape[-1]),
        labels[:, 1:].reshape(-1),
        ignore_index=-100,
    )
    if not torch.isfinite(loss):
        raise RuntimeError("synthetic training loss is not finite")
    loss.backward()
    optimizer.step()
    changed = any(not torch.equal(old, new) for old, new in zip(before, model.parameters()))
    if not changed:
        raise RuntimeError("synthetic optimizer step did not change model weights")

    with tempfile.TemporaryDirectory(prefix="tinymath-offline-smoke-") as temporary:
        checkpoint = Path(temporary) / "tiny-model.pt"
        torch.save(model.state_dict(), checkpoint)
        reloaded = nn.Sequential(nn.Embedding(256, 16), nn.Linear(16, 256))
        reloaded.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
        reloaded.eval()
        with torch.inference_mode():
            generated_token = int(reloaded(batch)[:, -1].argmax(dim=-1).item())
        if not 0 <= generated_token < 256:
            raise RuntimeError("reloaded synthetic model generation failed")

        report = {
            "schema": "tinymath-offline-smoke-v1",
            "scope": "synthetic_cpu_only",
            "data_conversion": "passed",
            "shared_prompt_and_training_preparation": "passed",
            "mock_pool_builder": {
                "raw_rows": len(pool["raw"]),
                "verified_rows": len(pool["verified"]),
                "accepted_training_pool": pool["accepted_training_pool"],
                "human_review_complete": pool["human_review_complete"],
            },
            "mock_teacher": {
                "requests": len(teacher["plan"]["requests"]),
                "completed": sum(r["status"] == "completed"
                                 for r in teacher["state"]["records"].values()),
                "spent_microusd": teacher["state"]["spent_microusd"],
                "live_api_calls": 0,
            },
            "fixture_scoring": {"answer": answer, "correct": correct},
            "synthetic_training": {
                "loss": float(loss.detach()),
                "weights_changed": changed,
                "checkpoint_saved_and_reloaded": True,
                "one_token_generation": generated_token,
            },
            "prohibitions": {
                "private_data_accessed": False,
                "heldout_data_accessed": False,
                "gpu_used": False,
                "paid_api_used": False,
            },
        }
        if output_dir is not None:
            output_dir.mkdir(parents=True, exist_ok=True)
            (output_dir / "offline-smoke.json").write_text(
                json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
        return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(json.dumps(run_smoke(args.out), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
