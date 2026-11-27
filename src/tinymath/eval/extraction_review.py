"""Gold-blind human extraction review. Never imports loaders or mathematical gold."""

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

from tinymath.eval.experimental_extraction import GRAMMAR_VERSION, experimental_extract
from tinymath.eval.scorer import _numeric_value, normalize_answer
from tinymath.eval.stats import wilson_ci
from tinymath.utils.io import sha256_file as sha

LABELS = [
    "review_id",
    "output_sha256",
    "explicit",
    "unambiguous",
    "conflicting",
    "qualified",
    "expected_action",
    "declared_answer",
    "notes",
]
TRISTATE = {"yes", "no", "uncertain"}


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def prepare(spec: dict, out: Path) -> dict:
    """Allowlist outputs; no gold/correctness/engine fields reach reviewer sheets."""
    if out.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise PermissionError("raw review packets must stay outside Git checkout")
    if out.exists():
        raise FileExistsError("fresh private review directory required")
    if spec["scope"] not in {"development", "independent_confirmation"}:
        raise ValueError("unknown review scope")
    items, key, questions = [], [], []
    for source_index, source in enumerate(spec["sources"]):
        path = Path(source["path"])
        if sha(path) != source["sha256"]:
            raise ValueError("source hash differs")
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        if source.get("variant"):
            rows = [r for r in rows if r.get("variant") == source["variant"]]
        if len(rows) != source["rows"]:
            raise ValueError("source count differs")
        for row in rows:
            text = row["raw_output"]
            if not isinstance(text, str) or not isinstance(row["id"], str):
                raise ValueError("invalid output schema")
            rid = hashlib.sha256(
                (str(source_index) + "\0" + source["sha256"] + "\0" + row["id"]).encode()
            ).hexdigest()[:20]
            digest = hashlib.sha256(text.encode()).hexdigest()
            extraction = experimental_extract(text)
            items.append({"review_id": rid, "output_sha256": digest, "raw_output": text})
            key.append(
                {
                    "review_id": rid,
                    "source_sha256": source["sha256"],
                    "source_name": source.get("name", str(source_index)),
                    "id": row["id"],
                    "output_sha256": digest,
                    "extracted": extraction.answer,
                    "status": extraction.status,
                }
            )
            questions.append(row["id"])
    original_count = len(items)
    if spec.get("deduplicate_exact_text"):
        if spec["scope"] != "development":
            raise ValueError("confirmation retains one observation per independent question")
        unique, mapped = {}, {}
        for item, entry in zip(items, key):
            h = item["output_sha256"]
            if h in unique and unique[h]["raw_output"] != item["raw_output"]:
                raise ValueError("output hash collision")
            if h not in unique:
                unique[h] = item
                mapped[h] = {**entry, "occurrences": []}
            mapped[h]["occurrences"].append(
                {
                    "id": entry["id"],
                    "source_sha256": entry["source_sha256"],
                    "source_name": entry["source_name"],
                }
            )
        items, key = list(unique.values()), list(mapped.values())
    if not items or len({r["review_id"] for r in items}) != len(items):
        raise ValueError("empty or duplicate review rows")
    if spec["scope"] == "independent_confirmation" and len(set(questions)) != len(questions):
        raise ValueError("confirmation requires one output per unique question, not duplicate arms")
    random.Random(20261126).shuffle(items)
    independent_approved = False
    confirmation_provenance = None
    if spec["scope"] == "independent_confirmation":
        approval = spec.get("independent_confirmation_approval", {})
        if (
            not {"generation_request_path", "generation_receipt_path", "criteria_sha256"}
            <= spec.keys()
        ):
            raise ValueError("confirmation needs frozen request/receipt/criteria bindings")
        from tinymath.eval.canonical_hf import digest, validate_request, verify_transcript
        from tinymath.eval.scoring_policy import verify_scoring_bindings

        request = json.loads(Path(spec["generation_request_path"]).read_text())
        receipt = json.loads(Path(spec["generation_receipt_path"]).read_text())
        validate_request(request)
        verify_scoring_bindings(request["bindings"])
        if receipt.get("bindings") != request["bindings"]:
            raise ValueError("confirmation receipt/source bindings differ from frozen request")
        source_path = Path(spec["sources"][0]["path"])
        transcript = [
            json.loads(line) for line in source_path.read_text().splitlines() if line.strip()
        ]
        verify_transcript(request, transcript)
        independent_approved = bool(
            request["kind"] == "replay"
            and receipt.get("status") == "COMPLETE_NOT_GATE_ACCEPTANCE"
            and set(questions) == {i["id"] for i in request["items"]}
            and len(spec["sources"]) == 1
            and spec["sources"][0].get("variant") == "reference"
            and all(isinstance(approval.get(p), str) and approval[p] for p in ("rija", "rayyan"))
            and approval.get("request_sha256") == digest(request) == receipt["request_sha256"]
            and receipt["predictions_sha256"] == spec["sources"][0]["sha256"]
            and request["bindings"]["criteria_sha256"] == spec["criteria_sha256"]
            and approval.get("sample_manifest_sha256")
            == request["bindings"]["sample_manifest_sha256"]
        )
        if not independent_approved:
            raise ValueError(
                "confirmation requires predeclared approved sample/request/criteria "
                "and bound receipt"
            )
        confirmation_provenance = {
            "request_sha256": digest(request),
            "request_file_sha256": sha(Path(spec["generation_request_path"])),
            "receipt_file_sha256": sha(Path(spec["generation_receipt_path"])),
            "predictions_sha256": sha(source_path),
            "source_files": request["bindings"]["source_files"],
            "scoring_versions": request["bindings"]["scoring_versions"],
            "transcript_verified": True,
        }
    out.mkdir(parents=True)
    for labeler in ("a", "b"):
        write_csv(
            out / f"reviewer_{labeler}.csv",
            ["review_id", "output_sha256", "raw_output", *LABELS[2:]],
            items,
        )
    write_csv(out / "adjudication-template.csv", LABELS, [dict(i) for i in items])
    (out / "coordinator-key.json").write_text(json.dumps(key, indent=2, sort_keys=True) + "\n")
    manifest = {
        "scope": spec["scope"],
        "n": len(items),
        "original_outputs": original_count,
        "deduplicated_exact_text": bool(spec.get("deduplicate_exact_text")),
        "unique_questions": len(set(questions)),
        "source_manifest_sha256": hashlib.sha256(
            json.dumps(spec, sort_keys=True).encode()
        ).hexdigest(),
        "extractor_sha256": sha(Path(__file__).with_name("experimental_extraction.py")),
        "grammar_version": GRAMMAR_VERSION,
        "normalizer_sha256": sha(Path(__file__).with_name("scorer.py")),
        "criteria_sha256": spec.get("criteria_sha256"),
        "files": {p.name: sha(p) for p in out.iterdir() if p.is_file()},
        "gold_included": False,
        "human_labels_present": False,
        "independence_approved": independent_approved,
        "confirmation_provenance": confirmation_provenance,
    }
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def checked_labels(path: Path, key: dict) -> dict:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    result = {}
    for row in rows:
        rid = row["review_id"]
        if rid not in key or rid in result or row["output_sha256"] != key[rid]["output_sha256"]:
            raise ValueError("review binding differs or duplicate label")
        if (
            "raw_output" in row
            and hashlib.sha256(row["raw_output"].encode()).hexdigest() != row["output_sha256"]
        ):
            raise ValueError("reviewed raw output changed")
        if any(
            row[k] not in TRISTATE for k in ("explicit", "unambiguous", "conflicting", "qualified")
        ):
            raise ValueError("incomplete or invalid human labels")
        if row["expected_action"] not in {"accept", "reject", "uncertain"}:
            raise ValueError("invalid expected action")
        number = (
            _numeric_value(normalize_answer(row["declared_answer"]))
            if row["declared_answer"]
            else None
        )
        if row["expected_action"] == "accept" and (
            [row[k] for k in ("explicit", "unambiguous", "conflicting", "qualified")]
            != ["yes", "yes", "no", "no"]
            or number is None
        ):
            raise ValueError("accept needs an explicit unambiguous unqualified numeric declaration")
        if row["expected_action"] == "uncertain" or any(
            row[k] == "uncertain" for k in ("explicit", "unambiguous", "conflicting", "qualified")
        ):
            row["_uncertain"] = True
        else:
            row["_uncertain"] = False
        row["_number"] = number
        result[rid] = row
    return result


def signature(row: dict) -> tuple:
    return tuple(
        row[k] for k in ("explicit", "unambiguous", "conflicting", "qualified", "expected_action")
    ) + (row["_number"] if row["expected_action"] == "accept" else None,)


def aggregate(
    packet: Path,
    labels_a: Path,
    labels_b: Path,
    criteria: dict,
    adjudication: Path | None = None,
    reviewer_names: tuple[str, str] | None = None,
) -> dict:
    if labels_a.resolve() == labels_b.resolve():
        raise ValueError("two independently sealed label sheets required")
    manifest = json.loads((packet / "MANIFEST.json").read_text())
    if sha(packet / "coordinator-key.json") != manifest["files"]["coordinator-key.json"]:
        raise ValueError("coordinator key modified")
    if sha(Path(__file__).with_name("scorer.py")) != manifest["normalizer_sha256"]:
        raise ValueError("normalization source changed since packet freeze")
    if sha(Path(__file__).with_name("experimental_extraction.py")) != manifest["extractor_sha256"]:
        raise ValueError("extractor changed since packet freeze")
    if manifest["scope"] == "independent_confirmation":
        from tinymath.eval.scoring_policy import verify_scoring_bindings

        provenance = manifest.get("confirmation_provenance") or {}
        if not provenance.get("transcript_verified") or not all(
            provenance.get(k)
            for k in ("request_sha256", "request_file_sha256", "receipt_file_sha256")
        ):
            raise ValueError("confirmation provenance missing")
        verify_scoring_bindings(provenance)
    key = {r["review_id"]: r for r in json.loads((packet / "coordinator-key.json").read_text())}
    a, b = checked_labels(labels_a, key), checked_labels(labels_b, key)
    if set(a) != set(key) or set(b) != set(key):
        raise ValueError("both reviewers must label every accepted and rejected output")
    resolved = checked_labels(adjudication, key) if adjudication else {}
    conflicts = [
        i
        for i in key
        if signature(a[i]) != signature(b[i]) or a[i]["_uncertain"] or b[i]["_uncertain"]
    ]
    if set(resolved) - set(conflicts):
        raise ValueError("adjudication may resolve disagreements only")
    unresolved = [i for i in conflicts if i not in resolved or resolved[i]["_uncertain"]]
    if unresolved:
        return {
            "status": "AWAITING_ADJUDICATION",
            "unresolved_review_ids": unresolved,
            "n": len(key),
            "disagreements": len(conflicts),
            "production_adoption_allowed": False,
        }
    tp = fp = fn = tn = unsafe = eligible = accepted = 0
    for rid, item in key.items():
        truth = resolved.get(rid, a[rid])
        wanted = truth["expected_action"] == "accept"
        extracted = _numeric_value(item["extracted"]) if item["extracted"] is not None else None
        faithful = wanted and extracted is not None and extracted == truth["_number"]
        eligible += wanted
        accepted += extracted is not None
        tp += faithful
        fp += extracted is not None and not faithful
        fn += wanted and not faithful
        tn += not wanted and extracted is None
        unsafe += extracted is not None and (
            truth["conflicting"] == "yes"
            or truth["qualified"] == "yes"
            or truth["explicit"] == "no"
        )
    precision, recall = (tp / accepted if accepted else None), (tp / eligible if eligible else None)
    pci, rci = (
        wilson_ci(tp, accepted) if accepted else None,
        wilson_ci(tp, eligible) if eligible else None,
    )
    support = accepted >= criteria["minimum_accepted"] and eligible >= criteria["minimum_eligible"]
    satisfied = bool(
        support
        and precision >= criteria["precision_point_min"]
        and pci[0] >= criteria["precision_wilson95_lower_min"]
        and recall >= criteria["recall_point_min"]
        and rci[0] >= criteria["recall_wilson95_lower_min"]
        and unsafe == 0
    )
    criteria_frozen = (
        manifest.get("criteria_sha256")
        == hashlib.sha256(json.dumps(criteria, sort_keys=True).encode()).hexdigest()
    )
    independently_eligible = (
        manifest["scope"] == "independent_confirmation"
        and manifest.get("independence_approved") is True
    )
    distinct_reviewers = bool(
        reviewer_names and all(reviewer_names) and reviewer_names[0] != reviewer_names[1]
    )
    if any(not row.get("notes", "").strip() for row in resolved.values()):
        raise ValueError("adjudication rationale required")
    return {
        "status": "COMPLETE_LABELS",
        "reviewers": reviewer_names,
        "distinct_human_reviewers_recorded": distinct_reviewers,
        "n": len(key),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "unsafe_acceptances": unsafe,
        "accepted": accepted,
        "human_eligible": eligible,
        "precision": precision,
        "recall": recall,
        "precision_wilson95": pci,
        "recall_wilson95": rci,
        "disagreements": len(conflicts),
        "initial_label_agreement": (len(key) - len(conflicts)) / len(key),
        "support_sufficient": support,
        "proposed_criteria_satisfied": satisfied,
        "confirmation_eligible": independently_eligible,
        "criteria_approved": criteria.get("approved_by_both_leads") is True,
        "criteria_match_prefrozen_hash": criteria_frozen,
        "criteria_sha256": manifest.get("criteria_sha256"),
        "extractor_sha256": manifest["extractor_sha256"],
        "confirmation_request_sha256": (manifest.get("confirmation_provenance") or {}).get(
            "request_sha256"
        ),
        "confirmation_receipt_sha256": (manifest.get("confirmation_provenance") or {}).get(
            "receipt_file_sha256"
        ),
        "production_adoption_allowed": False,
        "review_evidence_qualifies": bool(
            satisfied
            and distinct_reviewers
            and criteria_frozen
            and independently_eligible
            and criteria.get("approved_by_both_leads") is True
        ),
        "labels_sha256": {
            "a": sha(labels_a),
            "b": sha(labels_b),
            "adjudication": sha(adjudication) if adjudication else None,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("aggregate")
    p.add_argument("--packet", type=Path, required=True)
    p.add_argument("--labels-a", type=Path, required=True)
    p.add_argument("--labels-b", type=Path, required=True)
    p.add_argument("--adjudication", type=Path)
    p.add_argument("--criteria", type=Path, required=True)
    p.add_argument("--reviewer-a", required=True)
    p.add_argument("--reviewer-b", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        root = Path(__file__).resolve().parents[3]
        if args.out.resolve().is_relative_to(root):
            parser.error("raw review packets must stay outside Git checkout")
        result = prepare(json.loads(args.spec.read_text()), args.out)
        print(json.dumps({"n": result["n"], "scope": result["scope"], "gold_included": False}))
    else:
        result = aggregate(
            args.packet,
            args.labels_a,
            args.labels_b,
            json.loads(args.criteria.read_text()),
            args.adjudication,
            (args.reviewer_a, args.reviewer_b),
        )
        with args.out.open("x") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")


if __name__ == "__main__":
    main()
