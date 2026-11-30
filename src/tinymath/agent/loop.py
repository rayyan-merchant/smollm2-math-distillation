"""Bounded D12 orchestration with deterministic fixtures and guarded live backends."""

import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from tinymath.agent.calculator import MAX_TEXT_LENGTH
from tinymath.agent.verifier import CHECKS, DEFAULT_CHECKS, VerifierResult, verify
from tinymath.eval.scorer import _numeric_value, extract_answer, normalize_answer


def fingerprint(value) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Config:
    temperature: float = .5
    fallback: str = "majority"
    enabled: frozenset[str] = DEFAULT_CHECKS
    seed: int = 0
    max_candidates: int = 5
    max_new_tokens: int = 512
    answer_format: str = "legacy-v1"

    def __post_init__(self):
        if (type(self.temperature) not in (int, float) or self.temperature not in (.5, .7)
                or self.fallback not in {"majority", "greedy"}
                or not isinstance(self.enabled, frozenset) or not DEFAULT_CHECKS <= self.enabled
                or not self.enabled <= CHECKS or type(self.seed) is not int or self.seed < 0
                or type(self.max_candidates) is not int or self.max_candidates != 5
                or type(self.max_new_tokens) is not int or self.max_new_tokens != 512
                or self.answer_format != "legacy-v1"):
            raise ValueError("D12 settings / explicit legacy-v1 extraction policy required")

    def manifest(self):
        return {**asdict(self), "enabled": sorted(self.enabled)}


@dataclass(frozen=True)
class Candidate:
    text: str
    finish_reason: str
    n_tokens: int

    def __post_init__(self):
        if (not isinstance(self.text, str) or len(self.text) > MAX_TEXT_LENGTH
                or self.finish_reason not in {"stop", "length"}
                or type(self.n_tokens) is not int or not 1 <= self.n_tokens <= 512):
            raise ValueError("bounded text, stop/length and actual token count required")


@dataclass
class ScriptedGenerator:
    """Data-only fixture backend. No injected function, model, filesystem or transport."""

    streams: dict[str, tuple[Candidate, ...]]
    calls: list[dict] = field(default_factory=list, init=False)

    def __post_init__(self):
        if type(self.streams) is not dict or any(
            type(q) is not str or type(stream) is not tuple or not 1 <= len(stream) <= 5
            or any(type(candidate) is not Candidate for candidate in stream)
            for q, stream in self.streams.items()
        ):
            raise ValueError("fixture backend accepts bounded, data-only candidate streams")
        self.streams = dict(self.streams)

    def __call__(self, questions, params):
        self.calls.append({"questions": list(questions), "params": dict(params)})
        return [self.streams[q][params["candidate_index"]] for q in questions]


@dataclass(frozen=True)
class SolveResult:
    answer: str | None
    n_candidates: int
    checks: dict
    trace: tuple[dict, ...]
    total_tokens: int
    method: str


class GenerationFailure(RuntimeError):
    """No automatic retry; retain known earlier traces and failed batch identity."""

    def __init__(self, message, traces, attempted_indices):
        super().__init__(message)
        self.partial_traces = tuple(tuple(t) for t in traces)
        self.attempted_indices = tuple(attempted_indices)


_BACKEND_TOKEN = object()


@dataclass(frozen=True)
class _PreparedBackend:
    generate: Any
    policy_sha256: str
    questions_sha256: str
    mode: str
    token: object
    claimed: bool = field(default=False, init=False)

    def __call__(self, questions, params):
        return self.generate(questions, params)


def _validate_backend(backend, cfg, questions, mode):
    if type(backend) is ScriptedGenerator:
        return
    if (type(backend) is not _PreparedBackend or backend.token is not _BACKEND_TOKEN
            or backend.policy_sha256 != fingerprint(cfg.manifest())
            or backend.questions_sha256 != fingerprint(questions) or backend.mode != mode
            or backend.claimed):
        raise PermissionError("live generators require the official production preparation entry")
    # A stage-prepared backend permits one solve only; repeated calls cannot
    # reuse the same authorization to multiply the candidate/token envelope.
    object.__setattr__(backend, "claimed", True)


def _questions(questions):
    questions = list(questions)
    if not questions or any(not isinstance(q, str) or not q.strip()
                            or len(q) > MAX_TEXT_LENGTH for q in questions):
        raise ValueError("nonempty bounded question texts required")
    return questions


def _answer_key(answer):
    return _numeric_value(normalize_answer(answer)) if answer is not None else None


def majority_answer(answers):
    """Numeric-equivalent votes; ties always return the greedy answer, even None."""
    answers = list(answers)
    if not answers:
        raise ValueError("candidate answers required")
    values = [_answer_key(answer) for answer in answers]
    counts = Counter(value for value in values if value is not None)
    if not counts:
        return None
    winners = [value for value, count in counts.items() if count == max(counts.values())]
    chosen = winners[0] if len(winners) == 1 else values[0]
    return str(chosen) if chosen is not None else None


def _trace(candidate, index, batch_position, batch_size, checked: VerifierResult):
    return {"candidate_index": index, "text": candidate.text,
            "finish_reason": candidate.finish_reason, "n_tokens": candidate.n_tokens,
            "answer": checked.final_answer, "passed": checked.passed,
            "checks": {k: asdict(v) for k, v in checked.checks.items()},
            "batch_position": batch_position, "batch_size": batch_size}


def _result(trace, cfg, mode):
    if mode == "v6" and trace[-1]["passed"]:
        answer, method = trace[-1]["answer"], "verified"
    elif mode == "v6" and cfg.fallback == "greedy":
        answer, method = trace[0]["answer"], "greedy_fallback"
    else:
        answer = majority_answer(item["answer"] for item in trace)
        method = "majority_vote@5" if mode == "majority" else "majority_fallback"
    return SolveResult(answer, len(trace), trace[-1]["checks"], tuple(trace),
                       sum(item["n_tokens"] for item in trace), method)


def _run(questions, backend, cfg, mode):
    questions = _questions(questions)
    if not isinstance(cfg, Config):
        raise TypeError("validated Config required")
    _validate_backend(backend, cfg, questions, mode)
    traces = [[] for _ in questions]
    unresolved = list(range(len(questions)))
    for index in range(5):
        active = unresolved if mode == "v6" else list(range(len(questions)))
        if not active:
            break
        params = {"candidate_index": index, "temperature": 0.0 if index == 0 else cfg.temperature,
                  "top_p": 1.0 if index == 0 else .95, "max_new_tokens": 512,
                  "seed": cfg.seed, "stop": "eos",
                  "seeds": [int(fingerprint([cfg.seed, questions[i], index])[:16], 16)
                            % (2**63 - 1) for i in active]}
        try:
            generated = list(backend([questions[i] for i in active], params))
            if len(generated) != len(active) or any(type(v) is not Candidate for v in generated):
                raise ValueError("generator must return one Candidate per unresolved question")
        except Exception as error:
            raise GenerationFailure("generation failed: " + type(error).__name__, traces,
                                    active) from error
        next_unresolved = []
        for position, (item, candidate) in enumerate(zip(active, generated)):
            if mode == "majority":
                extraction = extract_answer(candidate.text)
                answer = extraction.answer
                checked = VerifierResult(
                    False, {}, answer if _answer_key(answer) is not None else None,
                )
            else:
                checked = verify(questions[item], candidate.text, enabled=cfg.enabled,
                                 finish_reason=candidate.finish_reason,
                                 answer_format=cfg.answer_format)
            traces[item].append(_trace(candidate, index, position, len(active), checked))
            if not checked.passed:
                next_unresolved.append(item)
        unresolved = next_unresolved
    return [_result(trace, cfg, mode) for trace in traces]


def solve_batch(questions, generate_fn, cfg):
    """Greedy first; batch only failures; stop each question at its first pass."""
    return _run(questions, generate_fn, cfg, "v6")


def majority_vote_batch(questions, generate_fn, cfg):
    """Tool-free decision over one greedy plus four sampled candidates each.

    Verifier traces are diagnostics only; they do not determine early stopping
    or the vote. Physical candidate/token accounting includes all five outputs.
    """
    return _run(questions, generate_fn, cfg, "majority")


def compare_saved_candidates(questions, streams, cfg, *, reuse_declared=False):
    """Predeclared shared-stream comparison; no generation or rescore reference.

    Physical compute is five saved candidates per question. V6 prefix accounting
    is algorithmic consumption, not a claim that those were the only GPU tokens.
    Actual stream generation/batching provenance must be retained by the caller.
    """
    if reuse_declared is not True:
        raise PermissionError("shared-stream reuse must be predeclared")
    questions = _questions(questions)
    if len(streams) != len(questions) or any(len(stream) != 5 for stream in streams):
        raise ValueError("five saved candidates aligned to every question required")
    compared = []
    for question, stream in zip(questions, streams):
        if any(type(c) is not Candidate for c in stream):
            raise ValueError("saved Candidate records required")
        trace = [_trace(c, i, 0, 1, verify(question, c.text, enabled=cfg.enabled,
                                          finish_reason=c.finish_reason))
                 for i, c in enumerate(stream)]
        stop = next((i + 1 for i, row in enumerate(trace) if row["passed"]), 5)
        compared.append({"greedy_answer": trace[0]["answer"],
                         "v6": _result(trace[:stop], cfg, "v6"),
                         "majority": _result(trace, cfg, "majority"),
                         "physical_n_candidates": 5,
                         "physical_generated_tokens": sum(c.n_tokens for c in stream),
                         "v6_counts_are_algorithmic_prefix_only": True})
    return compared
