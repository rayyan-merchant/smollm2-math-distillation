"""Independent CPU review. Synthetic counterexamples are not acceptance evidence.

Run from the repository root with PYTHONPATH=src plus reviewed CPU dependencies.
Writes aggregates only; never prints validation questions, answers or private text.
"""

import copy
import csv
import hashlib
import json
import runpy
import tempfile
from pathlib import Path

from tinymath.eval.canonical_hf import collect, digest, replay_analysis, verify_transcript
from tinymath.eval.experimental_extraction import experimental_extract
from tinymath.eval.extraction_review import prepare
from tinymath.eval.hf_recovery import pilot_analysis
from tinymath.eval.scorer import is_correct

ROOT = Path.cwd()
PRIVATE = Path("/Users/syedarijaali/Desktop/tiny math/private-evidence")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    out = {
        "scope": "INDEPENDENT_CPU_TECHNICAL_REVIEW_NOT_HUMAN_APPROVAL",
        "gpu_launched": False,
        "human_labels_supplied": False,
    }
    receipt = json.loads(Path("results/runs/t26-recovery/validation.json").read_text())
    out["recovery_artifact_mismatches"] = [
        p for p, h in receipt["artifact_sha256"].items() if p != "progress/rija.md" and sha(p) != h
    ]
    out["protected_artifact_mismatches"] = [
        p for p, h in receipt["protected_sha256"].items() if sha(p) != h
    ]

    # Controlled conversion evidence, with the actual shared producer, validation only.
    from tinymath.data.gsm8k_convert import convert_solution

    test_scorer = runpy.run_path("tests/test_scorer.py")
    validation = test_scorer["_validation_rows"]()  # verifies usable HO-06 first
    gold_correct = mutated_correct = 0
    for row in validation:
        source = test_scorer["_source_solution"](row)
        answer = experimental_extract(convert_solution(source)).answer
        gold_correct += is_correct(answer, row["gold_answer"])
        changed = "\\boxed{" + test_scorer["_mutate"](row["gold_answer"]) + "}"
        mutated_correct += is_correct(experimental_extract(changed).answer, row["gold_answer"])
    out["experimental_shared_converter_acceptance"] = {
        "n_each": len(validation),
        "gold_correct": gold_correct,
        "mutations_correct": mutated_correct,
        "converter_sha256": sha("src/tinymath/data/gsm8k_convert.py"),
    }

    # Gold-blind existing packet is verified without filling any human labels.
    metadata = json.loads(
        Path("results/runs/t26-recovery/development-review-packet.json").read_text()
    )
    packet = Path(metadata["private_packet_path"])
    key = json.loads((packet / "coordinator-key.json").read_text())
    sheets = []
    for name in ("reviewer_a.csv", "reviewer_b.csv"):
        rows = list(csv.DictReader((packet / name).open(encoding="utf-8-sig", newline="")))
        sheets.append(
            {
                "name": name,
                "n": len(rows),
                "protected_fields_only": set(rows[0])
                == {
                    "review_id",
                    "output_sha256",
                    "raw_output",
                    "explicit",
                    "unambiguous",
                    "conflicting",
                    "qualified",
                    "expected_action",
                    "declared_answer",
                    "notes",
                },
                "all_labels_blank": all(
                    not r[k]
                    for r in rows
                    for k in (
                        "explicit",
                        "unambiguous",
                        "conflicting",
                        "qualified",
                        "expected_action",
                        "declared_answer",
                        "notes",
                    )
                ),
            }
        )
    out["development_packet"] = {
        "all_file_hashes_match": all(
            sha(packet / p) == h for p, h in metadata["files_sha256"].items()
        ),
        "manifest_hash_matches": sha(packet / "MANIFEST.json") == metadata["manifest_sha256"],
        "distinct_texts": len(key),
        "mapped_occurrences": sum(len(k["occurrences"]) for k in key),
        "accepted": sum(k["extracted"] is not None for k in key),
        "sheets": sheets,
    }

    inventory = json.loads(
        Path("results/runs/t26-recovery/exposure-inventory-proposed.json").read_text()
    )
    original = json.loads((PRIVATE / "t26-20261126/original-request.json").read_text())
    probe = json.loads((PRIVATE / "t26-recovery/recovered-probe-request.json").read_text())

    def ids(request):
        if isinstance(request, list):
            return {r["id"] for r in request}
        if "requests" in request:
            return set().union(*(ids(r) for r in request["requests"]))
        return {r["id"] for r in request.get("items", request.get("prompts", []))}

    excluded = set(inventory["excluded_ids"])
    val_ids = {r["id"] for r in validation}
    out["exposure_inventory"] = {
        "validation_hash_matches": sha("data/splits/gsm8k_val.jsonl")
        == inventory["validation_sha256"],
        "excluded": len(excluded),
        "known_run_union_matches": set().union(*(set(r["ids"]) for r in inventory["known_runs"]))
        == excluded,
        "original_request_ids_match": ids(original) == excluded,
        "recovered_probe_ids": len(ids(probe)),
        "probe_is_subset": ids(probe) <= excluded,
        "probe_archive_hash_matches": sha(PRIVATE / "t26-recovery/recovered-probe-payload.zip")
        == inventory["probe_archive_sha256"],
        "recovered_request_hash_matches": sha(PRIVATE / "t26-recovery/recovered-probe-request.json")
        == inventory["recovered_prompt_bytes_sha256"],
        "remaining_known_eligible": len(val_ids - excluded),
        "human_completeness_attestation": False,
    }

    cases = [
        "Answer: at most 42",
        "Answer: less than 42",
        r"Maybe the answer is \boxed{42}.",
        r"If the assumption holds, \boxed{42}.",
    ]
    out["qualified_extraction_counterexamples"] = [
        {
            "synthetic_text": t,
            "observed_answer": experimental_extract(t).answer,
            "expected": "reject_qualified_or_bound_not_exact_answer",
        }
        for t in cases
    ]

    fixtures = runpy.run_path("tests/test_evaluator.py")
    request = fixtures["_canonical_packet"]("replay")
    rows, _ = collect(request, fixtures["_canonical_factory"], lambda _: None)
    # These masks should be rejected, not merely retained as unvalidated metadata.
    for row in rows:
        row["attention_mask"] = [1] * len(row["input_token_ids"])
    rows[100]["attention_mask"] = [0] * len(rows[100]["input_token_ids"])
    verify_transcript(request, rows)
    out["changed_attention_mask_still_passes_replay"] = replay_analysis(rows)[
        "fixed_condition_replay_passed"
    ]

    # Correctness disappears under the secondary scorer while the primary stays 0.
    pilot_rows, gold = [], {}
    for i in range(48):
        identifier = f"synthetic_{i}"
        gold[identifier] = str(i + 100)
        for variant, text in [
            ("control", f"Answer: {i + 100}"),
            ("candidate", f"The final answer is {i + 200}"),
        ]:
            pilot_rows.append(
                {
                    "id": identifier,
                    "variant": variant,
                    "raw_output": text,
                    "finish_reason": "stop",
                    "n_output_tokens": 5,
                }
            )
    analysis = pilot_analysis(pilot_rows, gold, human_quality_passed=True)
    out["secondary_correctness_harm_counterexample"] = {
        "scope": "SYNTHETIC_HUMAN_REVIEW_FLAG_ONLY_NO_REAL_LABELS",
        "outcome": analysis["outcome"],
        "original_scorer_correctness_difference": analysis["paired_contrasts"]["correct"][
            "prompt_effect_original_scorer"
        ],
        "experimental_scorer_correctness_difference": analysis["paired_contrasts"]["correct"][
            "prompt_effect_experimental_scorer"
        ],
    }

    # Confirmation approval checks criteria/sample, but ignores frozen scorer source.
    with tempfile.TemporaryDirectory(prefix="t26-review-synthetic-") as temp:
        temp = Path(temp)
        request = fixtures["_canonical_packet"]("replay")
        request["bindings"] = {
            "criteria_sha256": "synthetic-criteria",
            "sample_manifest_sha256": "synthetic-sample",
            "source_files": {
                "src/tinymath/eval/experimental_extraction.py": "0" * 64,
                "src/tinymath/eval/scorer.py": "0" * 64,
            },
        }
        source = temp / "source.jsonl"
        source.write_text(
            "\n".join(
                json.dumps({"id": i["id"], "variant": "reference", "raw_output": "Answer: 42"})
                for i in request["items"]
            )
        )
        req, receipt_path = temp / "request.json", temp / "receipt.json"
        req.write_text(json.dumps(request))
        receipt_path.write_text(
            json.dumps(
                {
                    "status": "COMPLETE_NOT_GATE_ACCEPTANCE",
                    "request_sha256": digest(request),
                    "predictions_sha256": sha(source),
                    "bindings": copy.deepcopy(request["bindings"]),
                }
            )
        )
        manifest = prepare(
            {
                "scope": "independent_confirmation",
                "criteria_sha256": "synthetic-criteria",
                "generation_request_path": str(req),
                "generation_receipt_path": str(receipt_path),
                "independent_confirmation_approval": {
                    "rija": "SYNTHETIC_FIXTURE_NOT_APPROVAL",
                    "rayyan": "SYNTHETIC_FIXTURE_NOT_APPROVAL",
                    "request_sha256": digest(request),
                    "sample_manifest_sha256": "synthetic-sample",
                },
                "sources": [
                    {
                        "path": str(source),
                        "sha256": sha(source),
                        "rows": 100,
                        "variant": "reference",
                    }
                ],
            },
            temp / "packet",
        )
        out["mismatched_prefrozen_scorer_still_independence_approved"] = manifest[
            "independence_approved"
        ]

    out["compute"] = {
        "recovery_cap_seconds": (3500 + 3500) * 2 + 600,
        "recovery_and_baselines_cap_seconds": (3500 + 3500 + 14000) * 2 + 1800,
        "actual_provider_accounting_confirmed": False,
    }
    out["checks_source_sha256"] = sha(__file__)
    Path("results/runs/t26-independent-review-20261127/checks.json").write_text(
        json.dumps(out, sort_keys=True, indent=2) + "\n"
    )
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
