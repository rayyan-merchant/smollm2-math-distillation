"""T3.14 offline teacher lifecycle; there is deliberately no live API adapter.

The scripted transport below is an internal test contract, not an asserted SDK
response schema. Every fixture, checkpoint, shard and report is marked synthetic.
"""

import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from tinymath.utils.io import atomic_write_text

SCOPE = "synthetic_cpu_preparation_only"
SETTINGS = {
    "model": "gpt-6-luna",
    "reasoning": {"effort": "none"},
    "temperature": 0.7,
    "top_p": 1.0,
    "max_output_tokens": 768,
    "store": False,
    "tools": [],
    "tool_choice": "none",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def build_fixture_requests(problems, render_messages, *, candidates=4):
    """Project only question text into the mock renderer; never accept source gold."""
    if type(candidates) is not int or not 1 <= candidates <= 4 or not problems:
        raise ValueError("bounded nonempty fixture request required")
    seen, requests = set(), []
    for problem in problems:
        if set(problem) != {"scope", "split", "id", "question"}:
            raise ValueError("question-only schema required; gold/solutions/hints are forbidden")
        if (
            problem["scope"] != SCOPE
            or problem["split"] != "gsm8k_train"
            or not isinstance(problem["id"], str)
            or not problem["id"].startswith("synthetic_")
            or problem["id"] in seen
            or not isinstance(problem["question"], str)
            or not problem["question"].strip()
        ):
            raise ValueError("unique synthetic train-only fixtures required")
        seen.add(problem["id"])
        messages = render_messages(problem["question"])
        if (
            not isinstance(messages, list)
            or not messages
            or any(
                set(m) != {"role", "content"}
                or m["role"] not in {"system", "user"}
                or not isinstance(m["content"], str)
                or "<|" in m["content"]
                for m in messages
            )
        ):
            raise ValueError("API messages required; no serialized chat tokens or demonstrations")
        body = {**copy.deepcopy(SETTINGS), "input": messages}
        for candidate in range(candidates):
            request = {
                "scope": SCOPE,
                "problem_id": problem["id"],
                "candidate": candidate,
                "body": copy.deepcopy(body),
            }
            request["custom_id"] = "synthetic_" + digest(request)[:32]
            requests.append(request)
    return {"scope": SCOPE, "requests": requests, "plan_sha256": digest(requests)}


@dataclass(frozen=True)
class FixtureLimits:
    """Integer micro-USD mock pricing, never a claim about actual provider rates."""

    max_attempts_per_candidate: int = 2
    max_total_attempts: int = 40
    stage_cap_microusd: int = 1_000_000
    chain_available_microusd: int = 1_000_000
    reservation_per_attempt_microusd: int = 10_000
    input_microusd_per_token: int = 2
    output_microusd_per_token: int = 5

    def validate(self):
        if any(type(value) is not int or value <= 0 for value in asdict(self).values()):
            raise ValueError("positive integer mock limits and prices required")
        if self.max_attempts_per_candidate > 3:
            raise ValueError("fixture attempt ceiling exceeded")


class AmbiguousSubmission(RuntimeError):
    """Unknown outcome: preserve liability and reconcile, never resubmit blindly."""


class ScriptedTransport:
    """In-memory scripted submit/collect; no network, SDK, credentials or models."""

    def __init__(self, outcomes):
        self.outcomes = copy.deepcopy(outcomes)
        self.submitted = []
        self.pending = {}
        self.interrupted = set()

    def submit(self, request):
        custom_id = request["custom_id"]
        steps = self.outcomes[custom_id]
        if not steps:
            raise ValueError("missing scripted outcome")
        outcome = steps.pop(0)
        self.submitted.append(custom_id)
        if outcome.get("submit_ambiguous"):
            raise AmbiguousSubmission("scripted ambiguous submit")
        submission = f"synthetic_submission_{len(self.submitted)}"
        self.pending[submission] = outcome
        return submission

    def collect(self, submission):
        outcome = self.pending[submission]
        if outcome.get("interrupt_once") and submission not in self.interrupted:
            self.interrupted.add(submission)
            raise InterruptedError("scripted interrupted collection")
        return copy.deepcopy(outcome)


def redact_error(text):
    return re.sub(
        r"(?i)(bearer\s+)[^\s]+|([?&](?:token|api_key)=)[^&\s]+|\bsk-[a-z0-9_-]+",
        lambda m: (m.group(1) or m.group(2) or "") + "[REDACTED]",
        str(text),
    )


def _validate_plan(plan):
    if plan.get("scope") != SCOPE or digest(plan["requests"]) != plan.get("plan_sha256"):
        raise ValueError("only hash-bound offline fixture plans are allowed")
    ids, positions = set(), set()
    for request in plan["requests"]:
        without_id = {k: v for k, v in request.items() if k != "custom_id"}
        custom_id = "synthetic_" + digest(without_id)[:32]
        body = request.get("body", {})
        if (
            set(request) != {"scope", "problem_id", "candidate", "body", "custom_id"}
            or request["scope"] != SCOPE
            or request["custom_id"] != custom_id
            or custom_id in ids
            or (request["problem_id"], request["candidate"]) in positions
            or type(request["candidate"]) is not int
            or not 0 <= request["candidate"] < 4
            or not str(request["problem_id"]).startswith("synthetic_")
            or set(body) != set(SETTINGS) | {"input"}
            or any(body.get(k) != v for k, v in SETTINGS.items())
        ):
            raise ValueError("fixture request identity/settings drift")
        ids.add(custom_id)
        positions.add((request["problem_id"], request["candidate"]))
    if not ids:
        raise ValueError("nonempty fixture plan required")


def index_fixture_responses(plan, responses):
    """Normalize shuffled mock batch collection by ID, never by provider order."""
    _validate_plan(plan)
    expected = [r["custom_id"] for r in plan["requests"]]
    indexed = {}
    for response in responses:
        key = response.get("custom_id")
        if key not in expected or key in indexed:
            raise ValueError("unknown/duplicate response ID")
        indexed[key] = response
    if set(indexed) != set(expected):
        raise ValueError("incomplete response inventory")
    return [indexed[key] for key in expected]


def _validate_ledger(state, limits):
    attempts = [a for record in state["records"].values() for a in record["attempts"]]
    counters = ("attempts", "spent_microusd", "reserved_microusd")
    if any(type(state.get(k)) is not int or state[k] < 0 for k in counters):
        raise ValueError("invalid resume accounting")
    pending = sum(a["status"] in {"submit_started", "submitted"} for a in attempts)
    spent = sum(a.get("cost_microusd", 0) for a in attempts)
    if (
        state["attempts"] != len(attempts)
        or state["spent_microusd"] != spent
        or state["reserved_microusd"] != pending * limits.reservation_per_attempt_microusd
    ):
        raise ValueError("resume ledger does not reconcile")
    for custom_id, record in state["records"].items():
        if len(record["attempts"]) > limits.max_attempts_per_candidate:
            raise ValueError("resume exceeds per-candidate attempts")
        if record["status"] == "completed":
            result = record.get("result")
            if (
                not record["attempts"]
                or record["attempts"][-1]["status"] != "completed"
                or not isinstance(result, dict)
                or result.get("custom_id") != custom_id
                or result.get("response_id") != record["attempts"][-1].get("response_id")
                or not isinstance(result.get("text"), str)
            ):
                raise ValueError("completed resume record lacks matching result evidence")
    if state["attempts"] > limits.max_total_attempts:
        raise ValueError("resume exceeds global attempts")
    if any(record["status"] == "incident" for record in state["records"].values()):
        raise ValueError("prior cost/model/status incident requires explicit human review")


def _new_state(plan, limits):
    return {
        "scope": SCOPE,
        "plan_sha256": plan["plan_sha256"],
        "limits": asdict(limits),
        "attempts": 0,
        "spent_microusd": 0,
        "reserved_microusd": 0,
        "records": {
            r["custom_id"]: {"status": "new", "attempts": [], "result": None}
            for r in plan["requests"]
        },
    }


def run_fixture(plan, transport, limits, *, state=None, checkpoint=None):
    """Resume successful/pending requests without another submit; cap every attempt.

    ``checkpoint`` is an injected fixture persistence callback. A checkpoint is
    taken before submit/collect, so an ambiguous or interrupted attempt remains
    reserved and cannot be hidden by restarting the runner.
    """
    limits.validate()
    _validate_plan(plan)
    if type(transport) is not ScriptedTransport:
        raise ValueError("only the offline scripted fixture transport is allowed")
    state = _new_state(plan, limits) if state is None else state
    expected = _new_state(plan, limits)
    if any(state.get(k) != expected[k] for k in ("scope", "plan_sha256", "limits")):
        raise ValueError("resume plan or budget changed")
    if set(state["records"]) != set(expected["records"]):
        raise ValueError("resume custom ID inventory differs")
    _validate_ledger(state, limits)
    checkpoint = checkpoint or (lambda value: None)
    for request in plan["requests"]:
        record = state["records"][request["custom_id"]]
        if record["status"] == "ambiguous":
            raise AmbiguousSubmission("explicit reconciliation required before any retry")
        while record["status"] in {"new", "retryable", "submitted"}:
            if record["status"] != "submitted":
                if (
                    len(record["attempts"]) >= limits.max_attempts_per_candidate
                    or state["attempts"] >= limits.max_total_attempts
                ):
                    record["status"] = "attempt_cap"
                    checkpoint(copy.deepcopy(state))
                    break
                liable = state["spent_microusd"] + state["reserved_microusd"]
                if liable + limits.reservation_per_attempt_microusd > min(
                    limits.stage_cap_microusd,
                    limits.chain_available_microusd,
                ):
                    raise ValueError("stage/whole-chain cap including in-flight liability exceeded")
                state["reserved_microusd"] += limits.reservation_per_attempt_microusd
                state["attempts"] += 1
                attempt = {"status": "submit_started", "submission_id": None}
                record["attempts"].append(attempt)
                # Crash before the returned ID is persisted is ambiguous, not 'new'.
                record["status"] = "ambiguous"
                checkpoint(copy.deepcopy(state))
                try:
                    attempt["submission_id"] = transport.submit(request)
                except AmbiguousSubmission:
                    checkpoint(copy.deepcopy(state))
                    raise
                record["status"] = "submitted"
                attempt["status"] = "submitted"
                checkpoint(copy.deepcopy(state))
            attempt = record["attempts"][-1]
            response = transport.collect(attempt["submission_id"])
            if response.get("custom_id") != request["custom_id"]:
                raise ValueError(
                    "unknown/mismatched response ID; retain reservation for reconciliation"
                )
            response_id = response.get("response_id")
            used_ids = {
                a.get("response_id")
                for r in state["records"].values()
                for a in r["attempts"]
                if a.get("response_id")
            }
            if not isinstance(response_id, str) or not response_id or response_id in used_ids:
                raise ValueError("missing/duplicate response ID")
            usage = response.get("usage")
            if (
                not isinstance(usage, dict)
                or set(usage) != {"input_tokens", "output_tokens"}
                or any(type(v) is not int or v < 0 for v in usage.values())
            ):
                raise ValueError("actual mock usage missing; retain in-flight reservation")
            cost = (
                usage["input_tokens"] * limits.input_microusd_per_token
                + usage["output_tokens"] * limits.output_microusd_per_token
            )
            state["reserved_microusd"] -= limits.reservation_per_attempt_microusd
            state["spent_microusd"] += cost
            attempt.update(
                response_id=response_id,
                usage=usage,
                cost_microusd=cost,
                error=redact_error(response.get("error", "")),
            )
            status = response.get("status")
            valid = {"completed", "retryable", "refused", "incomplete", "failed"}
            if (
                cost > limits.reservation_per_attempt_microusd
                or usage["output_tokens"] > SETTINGS["max_output_tokens"]
                or response.get("model") != SETTINGS["model"]
                or status not in valid
            ):
                record["status"] = attempt["status"] = "incident"
                checkpoint(copy.deepcopy(state))
                raise ValueError("unapproved output/model/cost/status drift; actual cost retained")
            if status == "completed" and not isinstance(response.get("text"), str):
                record["status"] = attempt["status"] = "incident"
                checkpoint(copy.deepcopy(state))
                raise ValueError("completed response requires text, including empty text")
            record["status"] = attempt["status"] = status
            if isinstance(response.get("text"), str):
                record["result"] = {
                    "scope": SCOPE,
                    "custom_id": request["custom_id"],
                    "text": response["text"],
                    "model": response["model"],
                    "response_id": response_id,
                    "finish_reason": response.get("finish_reason"),
                    "latency_s": response.get("latency_s"),
                }
            checkpoint(copy.deepcopy(state))
    return state


def fixture_shards(plan, state, *, problems_per_shard=250):
    if type(problems_per_shard) is not int or problems_per_shard < 1:
        raise ValueError("positive shard size required")
    if state["plan_sha256"] != plan["plan_sha256"] or state["scope"] != SCOPE:
        raise ValueError("shard plan binding differs")
    if any(
        r["status"] in {"new", "submitted", "retryable", "ambiguous", "incident"}
        for r in state["records"].values()
    ):
        raise ValueError("unfinished or unreconciled shard")
    ids = list(dict.fromkeys(r["problem_id"] for r in plan["requests"]))
    shards = []
    for start in range(0, len(ids), problems_per_shard):
        keep = set(ids[start : start + problems_per_shard])
        shards.append(
            {
                "scope": SCOPE,
                "plan_sha256": plan["plan_sha256"],
                "rows": [
                    {
                        "problem_id": request["problem_id"],
                        "candidate": request["candidate"],
                        "custom_id": request["custom_id"],
                        **copy.deepcopy(state["records"][request["custom_id"]]),
                    }
                    for request in plan["requests"]
                    if request["problem_id"] in keep
                ],
            }
        )
    return shards


def save_fixture(path, value):
    path = Path(path)
    if value.get("scope") != SCOPE or not path.name.startswith("synthetic-"):
        raise ValueError("fixture persistence requires explicit synthetic scope and filename")
    envelope = {"scope": SCOPE, "payload_sha256": digest(value), "payload": value}
    atomic_write_text(path, json.dumps(envelope, sort_keys=True, indent=2) + "\n")


def load_fixture(path):
    path = Path(path)
    if not path.name.startswith("synthetic-") or path.is_symlink():
        raise ValueError("explicit nonsymlinked fixture checkpoint required")
    value = json.loads(path.read_text())
    if (
        value.get("scope") != SCOPE
        or value["payload"].get("scope") != SCOPE
        or digest(value["payload"]) != value["payload_sha256"]
    ):
        raise ValueError("not a valid hash-bound synthetic preparation checkpoint")
    return value["payload"]


def fixture_report(plan, state, score_fn, student_count_fn):
    """Score saved fake generations locally; gold is in the scoring closure only."""
    fixture_shards(plan, state)
    per_problem, lengths, texts = {}, [], []
    correct = []
    for request in plan["requests"]:
        record = state["records"][request["custom_id"]]
        result = record["result"]
        passed = (
            score_fn(request["problem_id"], result["text"])
            if result is not None and record["status"] == "completed"
            else False
        )
        if type(passed) is not bool:
            raise ValueError("scoring callback must return actual Boolean correctness")
        per_problem.setdefault(request["problem_id"], []).append(passed)
        correct.append(passed)
        if result is not None:
            count = student_count_fn(result["text"])
            if type(count) is not int or count < 0:
                raise ValueError("actual student token count must be a nonnegative integer")
            lengths.append(count)
            texts.append(result["text"])
    if not correct:
        raise ValueError("empty fixture report")
    ordered = sorted(lengths)
    return {
        "scope": SCOPE,
        "requests": len(correct),
        "correct": sum(correct),
        "ordered_pass_at_k": {
            str(k): sum(any(v[:k]) for v in per_problem.values()) / len(per_problem)
            for k in range(1, min(map(len, per_problem.values())) + 1)
        },
        "status_counts": dict(Counter(r["status"] for r in state["records"].values())),
        "student_mean_tokens": sum(lengths) / len(lengths) if lengths else None,
        "student_p90_tokens": ordered[max(0, (9 * len(ordered) + 9) // 10 - 1)]
        if ordered
        else None,
        "duplicate_outputs": len(texts) - len(set(texts)),
        "quality_review_pending": True,
        "failed_requests": sum(r["status"] != "completed" for r in state["records"].values()),
        "retry_attempts": sum(max(0, len(r["attempts"]) - 1) for r in state["records"].values()),
        "truncated_outputs": sum(
            r["result"] is not None and r["result"].get("finish_reason") == "length"
            for r in state["records"].values()
        ),
        "actual_mock_usage": {
            name: sum(
                a.get("usage", {}).get(name, 0)
                for r in state["records"].values()
                for a in r["attempts"]
            )
            for name in ("input_tokens", "output_tokens")
        },
        "actual_mock_cost_microusd": state["spent_microusd"],
        "unresolved_liability_microusd": state["reserved_microusd"],
        "provider_gpu_hours": None,
        "provider_gpu_memory": None,
        "not_live_teacher_quality": True,
    }


def require_production_ready(root, *, parent="T3.5", full=False, runner=None):
    allowed = {"T3.3", "T3.5", "T3.6", "T3.7", "T3.9", "T3.10", "T3.11", "T3.12", "T3.13"}
    if parent not in allowed or type(full) is not bool:
        raise ValueError("original production task/stage required")
    arguments = [parent] + (["--finish"] if full else [])
    result = (runner or subprocess.run)(
        [sys.executable, str(Path(root) / "scripts/coord/check_ready.py"), *arguments],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode:
        raise PermissionError((result.stdout + result.stderr).strip())
    # Even READY is not a spend/data-transfer authorization. T3.14 has no live
    # adapter or production data-loader route, so there is no permissive flag.
    raise PermissionError(
        "CPU preparation only: accepted integrations and explicit stage envelope pending"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("pilot", "full"), required=True)
    args = parser.parse_args()
    require_production_ready(Path(__file__).resolve().parents[3], full=args.stage == "full")


if __name__ == "__main__":
    main()
