"""Sequential standard Responses HTTP adapter; no automatic retries or SDK.

No live acceptance is implied. The caller supplies a reviewed question-only
manifest, measured input bounds, current account/price evidence and separate
genuine human LAUNCH records. Existing T3.5 readiness remains mandatory on every
call. This is not a concurrent scheduler, accepted renderer or pool exporter.

HTTP schema reference: https://developers.openai.com/api/reference/resources/
responses/methods/create . Prices and account limits are never supplied here.
"""

import copy
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from decimal import ROUND_CEILING, Decimal, InvalidOperation
from pathlib import Path

from tinymath.teacher.preparation import SETTINGS, AmbiguousSubmission, digest, redact_error
from tinymath.utils.io import atomic_write_text

ENDPOINT = "https://api.openai.com/v1/responses"
MAX_RESPONSE_BYTES = 10_000_000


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


def require_ready(root, stage, runner=None):
    """Use the official identity/freshness-aware CLI; never skip fetching."""
    root = Path(root)
    lead = os.environ.get("TINYMATH_LEAD")
    if lead is None and (root / ".lead").is_file():
        lead = (root / ".lead").read_text().strip()
    if lead != "rayyan" or os.environ.get("TINYMATH_SKIP_FETCH"):
        raise PermissionError("actual Rayyan identity and normal freshness required")
    if stage not in {"pilot", "full"}:
        raise PermissionError("explicit pilot/full stage required")
    command = [sys.executable, str(root / "scripts/coord/check_ready.py"), "T3.5"]
    result = (runner or subprocess.run)(command, cwd=root, capture_output=True,
                                       text=True, timeout=120, check=False)
    if result.returncode:
        raise PermissionError((result.stdout + result.stderr).strip())
    if stage == "full":
        result = (runner or subprocess.run)(command + ["--finish"], cwd=root,
                                           capture_output=True, text=True,
                                           timeout=120, check=False)
        if result.returncode:
            raise PermissionError((result.stdout + result.stderr).strip())


def _validate(root, manifest, envelope, authorization, now, git_fn):
    if (envelope.get("task") != "T3.5" or envelope.get("stage") not in {"pilot", "full"}
            or envelope.get("manifest_sha256") != digest(manifest)
            or envelope.get("settings_sha256") != digest(SETTINGS)
            or envelope.get("transfer_authorized") is not True):
        raise PermissionError("exact task/stage/settings/manifest/data-transfer LAUNCH required")
    integers = ("expires_at", "max_requests", "max_attempts_per_request", "max_concurrency",
                "rpm", "tpm", "timeout_seconds", "stage_cap_microusd",
                "chain_available_microusd")
    if any(not _positive(envelope.get(k)) for k in integers):
        raise PermissionError("positive explicit account/stage limits required")
    if (now >= envelope["expires_at"] or envelope["max_concurrency"] > 4
            or envelope["max_attempts_per_request"] > 3):
        raise PermissionError("expired stage or unsupported concurrency/attempt ceiling")
    for key in ("price_reference", "account_limits_reference"):
        if not isinstance(envelope.get(key), str) or not envelope[key].strip():
            raise PermissionError("actual approved price/account evidence reference required")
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
    records = authorization.get("human_authorizations", {})
    if set(records) != {"rayyan", "rija"}:
        raise PermissionError("genuine separate human LAUNCH records required")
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
                or row["logical_id"] != digest({k: v for k, v in row.items() if k != "logical_id"})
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
        if row["input_tokens_bound"] + SETTINGS["max_output_tokens"] > envelope["tpm"]:
            raise PermissionError("single-request token reservation exceeds approved TPM")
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
                    runner=None, git_fn=None, key_reader=None, opener=None, clock=None):
    """Submit one manifest request once; durable unknown outcomes never resubmit.

    Test seams inject only OS/HTTP dependencies; there is no fixture-mode flag.
    The caller must share one ledger for the entire authorized stage, and include
    other jobs' reservations in chain_available_microusd. This adapter is serial.
    Explicitly rejected/failed requests also require a new reviewed reconciliation
    path; max_attempts_per_request is a ceiling, never an automatic retry count.
    """
    require_ready(root, envelope.get("stage"), runner)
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
        state = json.loads(path.read_text()) if path.exists() else {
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
                > min(envelope["stage_cap_microusd"], envelope["chain_available_microusd"])):
            raise PermissionError("request/stage/whole-chain reservation cap exceeded")
        recent = [r for r in records.values() if now - r["submitted_at"] < 60]
        token_bound = row["input_tokens_bound"] + SETTINGS["max_output_tokens"]
        if (len(recent) >= envelope["rpm"]
                or sum(r["rate_tokens_reserved"] for r in recent) + token_bound > envelope["tpm"]):
            raise PermissionError("approved rolling RPM/TPM exhausted; no request sent")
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
                headers = {k.lower(): v for k, v in response.headers.items()
                           if k.lower() == "x-request-id" or k.lower().startswith("x-ratelimit-")}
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
                record["headers"] = {k.lower(): v for k, v in error.headers.items()
                                     if k.lower() == "x-request-id"
                                     or k.lower().startswith("x-ratelimit-")}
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
