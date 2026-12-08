"""Standard Responses HTTP adapter and bounded durable stage scheduler.

No live acceptance is implied. The caller supplies a reviewed question-only
manifest, measured input bounds, current conservative price evidence and an
exact human LAUNCH record. Existing T3.5 readiness remains mandatory on every
call. submit_standard retains the serial adapter; run_standard composes bounded
HTTP concurrency, optional measured input counts and frozen prior-success reuse.
Accepted rendering and private candidate export live in teacher.production.

HTTP schema reference: https://developers.openai.com/api/reference/resources/
responses/methods/create . Provider rates are enforced by the provider.
"""

import copy
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from decimal import ROUND_CEILING, Decimal, InvalidOperation
from pathlib import Path

from tinymath.utils.config import lead_allowed, stage_leads_valid
from tinymath.teacher.preparation import SETTINGS, AmbiguousSubmission, digest, redact_error
from tinymath.utils.io import atomic_write_text

ENDPOINT = "https://api.openai.com/v1/responses"
MAX_RESPONSE_BYTES = 10_000_000
COUNT_ENDPOINT = ENDPOINT + "/input_tokens"


class ConfirmedNotSubmitted(Exception):
    """Local DNS resolution failed before an HTTP connection could be opened."""


def candidate_id(row):
    """Stable across stages and token liability ceilings; bound separately by manifest."""
    return digest({k: row[k] for k in ("problem_id", "candidate", "body")})


def _positive(value):
    return type(value) is int and value > 0


def _price(value):
    if not isinstance(value, str):
        raise ValueError("prices must be explicit decimal strings, USD per million tokens")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("invalid decimal price") from error
    if not result.is_finite() or result < 0:
        raise ValueError("finite nonnegative price required")
    return result


def _provider_headers(headers):
    """Keep request IDs, provider rate-limit telemetry, and retry timing in receipts."""
    return {key.lower(): value for key, value in headers.items()
            if key.lower() in {"x-request-id", "retry-after"}
            or key.lower().startswith("x-ratelimit-")}


def usage_cost(usage, prices):
    """Ceil actual usage to integer micro-USD; cached input charged separately."""
    if set(prices) != {"input", "cached_input", "output"}:
        raise ValueError("approved input/cached/output prices required")
    rates = {k: _price(v) for k, v in prices.items()}
    if rates["cached_input"] > rates["input"]:
        raise ValueError("cached rate exceeds conservative input reservation")
    if not isinstance(usage, dict) or any(
        type(usage.get(k)) is not int or usage[k] < 0
        for k in ("input_tokens", "output_tokens")
    ):
        raise ValueError("actual integer provider usage required")
    cached = usage.get("input_tokens_details", {}).get("cached_tokens", 0)
    if type(cached) is not int or not 0 <= cached <= usage["input_tokens"]:
        raise ValueError("invalid actual cached-token usage")
    cost = ((usage["input_tokens"] - cached) * rates["input"]
            + cached * rates["cached_input"] + usage["output_tokens"] * rates["output"])
    return int(cost.to_integral_value(rounding=ROUND_CEILING))


def require_ready(root, stage, runner=None, authorization_path=None,
                  envelope_path=None, manifest_path=None):
    """Use the official identity/freshness-aware CLI; never skip fetching."""
    root = Path(root)
    lead = os.environ.get("TINYMATH_LEAD")
    if lead is None and (root / ".lead").is_file():
        lead = (root / ".lead").read_text().strip()
    if not lead_allowed(root, lead, "rayyan") or os.environ.get("TINYMATH_SKIP_FETCH"):
        raise PermissionError("actual Rayyan identity and normal freshness required")
    if stage not in {"pilot", "full"}:
        raise PermissionError("explicit pilot/full stage required")
    command = [sys.executable, str(root / "scripts/coord/check_ready.py"), "T3.5"]
    if stage == "full":
        command.append("--finish")
        if authorization_path is not None:
            command.extend(["--project-lead-authorization", str(authorization_path)])
            command.extend(["--launch-envelope", str(envelope_path),
                            "--launch-manifest", str(manifest_path)])
    result = (runner or subprocess.run)(command, cwd=root, capture_output=True,
                                       text=True, timeout=120, check=False)
    if result.returncode:
        raise PermissionError((result.stdout + result.stderr).strip())


def _validate(root, manifest, envelope, authorization, now, git_fn):
    if (envelope.get("task") != "T3.5" or envelope.get("stage") not in {"pilot", "full"}
            or envelope.get("manifest_sha256") != digest(manifest)
            or envelope.get("settings_sha256") != digest(SETTINGS)
            or envelope.get("transfer_authorized") is not True):
        raise PermissionError("exact task/stage/settings/manifest/data-transfer LAUNCH required")
    integers = ("expires_at", "max_requests", "max_attempts_per_request", "max_concurrency",
                "timeout_seconds", "stage_cap_microusd")
    if any(not _positive(envelope.get(k)) for k in integers):
        raise PermissionError("positive request/stage/expiry bounds required")
    if (now >= envelope["expires_at"] or envelope["max_concurrency"] > 4
            or envelope["max_attempts_per_request"] != 1):
        raise PermissionError("expired stage or unsupported concurrency/attempt ceiling")
    if not isinstance(envelope.get("price_reference"), str) or not envelope["price_reference"].strip():
        raise PermissionError("current conservative price reference required")
    if envelope.get("stage") == "full" and envelope.get("count_policy") is not None:
        reuse_policy = envelope.get("reuse_policy")
        if (not isinstance(reuse_policy, dict)
                or set(reuse_policy) != {"successful_candidates", "completed_count_receipts"}
                or not _positive(reuse_policy.get("successful_candidates"))
                or not _positive(reuse_policy.get("completed_count_receipts"))):
            raise PermissionError("full generation requires explicit exact pilot-reuse counts")
    if not re.fullmatch(r"[a-f0-9]{40}", envelope.get("source_commit", "")):
        raise PermissionError("exact adopted source required")
    git_fn = git_fn or (lambda *args: subprocess.check_output(
        ["git", *args], cwd=root, text=True).strip())
    if (git_fn("status", "--porcelain")
            or git_fn("rev-parse", "HEAD") != envelope["source_commit"]
            or git_fn("rev-parse", "origin/main") != envelope["source_commit"]):
        raise PermissionError("clean current adopted source required")
    subject = digest(envelope)
    if (authorization.get("stage") != "LAUNCH"
            or authorization.get("request_sha256") != subject):
        raise PermissionError("separate exact LAUNCH authorization required")
    scope = authorization.get("project_lead_override")
    records = authorization.get("human_authorizations", {})
    if scope is not None:
        if (scope != {
                "principal": "rayyan",
                "basis": "project_lead_directive",
                "task": "T3.5",
                "stage": "full",
                "waived_requirements": ["manual_rpm", "manual_tpm",
                    "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
            } or set(records) != {"rayyan"}
                or authorization.get("readiness_waivers") != ["BL-0022"]
                or authorization.get("source_commit") != envelope.get("source_commit")):
            raise PermissionError("invalid or out-of-scope single-run project-lead override")
        lead_record = records["rayyan"]
        if lead_record.get("record_sha256") != digest({
                k: v for k, v in lead_record.items() if k != "record_sha256"}):
            raise PermissionError("project-lead authorization record hash mismatch")
    elif not stage_leads_valid(root, records):
        raise PermissionError("valid lead LAUNCH record required")
    for human, record in records.items():
        if (record.get("human") != human or record.get("stage") != "LAUNCH"
                or record.get("subject_sha256") != subject or not record.get("reference")
                or not re.fullmatch(r"[a-f0-9]{64}", record.get("record_sha256", ""))):
            raise PermissionError("missing or mismatched human authorization provenance")
    if (set(manifest) != {"split", "renderer_sha256", "requests"}
            or manifest["split"] != "gsm8k_train"
            or not re.fullmatch(r"[a-f0-9]{64}", manifest["renderer_sha256"])
            or not manifest["requests"]
            or len(manifest["requests"]) > envelope["max_requests"]):
        raise ValueError("nonempty bounded train-only renderer-bound manifest required")
    ids, positions = set(), set()
    for row in manifest["requests"]:
        if (set(row) != {"problem_id", "candidate", "input_tokens_bound", "body", "logical_id"}
                or not isinstance(row["problem_id"], str) or not row["problem_id"]
                or type(row["candidate"]) is not int or not 0 <= row["candidate"] < 4
                or not _positive(row["input_tokens_bound"])
                or row["logical_id"] not in {candidate_id(row), digest(
                    {k: v for k, v in row.items() if k != "logical_id"})}
                or row["logical_id"] in ids
                or (row["problem_id"], row["candidate"]) in positions):
            raise ValueError("unique hash-bound logical candidate/request required")
        body = row["body"]
        if (set(body) != set(SETTINGS) | {"input"}
                or any(body.get(k) != v for k, v in SETTINGS.items())
                or not isinstance(body["input"], list) or not body["input"]
                or any(set(m) != {"role", "content"} or m["role"] not in {"system", "user"}
                       or not isinstance(m["content"], str) or not m["content"].strip()
                       or "<|" in m["content"] for m in body["input"])):
            raise ValueError("exact D11 API messages required; no gold fields or serialized chat")
        usage_cost({"input_tokens": row["input_tokens_bound"],
                    "output_tokens": SETTINGS["max_output_tokens"]}, envelope["prices"])
        ids.add(row["logical_id"])
        positions.add((row["problem_id"], row["candidate"]))


@contextmanager
def _locked(path):
    """One process per stage ledger. Stale locks need manual reconciliation."""
    lock = path.with_name(path.name + ".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise PermissionError("stage ledger is active or requires crash reconciliation") from error
    try:
        os.close(descriptor)
        yield
    finally:
        lock.unlink()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


def _open(request, *, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _save(path, state):
    atomic_write_text(path, json.dumps(state, sort_keys=True, allow_nan=False) + "\n")


def _parse(raw, logical_id, headers, reservation, envelope, input_bound):
    usage = raw.get("usage")
    cost = usage_cost(usage, envelope["prices"])
    if (not isinstance(raw.get("id"), str) or not raw["id"]
            or raw.get("model") != SETTINGS["model"]
            or raw.get("status") not in {"completed", "incomplete", "failed"}
            or usage["input_tokens"] > input_bound
            or usage["output_tokens"] > SETTINGS["max_output_tokens"] or cost > reservation):
        raise ValueError("provider identity/status/usage/reservation drift")
    texts, refused = [], False
    for item in raw.get("output", []):
        if item.get("type") != "message":
            continue
        if item.get("role") != "assistant":
            raise ValueError("unexpected output message role")
        for part in item.get("content", []):
            if part.get("type") == "output_text":
                if not isinstance(part.get("text"), str):
                    raise ValueError("invalid output text")
                texts.append(part["text"])
            elif part.get("type") == "refusal":
                refused = True
    status = "refused" if refused else raw["status"]
    return {"logical_id": logical_id, "response_id": raw["id"], "status": status,
            "text": "".join(texts), "usage": usage, "cost_microusd": cost,
            "headers": headers, "raw_response": raw}


def submit_standard(root, manifest, logical_id, envelope, authorization, ledger_path, *,
                    runner=None, git_fn=None, key_reader=None, opener=None, clock=None,
                    authorization_path=None, envelope_path=None, manifest_path=None):
    """Submit one manifest request once; durable unknown outcomes never resubmit.

    Test seams inject only OS/HTTP dependencies; there is no fixture-mode flag.
    The adapter is serial and records one durable ledger for the authorized stage.
    Explicitly rejected/failed requests also require a new reviewed reconciliation
    path; max_attempts_per_request is a ceiling, never an automatic retry count.
    """
    require_ready(root, envelope.get("stage"), runner, authorization_path,
                  envelope_path, manifest_path)
    if envelope.get("count_policy") is not None or envelope.get("reuse_source") is not None:
        raise PermissionError("count/reuse envelopes require the composed stage scheduler")
    clock = clock or time.time
    now = clock()
    _validate(root, manifest, envelope, authorization, now, git_fn)
    requests = {row["logical_id"]: row for row in manifest["requests"]}
    if logical_id not in requests:
        raise PermissionError("request outside approved manifest")
    row = requests[logical_id]
    path = Path(ledger_path)
    relative = Path(envelope.get("ledger_relative_path", ""))
    expected_path = (Path(root) / relative).resolve()
    if (not relative.parts or relative.is_absolute() or ".." in relative.parts
            or path.is_symlink() or path.resolve() != expected_path
            or not expected_path.is_relative_to(Path(root).resolve())):
        raise PermissionError("exact approved local ledger path required")
    with _locked(path):
        binding = digest({"envelope": envelope, "authorization": authorization})
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "binding_sha256": binding, "records": {}, "spent_microusd": 0,
            "reserved_microusd": 0}
        if state.get("binding_sha256") != binding:
            raise PermissionError("ledger authorization/source/manifest changed")
        records = state["records"]
        if (not set(records) <= set(requests)
                or state["spent_microusd"] != sum(
                    r.get("cost_microusd", 0) for r in records.values())
                or state["reserved_microusd"] != sum(
                    r.get("liability_microusd", r["reservation_microusd"]) for r in records.values()
                    if r["status"] in {"ambiguous", "incident"})):
            raise PermissionError("ledger accounting/inventory does not reconcile")
        if any(r["status"] in {"ambiguous", "incident"} for r in records.values()):
            raise AmbiguousSubmission("stage has unresolved submission/cost liability")
        if logical_id in records:
            return copy.deepcopy(records[logical_id])
        reservation = usage_cost(
            {"input_tokens": row["input_tokens_bound"],
             "output_tokens": SETTINGS["max_output_tokens"]}, envelope["prices"])
        if (len(records) >= envelope["max_requests"] or state["spent_microusd"] + reservation
                > envelope["stage_cap_microusd"]):
            raise PermissionError("request/stage reservation cap exceeded")
        token_bound = row["input_tokens_bound"] + SETTINGS["max_output_tokens"]
        key = (key_reader or (lambda: os.environ["OPENAI_API_KEY"]))()
        if not isinstance(key, str) or not key.strip() or "\n" in key or "\r" in key:
            raise PermissionError("valid external API key required")
        body = copy.deepcopy(row["body"])
        body["metadata"] = {"logical_id": logical_id, "attempt": "1",
                            "stage_sha256": digest(envelope)}
        request = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + key,
                                                  "Content-Type": "application/json"},
                                         method="POST")
        record = {"logical_id": logical_id, "status": "ambiguous", "attempt": 1,
                  "submitted_at": now, "rate_tokens_reserved": token_bound,
                  "reservation_microusd": reservation, "request_body": body}
        records[logical_id] = record
        state["reserved_microusd"] += reservation
        _save(path, state)  # Durable intent BEFORE POST. No catch path can resubmit it.
        try:
            with (opener or _open)(request, timeout=envelope["timeout_seconds"]) as response:
                headers = _provider_headers(response.headers)
                record["headers"] = headers
                record["http_status"] = response.status
                raw_bytes = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw_bytes) > MAX_RESPONSE_BYTES:
                    raise ValueError("response exceeds bounded artifact size")
                raw = json.loads(raw_bytes)
                record["raw_response"] = raw
                _save(path, state)  # Preserve raw evidence even if parsing fails.
                parsed = _parse(raw, logical_id, headers, reservation, envelope,
                                row["input_tokens_bound"])
        except Exception as error:
            # HTTP errors can still have ambiguous billing/outcome: do not retry.
            record["error"] = redact_error(str(error)).replace(key, "[REDACTED]")
            if isinstance(record.get("raw_response"), dict):
                try:
                    cost = usage_cost(record["raw_response"].get("usage"), envelope["prices"])
                except (ValueError, TypeError, AttributeError):
                    pass  # Missing usage retains the entire reservation.
                else:
                    record.update(status="incident", cost_microusd=cost, liability_microusd=0)
                    state["spent_microusd"] += cost
                    state["reserved_microusd"] -= reservation
            if isinstance(error, urllib.error.HTTPError):
                record["http_status"] = error.code
                record["headers"] = _provider_headers(error.headers)
                record["raw_error"] = redact_error(
                    error.read(MAX_RESPONSE_BYTES).decode("utf-8", errors="replace")
                ).replace(key, "[REDACTED]")
            _save(path, state)
            raise AmbiguousSubmission(
                "submission outcome requires explicit reconciliation") from error
        record.update(parsed)
        state["reserved_microusd"] -= reservation
        state["spent_microusd"] += parsed["cost_microusd"]
        _save(path, state)
        return copy.deepcopy(record)


def _validate_recovery_authorization(recovery, manifest, envelope):
    """Validate Rayyan's one-slot recovery decision, without inventing a signature."""
    if not isinstance(recovery, dict) or set(recovery) != {"plan", "human_authorization"}:
        raise PermissionError("exact one-slot recovery authorization required")
    plan = recovery["plan"]
    human = recovery["human_authorization"]
    if not isinstance(human, dict):
        raise PermissionError("recovery human authorization is missing")
    required = {
        "task", "stage", "source_commit", "manifest_sha256", "envelope_sha256",
        "logical_id", "original_intent_sha256", "recovery_attempt_id",
        "replacement_attempt_number", "max_replacements", "unresolved_reservation_microusd",
        "possible_duplicate_spend_cap_microusd", "disposition",
    }
    if not isinstance(plan, dict) or set(plan) != required:
        raise PermissionError("recovery authorization schema differs")
    unsigned = {k: v for k, v in human.items() if k != "record_sha256"}
    rows = {row["logical_id"] for row in manifest["requests"]}
    if (plan.get("task") != "T3.5" or plan.get("stage") != "full"
            or plan.get("source_commit") != envelope.get("source_commit")
            or plan.get("manifest_sha256") != digest(manifest)
            or plan.get("envelope_sha256") != digest(envelope)
            or plan.get("logical_id") not in rows
            or not re.fullmatch(r"[a-f0-9]{64}", plan.get("original_intent_sha256", ""))
            or not re.fullmatch(r"T35-FULL-RECOVERY-[A-Z0-9-]{6,40}",
                                plan.get("recovery_attempt_id", ""))
            or type(plan.get("replacement_attempt_number")) is not int
            or plan["replacement_attempt_number"] != 2
            or type(plan.get("max_replacements")) is not int
            or plan["max_replacements"] != 1
            or type(plan.get("unresolved_reservation_microusd")) is not int
            or plan["unresolved_reservation_microusd"] <= 0
            or plan.get("possible_duplicate_spend_cap_microusd")
                != plan.get("unresolved_reservation_microusd")
            or plan.get("disposition") != "unresolved_possible_processing"
            or not isinstance(human, dict)
            or human.get("human") != "rayyan"
            or human.get("basis") != "direct_project_lead_instruction"
            or human.get("reference") != "User authorization to implement a documented recovery and resume T3.5."
            or human.get("subject_sha256") != digest(plan)
            or human.get("record_sha256") != digest(unsigned)):
        raise PermissionError("recovery authorization binding or project-lead record is invalid")
    return plan


def _confirmed_preconnect_failure(record, row, envelope, recovery_id=None):
    """Recognize only local DNS/connect failure before any provider HTTP evidence."""
    error = record.get("error")
    metadata = record.get("request_body", {}).get("metadata", {})
    if (not isinstance(metadata, dict)
            or not re.fullmatch(r"[a-f0-9]{64}", metadata.get("stage_sha256", ""))
            or metadata.get("logical_id") != row["logical_id"]
            or metadata.get("attempt") != str(record.get("attempt"))
            or (recovery_id is not None and metadata.get("attempt_id") != recovery_id)
            or (recovery_id is None and "attempt_id" in metadata)):
        return False
    expected_body = copy.deepcopy(row["body"])
    expected_body["metadata"] = copy.deepcopy(metadata)
    dns_failure = (isinstance(error, str) and re.fullmatch(
        r"<urlopen error \[Errno \d+\] getaddrinfo failed>", error))
    connect_unreachable = (isinstance(error, str) and re.fullmatch(
        r"<urlopen error \[WinError 10065\] A socket operation was attempted to an unreachable host>",
        error))
    return (record.get("status") == "ambiguous"
            and (dns_failure or connect_unreachable)
            and record.get("http_status") is None
            and record.get("response_id") is None
            and record.get("raw_response") is None
            and record.get("headers") in (None, {})
            and record.get("request_body") == expected_body)


def _preconnect_error(error):
    return (isinstance(error, urllib.error.URLError)
            and (isinstance(error.reason, socket.gaierror)
                 or getattr(error.reason, "winerror", None) == 10065))


def run_standard(root, manifest, envelope, authorization, ledger_path, *,
                 runner=None, git_fn=None, key_reader=None, opener=None, clock=None, prior=None,
                 authorization_path=None, envelope_path=None, manifest_path=None,
                 recovery_authorization=None):
    """Bounded standard HTTP scheduler with one durable stage lease.

    One scheduler owns the ledger across the entire run. Transactions reserve
    money/rate liability before dispatch; HTTP overlaps outside the transaction.
    Crashes leave ambiguous intents and require human reconciliation, not retry.
    """
    clock = clock or time.time
    require_ready(root, envelope.get("stage"), runner, authorization_path,
                  envelope_path, manifest_path)
    _validate(root, manifest, envelope, authorization, clock(), git_fn)
    path = Path(ledger_path)
    relative = Path(envelope.get("ledger_relative_path", ""))
    if (not relative.parts or relative.is_absolute() or ".." in relative.parts
            or path.is_symlink() or path.resolve() != (Path(root) / relative).resolve()
            or not path.resolve().is_relative_to(Path(root).resolve())):
        raise PermissionError("exact approved local ledger path required")
    if envelope.get("stage") == "full" and (prior is None or not envelope.get("reuse_source")):
        raise PermissionError("full stage requires frozen pilot receipts for overlap reuse")
    count_policy = envelope.get("count_policy")
    if count_policy is not None:
        _validate_count_policy(manifest, envelope)
    binding = digest({"envelope": envelope, "authorization": authorization})
    mutex = threading.Lock()
    stopped = threading.Event()
    with _locked(path):
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "binding_sha256": binding, "records": {}, "spent_microusd": 0,
            "reserved_microusd": 0}
        records = state["records"]
        counts = state.setdefault("counts", {})
        expected = {r["logical_id"] for r in manifest["requests"]}
        unresolved = state.setdefault("unresolved_submissions", {})
        recovery_attempts = state.setdefault("recovery_attempts", {})
        current_liability = sum(
            r.get("liability_microusd", r.get("reservation_microusd", 0))
            for r in records.values() if r.get("status") in {"ambiguous", "incident"})
        preserved_liability = sum(
            item.get("reserved_liability_microusd", 0)
            for item in unresolved.values()
            if item.get("disposition") == "unresolved_possible_processing")
        if (state.get("binding_sha256") != binding or not set(records) <= expected
                or state["spent_microusd"] != sum(r.get("cost_microusd", 0)
                                                  for r in [*records.values(), *counts.values()])
                or state["reserved_microusd"] != current_liability + preserved_liability):
            raise PermissionError("ledger binding/accounting or unresolved liability")
        recovery_plan = (_validate_recovery_authorization(
            recovery_authorization, manifest, envelope)
            if recovery_authorization is not None else None)
        ambiguous = {logical_id: record for logical_id, record in records.items()
                     if record.get("status") in {"ambiguous", "incident"}}
        if recovery_plan is not None and ambiguous:
            rows_by_id = {row["logical_id"]: row for row in manifest["requests"]}
            retryable_dns = []
            for failed_id, failed in ambiguous.items():
                recovery_id = (recovery_plan["recovery_attempt_id"]
                               if failed_id == recovery_plan["logical_id"]
                               and failed.get("attempt") == 2 else None)
                if _confirmed_preconnect_failure(failed, rows_by_id[failed_id], envelope,
                                                 recovery_id=recovery_id):
                    retryable_dns.append((failed_id, failed, recovery_id))
            confirmed = state.setdefault("confirmed_not_submitted", [])
            for failed_id, failed, recovery_id in retryable_dns:
                evidence = {
                    "logical_id": failed_id,
                    "disposition": "not_submitted",
                    "intent": copy.deepcopy(failed),
                    "intent_sha256": digest(failed),
                    "evidence": {"kind": ("local_dns_resolution_failure"
                                             if "getaddrinfo failed" in failed["error"]
                                             else "local_connect_unreachable"),
                                 "error": failed["error"],
                                 "provider_http_exchange": False},
                }
                confirmed.append(evidence)
                state["reserved_microusd"] -= failed["reservation_microusd"]
                if recovery_id is not None:
                    event = recovery_attempts.get(recovery_id)
                    if event is None or event.get("status") != "ambiguous":
                        raise PermissionError("DNS evidence does not match the active authorized replacement")
                    event.setdefault("pre_submission_failures", []).append(evidence)
                    event["status"] = "authorized_not_submitted"
                    event.pop("replacement_submitted_at", None)
                del records[failed_id]
                _save(path, state)
            ambiguous = {logical_id: record for logical_id, record in records.items()
                         if record.get("status") in {"ambiguous", "incident"}}
        if recovery_plan is None:
            if ambiguous or unresolved or recovery_attempts or state["reserved_microusd"]:
                raise AmbiguousSubmission("prior unknown outcome requires explicit recovery authorization")
        else:
            logical_id = recovery_plan["logical_id"]
            if any(record.get("status") == "incident" for record in ambiguous.values()):
                raise AmbiguousSubmission("provider response incident requires explicit reconciliation")
            if recovery_attempts:
                event = recovery_attempts.get(recovery_plan["recovery_attempt_id"])
                saved = unresolved.get(logical_id)
                if (len(recovery_attempts) != 1 or event is None or saved is None
                        or saved.get("original_intent_sha256")
                            != recovery_plan["original_intent_sha256"]
                        or saved.get("reserved_liability_microusd")
                            != recovery_plan["unresolved_reservation_microusd"]):
                    raise PermissionError("recovery authorization differs from saved recovery history")
                if logical_id in ambiguous:
                    raise AmbiguousSubmission("replacement attempt has an unknown outcome; no second replacement")
                if event.get("status") not in {"authorized_not_submitted", "completed",
                                                  "incomplete", "failed", "refused"}:
                    raise AmbiguousSubmission("recovery attempt is unresolved; no automatic retry")
                if logical_id in records and records[logical_id].get("attempt_id") \
                        != recovery_plan["recovery_attempt_id"]:
                    raise PermissionError("candidate slot is occupied by a different attempt")
            else:
                original = ambiguous.get(logical_id)
                if (original is None
                        or digest(original) != recovery_plan["original_intent_sha256"]
                        or original.get("attempt") != 1
                        or original.get("reservation_microusd")
                            != recovery_plan["unresolved_reservation_microusd"]
                        or unresolved
                        or recovery_plan["recovery_attempt_id"] in recovery_attempts):
                    raise PermissionError("saved ambiguous intent differs from authorized recovery slot")
                unresolved[logical_id] = {
                    "logical_id": logical_id,
                    "disposition": "unresolved_possible_processing",
                    "possible_provider_processing": True,
                    "reserved_liability_microusd": original["reservation_microusd"],
                    "possible_duplicate_spend_cap_microusd": original["reservation_microusd"],
                    "original_intent_sha256": digest(original),
                    "intent": copy.deepcopy(original),
                }
                recovery_attempts[recovery_plan["recovery_attempt_id"]] = {
                    "attempt_id": recovery_plan["recovery_attempt_id"],
                    "logical_id": logical_id,
                    "attempt_number": 2,
                    "status": "authorized_not_submitted",
                    "original_intent_sha256": digest(original),
                    "possible_duplicate_provider_processing": True,
                    "possible_duplicate_spend_cap_microusd": original["reservation_microusd"],
                }
                del records[logical_id]
                _save(path, state)

        if any(r["status"] not in {"completed", "incomplete", "failed", "refused", "ambiguous"}
               for r in records.values()):
            raise AmbiguousSubmission("prior unknown outcome requires reconciliation")

        if any(r["status"] != "completed" for r in counts.values()):
            raise AmbiguousSubmission("prior token-count outcome requires reconciliation")
        if "count_receipts_sha256" in envelope:
            receipt_path = Path(root) / envelope["count_receipts_relative_path"]
            if (count_policy is None or count_policy["phase"] != "pilot"
                    or not receipt_path.resolve().is_relative_to(Path(root).resolve())
                    or receipt_path.is_symlink()):
                raise PermissionError("exact local pilot count receipts required")
            bundle = json.loads(receipt_path.read_bytes())
            if digest(bundle) != envelope["count_receipts_sha256"]:
                raise PermissionError("approved count receipt digest differs")
            imported_counts = {}
            for row in manifest["requests"]:
                identity = count_id(row)
                rec = bundle["records"][identity]
                raw = rec["raw_response"]
                n = rec["input_tokens"]
                if (rec["status"] != "completed" or rec["request_body"] != count_body(row)
                        or rec["raw_response_sha256"] != digest(raw)
                        or raw.get("object") != "response.input_tokens"
                        or type(n) is not int or raw.get("input_tokens") != n
                        or not 0 < n <= row["input_tokens_bound"]):
                    raise PermissionError("count receipt does not match the frozen request")
                imported_counts[identity] = {**rec, "billable_this_stage": False,
                                             "cost_microusd": 0}
            if (set(imported_counts) != set(bundle["records"])
                    or (counts and counts != imported_counts)):
                raise PermissionError("exact count inventory required")
            counts.update(imported_counts)
            _save(path, state)
        if prior is not None:
            imported, imported_counts = import_prior_successes(manifest, envelope, prior, root=root)
            if envelope.get("stage") == "full" and envelope.get("count_policy") is not None:
                policy = envelope["reuse_policy"]
                if (len(imported) != policy["successful_candidates"]
                        or len(imported_counts) != policy["completed_count_receipts"]):
                    raise PermissionError("exact completed pilot-response and count-receipt reuse required")
            if records or counts:
                if any(identity not in records or records[identity].get('reused_from')
                       != record['reused_from'] or records[identity].get('cost_microusd') != 0
                       for identity, record in imported.items()):
                    raise PermissionError('resume must preserve every prior successful overlap')
            else:
                records.update(imported)
                counts.update(imported_counts)
                _save(path, state)
        def worker(row):
            logical_id = row["logical_id"]
            # The official readiness workflow runs once at stage start.
            # Per-request _validate below still checks source, envelope,
            # authorization, expiry, and request/accounting bounds.
            with mutex:
                if stopped.is_set():
                    return
                now = clock()
                _validate(root, manifest, envelope, authorization, now, git_fn)
                if logical_id in records:
                    return
                measured_input = row["input_tokens_bound"]
                if count_policy is not None:
                    measured_input = counts[count_id(row)]["input_tokens"]
                reservation = usage_cost({"input_tokens": measured_input,
                    "output_tokens": SETTINGS["max_output_tokens"]}, envelope["prices"])
                if (len(records) >= envelope["max_requests"]
                        or state["spent_microusd"] + state["reserved_microusd"] + reservation
                        > envelope["stage_cap_microusd"]):
                    stopped.set()
                    raise PermissionError("stage liability cap exceeded")
                tokens = measured_input + SETTINGS["max_output_tokens"]
                key = (key_reader or (lambda: os.environ["OPENAI_API_KEY"]))()
                if not isinstance(key, str) or not key.strip() or "\n" in key or "\r" in key:
                    stopped.set()
                    raise PermissionError("valid external API key required")
                recovery = (recovery_attempts.get(recovery_plan["recovery_attempt_id"])
                            if recovery_plan is not None
                            and logical_id == recovery_plan["logical_id"] else None)
                if recovery is not None and recovery.get("status") != "authorized_not_submitted":
                    stopped.set()
                    raise AmbiguousSubmission("replacement attempt is not eligible for submission")
                body = copy.deepcopy(row["body"])
                body["metadata"] = {"logical_id": logical_id,
                                    "attempt": str(recovery_plan["replacement_attempt_number"])
                                        if recovery is not None else "1",
                                    "stage_sha256": digest(envelope)}
                if recovery is not None:
                    body["metadata"]["attempt_id"] = recovery["attempt_id"]
                request = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
                    headers={"Authorization": "Bearer " + key,
                             "Content-Type": "application/json"}, method="POST")
                record = {"logical_id": logical_id, "status": "ambiguous", "attempt": 1,
                    "submitted_at": now, "rate_tokens_reserved": tokens,
                    "reservation_microusd": reservation, "request_body": body}
                if recovery is not None:
                    record.update(attempt=2, attempt_id=recovery["attempt_id"],
                                  replaces_unresolved_attempt_sha256=
                                      recovery["original_intent_sha256"],
                                  possible_duplicate_provider_processing=True,
                                  possible_duplicate_spend_cap_microusd=
                                      recovery["possible_duplicate_spend_cap_microusd"])
                records[logical_id] = record
                state["reserved_microusd"] += reservation
                if recovery is not None:
                    recovery["status"] = "ambiguous"
                    recovery["replacement_submitted_at"] = now
                _save(path, state)
            try:
                with (opener or _open)(request, timeout=envelope["timeout_seconds"]) as response:
                    headers = _provider_headers(response.headers)
                    raw_bytes = response.read(MAX_RESPONSE_BYTES + 1)
                    if len(raw_bytes) > MAX_RESPONSE_BYTES:
                        raise ValueError("response exceeds bounded artifact size")
                    raw = json.loads(raw_bytes)
                    with mutex:
                        record.update(raw_response=raw, headers=headers,
                                      http_status=response.status)
                        _save(path, state)
                    parsed = _parse(raw, logical_id, headers, reservation, envelope,
                                    measured_input)
            except Exception as error:
                stopped.set()
                with mutex:
                    record["error"] = redact_error(str(error)).replace(key, "[REDACTED]")
                    if recovery is not None and _preconnect_error(error):
                        record["status"] = "not_submitted"
                        record["submission_evidence"] = {
                            "kind": ("local_dns_resolution_failure"
                                     if isinstance(error.reason, socket.gaierror)
                                     else "local_connect_unreachable"),
                            "exception_type": type(error.reason).__name__,
                            "provider_http_exchange": False,
                        }
                        recovery.setdefault("pre_submission_failures", []).append(
                            copy.deepcopy(record))
                        recovery["status"] = "authorized_not_submitted"
                        recovery.pop("replacement_submitted_at", None)
                        recovery.pop("pre_submission_failure", None)
                        state["reserved_microusd"] -= reservation
                        del records[logical_id]
                        _save(path, state)
                        raise ConfirmedNotSubmitted(
                            "local DNS resolution failed before provider submission; safe to resume") from error
                    if isinstance(error, urllib.error.HTTPError):
                        record["http_status"] = error.code
                        record["raw_error"] = redact_error(error.read(MAX_RESPONSE_BYTES)
                            .decode("utf-8", errors="replace")).replace(key, "[REDACTED]")
                    _save(path, state)
                raise AmbiguousSubmission(
                    "unknown outcome; reconcile stage before resume") from error
            with mutex:
                record.update(parsed)
                state["reserved_microusd"] -= reservation
                state["spent_microusd"] += parsed["cost_microusd"]
                if recovery is not None:
                    recovery.update(status=parsed["status"],
                                    response_id=parsed["response_id"],
                                    cost_microusd=parsed["cost_microusd"],
                                    completed_at=clock())
                _save(path, state)

        def count_inputs(rows=None):
            _count_inputs(root, manifest, envelope, authorization, path, state,
                          runner=runner, git_fn=git_fn, key_reader=key_reader,
                          opener=opener, clock=clock, rows=rows,
                          authorization_path=authorization_path,
                          envelope_path=envelope_path, manifest_path=manifest_path)

        if envelope.get("first_candidate_capability_check") is True:
            if count_policy is None or count_policy["phase"] != "pilot":
                raise PermissionError("first candidate capability check requires counted pilot")
            first = manifest["requests"][0]
            count_inputs([first])
            worker(first)
            if records[first["logical_id"]]["status"] != "completed":
                raise PermissionError("first candidate capability check did not complete")
        if count_policy is not None:
            count_inputs()
        pending_rows = iter(r for r in manifest["requests"] if r["logical_id"] not in records)
        errors = []
        with ThreadPoolExecutor(max_workers=envelope["max_concurrency"]) as pool:
            futures = set()
            for _ in range(envelope["max_concurrency"]):
                row = next(pending_rows, None)
                if row is not None:
                    futures.add(pool.submit(worker, row))
            while futures:
                done, futures = wait(futures, return_when=FIRST_COMPLETED)
                for future in done:
                    try:
                        future.result()
                    except Exception as error:
                        stopped.set()
                        errors.append(error)
                if not stopped.is_set():
                    for _ in done:
                        row = next(pending_rows, None)
                        if row is not None:
                            futures.add(pool.submit(worker, row))
        if errors:
            raise errors[0]
        return copy.deepcopy(state)

def count_body(row):
    return {k: copy.deepcopy(row['body'][k])
            for k in ('model', 'input', 'tools', 'tool_choice')}


def count_id(row):
    return digest(count_body(row))


def _validate_count_policy(manifest, envelope):
    policy = envelope['count_policy']
    if (set(policy) != {'phase', 'max_count_requests', 'max_generation_requests',
                        'count_charge_microusd', 'count_charge_reference'}
            or policy['phase'] not in {'preflight', 'pilot', 'full'}
            or type(policy['count_charge_microusd']) is not int
            or policy['count_charge_microusd'] < 0
            or not isinstance(policy['count_charge_reference'], str)
            or not policy['count_charge_reference'].strip()
            or not _positive(policy['max_count_requests'])
            or not _positive(policy['max_generation_requests'])):
        raise PermissionError('explicit approved count pricing and request limits required')
    unique_inputs = {count_id(row) for row in manifest['requests']}
    limits = {'preflight': (1, 1, 10_000), 'pilot': (250, 1000, 2_000_000)}
    if policy['phase'] in limits:
        counts, generations, cap = limits[policy['phase']]
        if (envelope['stage'] != 'pilot' or envelope['stage_cap_microusd'] > cap
                or policy['max_count_requests'] > counts
                or policy['max_generation_requests'] > generations):
            raise PermissionError('preflight/pilot combined numeric envelope exceeded')
    elif envelope['stage'] != 'full':
        raise PermissionError('full count policy requires full scientific stage')
    if (len(unique_inputs) > policy['max_count_requests']
            or len(manifest['requests']) > policy['max_generation_requests']):
        raise PermissionError('count/generation inventory exceeds approved envelope')


def _count_inputs(root, manifest, envelope, authorization, path, state, *,
                 runner, git_fn, key_reader, opener, clock, rows=None,
                 authorization_path=None, envelope_path=None, manifest_path=None):
    """Internal stage-lease operation: count exact API inputs, never infer encoding.

    Endpoint schema: official Responses input_tokens/count API reference.
    A fixed per-count charge reference (including explicit zero with evidence)
    is required. Count and generation share durable request and stage-spend accounting.
    Unknown count outcomes retain reservations and stop; no automatic retries.
    """
    policy = envelope['count_policy']
    counts = state['counts']
    for row in manifest['requests'] if rows is None else rows:
        identity = count_id(row)
        if identity in counts:
            record = counts[identity]
            if (record['request_body'] != count_body(row)
                    or record['status'] != 'completed'
                    or type(record.get('input_tokens')) is not int
                    or not 0 < record['input_tokens'] <= row['input_tokens_bound']
                    or record.get('raw_response_sha256') != digest(record['raw_response'])
                    or record['raw_response'].get('object') != 'response.input_tokens'
                    or record['raw_response'].get('input_tokens') != record['input_tokens']):
                raise PermissionError('saved input-count receipt drift')
            continue
        # Readiness was established once by run_standard before acquiring the
        # stage lease. Keep the per-request transport validation below.
        now = clock()
        _validate(root, manifest, envelope, authorization, now, git_fn)
        reservation = policy['count_charge_microusd']
        if (len(counts) >= policy['max_count_requests']
                or state['spent_microusd'] + state['reserved_microusd'] + reservation
                > envelope['stage_cap_microusd']):
            raise PermissionError('count-request or stage USD cap exhausted')
        key = (key_reader or (lambda: os.environ['OPENAI_API_KEY']))()
        if not isinstance(key, str) or not key.strip() or '\n' in key or '\r' in key:
            raise PermissionError('valid external API key required')
        body = count_body(row)
        request = urllib.request.Request(COUNT_ENDPOINT, data=json.dumps(body).encode(),
            headers={'Authorization':'Bearer '+key, 'Content-Type':'application/json'},
            method='POST')
        record = {'logical_id':identity, 'status':'ambiguous', 'attempt':1,
                  'submitted_at':now,
                  'reservation_microusd':reservation, 'request_body':body}
        counts[identity] = record
        state['reserved_microusd'] += reservation
        _save(path, state)
        try:
            with (opener or _open)(request, timeout=envelope['timeout_seconds']) as response:
                record['headers'] = _provider_headers(response.headers)
                record['http_status'] = response.status
                raw_bytes = response.read(MAX_RESPONSE_BYTES+1)
                if len(raw_bytes) > MAX_RESPONSE_BYTES:
                    raise ValueError('count response exceeds bounded artifact size')
                raw = json.loads(raw_bytes)
                record['raw_response'] = raw
                _save(path, state)
                measured = raw.get('input_tokens')
                if (raw.get('object') != 'response.input_tokens' or type(measured) is not int
                        or not 0 < measured <= row['input_tokens_bound']):
                    raise ValueError('actual count exceeds approved liability ceiling/schema')
        except Exception as error:
            if isinstance(error, urllib.error.HTTPError):
                record['http_status'] = error.code
                record['headers'] = _provider_headers(error.headers)
                record['raw_error'] = redact_error(error.read(MAX_RESPONSE_BYTES)
                    .decode('utf-8', errors='replace')).replace(key,'[REDACTED]')
            record['error'] = redact_error(str(error)).replace(key,'[REDACTED]')
            _save(path, state)
            raise AmbiguousSubmission('count outcome requires explicit reconciliation') from error
        record.update(status='completed', input_tokens=measured, cost_microusd=reservation,
                      raw_response_sha256=digest(raw), billable_this_stage=True)
        state['reserved_microusd'] -= reservation
        state['spent_microusd'] += reservation
        _save(path, state)


def import_prior_successes(manifest, envelope, prior, *, root=None):
    """Reuse every overlapping successful pilot candidate, irrespective of score.

    Current full-stage LAUNCH binds exact historical manifest/envelope/auth/ledger
    hashes. Preserve raw provider provenance and historical cost; newly billable
    cost is zero. No failed/incomplete/unknown result is imported or resubmitted
    implicitly. Full N/k still comes from Gate C/D18 and full-stage readiness.
    """
    if envelope.get('stage') != 'full' or set(prior) != {
            'manifest', 'envelope', 'authorization', 'state'}:
        raise PermissionError('explicit full stage and complete frozen pilot provenance required')
    expected = {key+'_sha256': digest(value) for key,value in prior.items()}
    if envelope.get('reuse_source') != expected:
        raise PermissionError('exact historical pilot source hashes require full-stage approval')
    old_manifest, old_envelope = prior['manifest'], prior['envelope']
    old_auth, old_state = prior['authorization'], prior['state']
    if (old_envelope.get('stage') != 'pilot'
            or old_envelope.get('manifest_sha256') != digest(old_manifest)
            or old_envelope.get('settings_sha256') != digest(SETTINGS)
            or old_auth.get('request_sha256') != digest(old_envelope)
            or old_state.get('binding_sha256') != digest(
                {'envelope':old_envelope, 'authorization':old_auth})
            or old_state.get('reserved_microusd') != 0
            or any(r['status'] in {'ambiguous','incident'}
                   for r in old_state['records'].values())):
        raise PermissionError('historical pilot bindings/liabilities do not reconcile')
    subject = digest(old_envelope)
    humans = old_auth.get('human_authorizations', {})
    if old_auth.get('stage') != 'LAUNCH' or not stage_leads_valid(root, humans):
        raise PermissionError('historical pilot must retain valid lead LAUNCH records')
    for human, approval in humans.items():
        if (approval.get('human') != human or approval.get('stage') != 'LAUNCH'
                or approval.get('subject_sha256') != subject or not approval.get('reference')
                or not re.fullmatch(r'[a-f0-9]{64}', approval.get('record_sha256', ''))):
            raise PermissionError('historical human authorization provenance drift')
    old_counts = old_state.get('counts', {})
    if (any(record['status'] != 'completed' for record in old_counts.values())
            or old_state.get('spent_microusd') != sum(r.get('cost_microusd', 0)
                for r in [*old_state['records'].values(), *old_counts.values()])):
        raise PermissionError('historical stage costs/count receipts do not reconcile')
    prior_rows = {candidate_id(row):row for row in old_manifest['requests']}
    imported, counts = {}, {}
    for target in manifest['requests']:
        source = prior_rows.get(candidate_id(target))
        if source is None:
            continue
        record = old_state['records'].get(source['logical_id'])
        if record is None:
            continue
        if record['status'] != 'completed':
            raise PermissionError(
                'prior terminal non-success needs separate reviewed retry authority')
        if (record.get('logical_id') != source['logical_id']
                or record['request_body'].get('metadata', {}).get('logical_id')
                != source['logical_id']
                or record['request_body'].get('metadata', {}).get('stage_sha256')
                != digest(old_envelope)):
            raise PermissionError('historical logical candidate/stage metadata drift')
        body = {k:v for k,v in record['request_body'].items() if k != 'metadata'}
        if body != source['body'] or body != target['body']:
            raise PermissionError('historical request body/model/candidate provenance drift')
        parsed = _parse(record['raw_response'], source['logical_id'], record['headers'],
                        record['reservation_microusd'], old_envelope,
                        source['input_tokens_bound'])
        if any(record.get(k) != parsed[k] for k in (
                'response_id','status','text','usage','cost_microusd')):
            raise PermissionError('historical provider receipt does not reproduce saved success')
        result = copy.deepcopy(record)
        result.update(logical_id=target['logical_id'], billable_this_stage=False,
                      cost_microusd=0, submitted_at=0, rate_tokens_reserved=0,
                      prior_cost_microusd=record['cost_microusd'],
                      prior_usage=copy.deepcopy(record['usage']),
                      reused_from={'state_sha256':digest(old_state),
                                   'logical_id':source['logical_id'],
                                   'raw_response_sha256':digest(record['raw_response'])})
        imported[target['logical_id']] = result
        identity = count_id(target)
        receipt = old_state.get('counts',{}).get(identity)
        if receipt is not None:
            if receipt['status'] != 'completed' or receipt['request_body'] != count_body(target):
                raise PermissionError('historical input-count receipt drift')
            counts[identity] = {**copy.deepcopy(receipt), 'cost_microusd':0,
                'prior_cost_microusd':receipt['cost_microusd'], 'submitted_at':0,
                'rate_tokens_reserved':0, 'billable_this_stage':False}
    return imported, counts
