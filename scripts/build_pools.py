"""Build manifest-bound human and raw Luna pools without contacting a provider."""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from tinymath.utils.config import stage_leads_valid
from tinymath.data.hygiene import hygiene
from tinymath.data.pools import cap_candidates
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import extract_answer, is_correct
from tinymath.teacher.preparation import SETTINGS, digest
from tinymath.teacher.production import build_stage_manifest, renderer_binding
from tinymath.teacher.standard_transport import _parse, candidate_id
from tinymath.train.sft import prepare_example
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest

ROOT = Path(__file__).resolve().parents[1]
HUMAN = Path("data/pools/human_train.jsonl")
MANIFEST = Path("reports/pools/human_conversion_manifest.json")
EXCLUSIONS = Path("data/pools/excluded-training-ids.jsonl")
EXCLUSION_SHA = "ffd11056651e355b7e56508d3bfc330d6c36e90cb5968627825f282546efe061"
OUTPUTS = {"human": "data/pools/human", "luna": "data/pools/qwen3"}
TASKS = {"human": "T3.11", "luna": "T3.13"}
POOL_TAGS = {"human": "pool-human-frozen", "luna": "pool-qwen3-frozen"}


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_source(path, expected_sha):
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError(f"Restore the manifest-bound private input: {path}")
    actual = sha256_file(path)
    if actual != expected_sha:
        raise ValueError(f"Source SHA256 mismatch: {path.name}")
    return actual


def human_inventory(root, pins, *, fixture=False):
    manifest_path, path = root / MANIFEST, root / HUMAN
    manifest_sha = sha256_file(manifest_path)
    manifest = json_file(manifest_path)
    revision = pins["models"]["student"]["sha"]
    if (manifest.get("student_revision") != revision
            or manifest.get("dataset_revision") != pins["datasets"]["gsm8k"]["sha"]
            or manifest.get("split") != "gsm8k_train"):
        raise ValueError("Human conversion manifest differs from training split or revision pins")
    entries = [entry for entry in manifest["files"] if entry["path"] == path.name]
    if len(entries) != 1:
        raise ValueError("Expected exactly one unannotated human export")
    entry = entries[0]
    verified_sha = verify_source(path, entry["sha256"])
    rows = list(read_jsonl(path))
    inventory = {}
    if len(rows) != entry["rows"] or (not fixture and len(rows) != 6973):
        raise ValueError("Human producer row count differs from its pinned manifest")
    for row in rows:
        pid = row["problem_id"]
        meta = row["meta"]
        if (pid in inventory or row["id"] != f"human_{pid}"
                or not re.fullmatch(r"gsm8k_train_\d+", pid)
                or row["source"] != "human" or meta["split"] != "gsm8k_train"
                or meta["annotated"] is not False or meta["gold_kind"] != "gold"
                or meta["student_revision"] != revision):
            raise ValueError("Invalid or duplicate human training record")
        inventory[pid] = row
    if path.stat().st_size != entry["size"]:
        raise ValueError("Human export size differs from manifest")
    return inventory, {path: verified_sha, manifest_path: manifest_sha}


def exclusions(path, inventory, expected_sha, expected_count):
    verify_source(path, expected_sha)
    rows = list(read_jsonl(path))
    ids = {row["problem_id"] for row in rows}
    if len(rows) != expected_count or len(ids) != expected_count or any(
        row["problem_id"] not in inventory
        or row["pool_id"] != inventory[row["problem_id"]]["id"] for row in rows
    ):
        raise ValueError("Invalid exclusion count, duplicate ID or unknown training record")
    return ids


def _validate_candidate_exclusions(ledger, records, manifest, envelope):
    """Validate direct project-lead pool exclusions without erasing run evidence."""
    exclusions = ledger.get("candidate_exclusions", {})
    if not isinstance(exclusions, dict) or len(exclusions) > 1:
        raise ValueError("At most one explicitly authorized T3.5 candidate exclusion is supported")
    result = {}
    for logical_id, item in exclusions.items():
        if not isinstance(item, dict):
            raise ValueError("Malformed teacher candidate exclusion")
        human = item.get("human_authorization")
        if not isinstance(human, dict):
            raise ValueError("Candidate exclusion requires direct project-lead authorization")
        unsigned_human = {k:v for k,v in human.items() if k != "record_sha256"}
        unsigned_item = {k:v for k,v in item.items() if k != "record_sha256"}
        record = records.get(logical_id, {})
        if (item.get("logical_id") != logical_id
                or item.get("disposition") != "excluded_from_final_pool"
                or item.get("intent_sha256") != digest(record)
                or record.get("logical_id") != logical_id
                or record.get("status") != "ambiguous"
                or record.get("reservation_microusd") != item.get("reserved_liability_microusd")
                or item.get("manifest_sha256") != digest(manifest)
                or item.get("envelope_sha256") != digest(envelope)
                or type(item.get("reserved_liability_microusd")) is not int
                or item["reserved_liability_microusd"] <= 0
                or human.get("human") != "rayyan"
                or human.get("basis") != "direct_project_lead_instruction"
                or human.get("subject_sha256") != digest({
                    k:v for k,v in unsigned_item.items() if k != "human_authorization"})
                or human.get("record_sha256") != digest(unsigned_human)
                or item.get("record_sha256") != digest(unsigned_item)):
            raise ValueError("Candidate exclusion authorization, intent, or liability binding differs")
        result[logical_id] = item
    return result


def teacher_records(root, inventory, manifest_path, envelope_path, authorization_path,
                    ledger_path, *, fixture=False):
    manifest, envelope, authorization, ledger = map(
        json_file, (manifest_path, envelope_path, authorization_path, ledger_path)
    )
    if (manifest.get("split") != "gsm8k_train"
            or manifest.get("renderer_sha256") != renderer_binding(root)):
        raise ValueError("Teacher generation must bind the current train-only renderer")
    if not fixture:
        subject = digest(envelope)
        approvals = authorization.get("human_authorizations", {})
        override = authorization.get("project_lead_override")
        if override is not None:
            expected_override = {
                "principal": "rayyan", "basis": "project_lead_directive",
                "task": "T3.5", "stage": "full",
                "waived_requirements": ["manual_rpm", "manual_tpm",
                    "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
            }
            rayyan_record = approvals.get("rayyan", {})
            override_valid = (
                override == expected_override
                and set(approvals) == {"rayyan"}
                and authorization.get("readiness_waivers") == ["BL-0022"]
                and authorization.get("source_commit") == envelope.get("source_commit")
                and rayyan_record.get("record_sha256") == digest({
                    k: v for k, v in rayyan_record.items() if k != "record_sha256"})
            )
        else:
            override_valid = stage_leads_valid(root, approvals)
        if (envelope.get("stage") != "full" or envelope.get("task") != "T3.5"
                or envelope.get("settings_sha256") != digest(SETTINGS)
                or envelope.get("transfer_authorized") is not True
                or envelope.get("ledger_relative_path") != ledger_path.relative_to(root).as_posix()
                or envelope.get("manifest_sha256") != digest(manifest)
                or authorization.get("stage") != "LAUNCH"
                or authorization.get("request_sha256") != subject
                or not override_valid
                or any(record.get("human") != lead or record.get("stage") != "LAUNCH"
                       or record.get("subject_sha256") != subject or not record.get("reference")
                       or not re.fullmatch(r"[0-9a-f]{64}", record.get("record_sha256", ""))
                       for lead, record in approvals.items())
                or ledger.get("binding_sha256") != digest(
                    {"envelope": envelope, "authorization": authorization}
                )):
            raise ValueError("Full teacher ledger does not bind the authorized generation manifest")
    requests = manifest["requests"]
    if not requests:
        raise ValueError("Teacher generation manifest is empty")
    identities, pairs, response_ids = set(), set(), set()
    records = ledger["records"]
    candidate_exclusions = _validate_candidate_exclusions(
        ledger, records, manifest, envelope)
    unresolved = ledger.get("unresolved_submissions", {})
    recovery_attempts = ledger.get("recovery_attempts", {})
    unresolved_reserve = 0
    if unresolved:
        if len(unresolved) != 1 or len(recovery_attempts) != 1:
            raise ValueError("Only the single authorized T3.5 replacement may retain unknown liability")
        logical_id, old = next(iter(unresolved.items()))
        attempt_id, event = next(iter(recovery_attempts.items()))
        original = old.get("intent", {})
        replacement = records.get(logical_id, {})
        if (old.get("logical_id") != logical_id
                or old.get("disposition") != "unresolved_possible_processing"
                or old.get("possible_provider_processing") is not True
                or old.get("original_intent_sha256") != digest(original)
                or original.get("logical_id") != logical_id
                or original.get("status") != "ambiguous"
                or event.get("attempt_id") != attempt_id
                or event.get("logical_id") != logical_id
                or event.get("original_intent_sha256") != digest(original)
                or event.get("status") not in {"completed", "incomplete", "failed", "refused"}
                or replacement.get("attempt_id") != attempt_id
                or replacement.get("replaces_unresolved_attempt_sha256") != digest(original)
                or replacement.get("logical_id") != logical_id
                or replacement.get("status") not in {"completed", "incomplete", "failed", "refused"}):
            raise ValueError("Unresolved original must map to exactly one terminal replacement candidate")
        unresolved_reserve = old.get("reserved_liability_microusd", 0)
        if (type(unresolved_reserve) is not int or unresolved_reserve <= 0
                or old.get("possible_duplicate_spend_cap_microusd") != unresolved_reserve
                or event.get("possible_duplicate_spend_cap_microusd") != unresolved_reserve
                or replacement.get("possible_duplicate_spend_cap_microusd") != unresolved_reserve):
            raise ValueError("Possible duplicate provider spend is not fully reserved")
    live_liability = sum(
        record.get("liability_microusd", record.get("reservation_microusd", 0))
        for record in records.values() if record.get("status") in {"ambiguous", "incident"})
    expected_spend = sum(record.get("cost_microusd", 0)
                         for record in [*records.values(), *ledger.get("counts", {}).values()])
    exclusion_reserve = sum(item["reserved_liability_microusd"]
                            for item in candidate_exclusions.values())
    if (live_liability != exclusion_reserve
            or ledger.get("reserved_microusd", 0) != unresolved_reserve + exclusion_reserve
            or (not fixture and ledger.get("spent_microusd") != expected_spend)):
        raise ValueError("Teacher ledger accounting includes unreviewed or unreserved outcomes")
    rows, rejected = [], Counter()
    for request in requests:
        pid, slot, logical = request["problem_id"], request["candidate"], request["logical_id"]
        original = inventory.get(pid)
        if original is None or type(slot) is not int or not 0 <= slot < 3:
            raise ValueError("Teacher candidate is outside the eligible training inventory")
        messages = build_messages("zero_shot", original["problem"], system="default")
        if (request["body"] != {**SETTINGS, "input": messages}
                or logical != candidate_id(request) or logical in identities
                or (pid, slot) in pairs):
            raise ValueError("Teacher prompt, settings or candidate identities differ")
        identities.add(logical)
        pairs.add((pid, slot))
        record = records.get(logical, {})
        if logical in candidate_exclusions:
            rejected["project_lead_exclusion"] += 1
            continue
        if record.get("logical_id") != logical or record.get("status") not in {
            "completed", "incomplete", "failed", "refused"
        }:
            raise ValueError("Teacher generation ledger is incomplete or unsettled")
        if not fixture:
            parsed = _parse(record["raw_response"], logical, record["headers"],
                            record["reservation_microusd"], envelope,
                            request["input_tokens_bound"])
            keys = ("response_id", "status", "text", "usage")
            if any(parsed[key] != record[key] for key in keys):
                raise ValueError("Teacher ledger fields differ from the provider receipt")
        response_id = record["response_id"]
        if not response_id or response_id in response_ids:
            raise ValueError("Missing or reused teacher response identity")
        response_ids.add(response_id)
        if record["status"] != "completed":
            rejected[record["status"]] += 1
            continue
        rows.append({"id": logical, "problem_id": pid, "problem": original["problem"],
                     "solution": record["text"], "source": "api_teacher",
                     "meta": {"candidate": slot, "response_id": response_id,
                              "provider_model": SETTINGS["model"], "split": "gsm8k_train",
                              **({"attempt_id": record["attempt_id"],
                                  "replaces_unresolved_attempt_sha256":
                                      record["replaces_unresolved_attempt_sha256"],
                                  "possible_duplicate_provider_processing": True}
                                 if record.get("attempt_id") else {})}})
    if identities != set(records) or ledger.get("reserved_microusd") != (
            unresolved_reserve + exclusion_reserve):
        raise ValueError("Teacher ledger request inventory or unsettled liability differs")
    return rows, rejected


def transform(rows, excluded, tokenizer, cap, *, source, reasons):
    kept = []
    for row in sorted(rows, key=lambda r: r["id"]):
        if row["problem_id"] in excluded:
            reasons["contamination"] += 1
            continue
        count = len(tokenizer.encode(row["solution"], add_special_tokens=False))
        if source == "human" and count != row["n_completion_tokens"]:
            raise ValueError("Human producer completion tokens differ from the pinned tokenizer")
        record = {k: row[k] for k in ("id", "problem_id", "problem", "solution", "source", "meta")}
        record["n_completion_tokens"] = count
        accept, reason = hygiene(record, cap, extract_fn=extract_answer,
                                 equivalent_fn=lambda a, b: is_correct(a, b, benchmark="gsm8k"))
        if not accept:
            reasons[reason] += 1
            continue
        record["final_answer"] = extract_answer(record["solution"]).answer
        try:
            prepare_example(record, tokenizer, render_fn=render, build_messages_fn=(
                lambda q, system: build_messages("zero_shot", q, system=system)
            ))
        except ValueError as error:
            if str(error) != "sequence exceeds max length; no truncation is permitted":
                raise
            reasons["sequence_too_long"] += 1
            continue
        kept.append(record)
    if source == "luna":
        selected = cap_candidates(kept, cap=2, seed=0)
        reasons["candidate_limit"] = len(kept) - len(selected)
        kept = selected
    if not kept:
        raise ValueError("No training records survived pool construction")
    return sorted(kept, key=lambda r: r["id"])


def build(root, source, output, tokenizer, cap, *,
          fixture=False, teacher_paths=(), ledger_sha=None):
    pins = load_yaml(root / "configs/revisions.yaml")
    inventory, bindings = human_inventory(root, pins, fixture=fixture)
    exclusion_path = root / EXCLUSIONS
    bindings[exclusion_path] = sha256_file(exclusion_path) if fixture else EXCLUSION_SHA
    expected_count = 1 if fixture else 105
    excluded = exclusions(exclusion_path, inventory, bindings[exclusion_path], expected_count)
    if source == "luna":
        bindings.update({path: sha256_file(path) for path in teacher_paths})
        if not fixture:
            bindings[teacher_paths[-1]] = verify_source(teacher_paths[-1], ledger_sha)
        rows, reasons = teacher_records(root, inventory, *teacher_paths, fixture=fixture)
    else:
        rows, reasons = list(inventory.values()), Counter()
    input_count = len(rows) + sum(reasons.values())
    final = transform(rows, excluded, tokenizer, cap, source=source, reasons=reasons)
    for path, checksum in bindings.items():
        verify_source(path, checksum)
    report = {
        "scope": "synthetic_fixture" if fixture else "private_pool_candidate",
        "accepted_training_pool": False,
        "source": source,
        "completion_cap": cap,
        "candidate_limit": 2 if source == "luna" else 1,
        "student_revision": pins["models"]["student"]["sha"],
        "source_sha256": {path.relative_to(root).as_posix(): v for path, v in bindings.items()},
        "input_rows": input_count,
        "retained_rows": len(final),
        "rejections": dict(reasons),
        "retained_completion_tokens": sum(row["n_completion_tokens"] for row in final),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite a pool: {output}")
    with TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary) / "pool"
        stage.mkdir()
        write_jsonl(stage / "records.jsonl", final)
        summary = json.dumps(report, sort_keys=True, indent=2) + "\n"
        atomic_write_text(stage / "report.json", summary)
        write_manifest(stage)
        stage.rename(output)
    return report


def readiness(root, source):
    if os.environ.get("TINYMATH_SKIP_FETCH"):
        raise PermissionError("Production pool construction requires normal coordination freshness")
    tag = subprocess.run(["git", "tag", "--list", POOL_TAGS[source]], cwd=root,
                         capture_output=True, text=True, check=True)
    if tag.stdout.strip():
        raise PermissionError(f"{POOL_TAGS[source]} exists. Restore the frozen pool from storage.")
    code = subprocess.run(
        [sys.executable, str(root / "scripts/coord/check_ready.py"), TASKS[source]],
        cwd=root, capture_output=True, text=True, check=False, timeout=120,
    )
    if code.returncode:
        raise PermissionError((code.stdout + code.stderr).strip())
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=root).strip():
        raise PermissionError("Pool production requires clean, committed source")
    commits = [subprocess.check_output(["git", "rev-parse", ref], cwd=root).strip()
               for ref in ("HEAD", "origin/main")]
    if commits[0] != commits[1]:
        raise PermissionError("Pool production requires the adopted origin/main source")
    decisions = (root / "DECISIONS.md").read_text(encoding="utf-8")
    matches = re.findall(
        r"(?m)^\| D7 \|[^|]+\|\s*(\d+)\s+(?:pinned\s+)?student completion tokens[^|]*"
        r"\|\s*DECIDED\s*\|", decisions,
    )
    if len(matches) != 1 or int(matches[0]) <= 0:
        raise PermissionError("D7 requires a formally adopted positive student completion cap")
    return int(matches[0])


def fixture_inputs(root):
    from tinymath.eval.offline_smoke import TinyTokenizer

    tokenizer = TinyTokenizer()
    sources = ("configs/revisions.yaml", "configs/prompts.yaml", "src/tinymath/eval/prompts.py")
    for relative in sources:
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / relative).read_bytes())
    pins = load_yaml(root / "configs/revisions.yaml")
    revision = pins["models"]["student"]["sha"]
    rows = []
    for i in range(3):
        pid = f"gsm8k_train_{i}"
        solution = fr"Add the two numbers. The final answer is \boxed{{{i + 2}}}."
        rows.append({"id": f"human_{pid}", "source": "human", "problem_id": pid,
                     "problem": f"Fixture {i}: what is {i} plus 2?", "solution": solution,
                     "n_completion_tokens": len(tokenizer.encode(solution)),
                     "meta": {"split": "gsm8k_train", "annotated": False, "gold_kind": "gold",
                              "student_revision": revision}})
    for relative in (HUMAN, MANIFEST):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
    path = root / HUMAN
    write_jsonl(path, rows)
    excluded = {"pool_id": rows[0]["id"], "problem_id": rows[0]["problem_id"]}
    write_jsonl(root / EXCLUSIONS, [excluded])
    manifest = {"student_revision": revision, "dataset_revision": pins["datasets"]["gsm8k"]["sha"],
                "split": "gsm8k_train", "files": [{"path": HUMAN.name, "size": path.stat().st_size,
                "rows": len(rows), "sha256": sha256_file(path)}]}
    atomic_write_text(root / MANIFEST, json.dumps(manifest, sort_keys=True))
    stage = build_stage_manifest([{"id": r["problem_id"], "question": r["problem"]} for r in rows],
                                 lambda _: 200, root=root, problems=3, candidates=3)
    records = {r["logical_id"]: {
        "logical_id": r["logical_id"], "status": "completed", "response_id": f"fixture_{i}",
        "text": r"The final answer is \boxed{99}.",
    } for i, r in enumerate(stage["requests"])}
    names = ("generation", "envelope", "approval", "ledger")
    paths = tuple(root / f"{name}.json" for name in names)
    for p, value in zip(paths, (stage, {}, {}, {"records": records, "reserved_microusd": 0})):
        atomic_write_text(p, json.dumps(value, sort_keys=True))
    return tokenizer, paths


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=OUTPUTS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--fixture", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cap", type=int, help="Required fixture cap or optional assertion of D7")
    parser.add_argument("--generation-manifest", type=Path)
    parser.add_argument("--envelope", type=Path)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args(argv)
    sources = (args.source,) if args.source else tuple(OUTPUTS)
    try:
        if args.fixture:
            if not args.output or not args.cap or args.cap < 1:
                raise ValueError("--fixture requires --output and an explicit positive --cap")
            if args.output.resolve().is_relative_to((ROOT / "data/pools").resolve()):
                raise PermissionError("Fixtures must stay outside the production pool directory")
            with TemporaryDirectory() as fake_root:
                root = Path(fake_root)
                tokenizer, paths = fixture_inputs(root)
                for source in sources:
                    print(json.dumps(build(root, source, args.output / source, tokenizer, args.cap,
                                           fixture=True, teacher_paths=paths), sort_keys=True))
            return 0
        if not args.dry_run and not args.source:
            raise ValueError("Select one production --source or use --dry-run")
        blocked = False
        for source in sources:
            try:
                cap = readiness(ROOT, source)
                if args.cap is not None and args.cap != cap:
                    raise PermissionError("Requested completion cap differs from adopted D7")
                required = [ROOT / path for path in (HUMAN, MANIFEST, EXCLUSIONS)]
                paths = ()
                if source == "luna":
                    values = (args.generation_manifest, args.envelope, args.authorization,
                              args.ledger)
                    if not all(values) or not args.ledger_sha256:
                        raise ValueError("Provide full manifest, envelope, authorization, "
                                         "ledger and independently verified --ledger-sha256")
                    paths = tuple(path.resolve() for path in values)
                    if any(not p.is_relative_to((ROOT / "data/teacher").resolve()) for p in paths):
                        raise PermissionError("Restore the private inputs under data/teacher/")
                    required.extend(paths)
                for path in required:
                    if not path.is_file():
                        raise FileNotFoundError(f"Restore the manifest-bound input: {path}")
                if not (ROOT / OUTPUTS[source]).resolve().is_relative_to(
                    (ROOT / "data/pools").resolve()
                ):
                    raise PermissionError("Production pool path escapes private data/pools/")
                if args.dry_run:
                    print(f"{source}: task ready, adopted D7={cap}, inputs present")
                    continue
                destination = ROOT / OUTPUTS[source]
                if args.output and args.output.resolve() != destination.resolve():
                    raise ValueError(f"Production artifact must use {OUTPUTS[source]}")
                from transformers import AutoTokenizer

                student = load_yaml(ROOT / "configs/revisions.yaml")["models"]["student"]
                tokenizer = AutoTokenizer.from_pretrained(
                    student["id"], revision=student["sha"], local_files_only=True,
                    trust_remote_code=False,
                )
                print(json.dumps(build(ROOT, source, destination, tokenizer, cap,
                                       teacher_paths=paths, ledger_sha=args.ledger_sha256),
                                 sort_keys=True))
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                print(f"{source}: BLOCKED: {error}", file=sys.stderr)
                blocked = True
        return 10 if blocked else 0
    except (ValueError, OSError, KeyError, ImportError) as error:
        print(f"POOL BUILD STOPPED: {error}", file=sys.stderr)
        return 10



if __name__ == "__main__":
    raise SystemExit(main())
