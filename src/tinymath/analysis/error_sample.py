"""T5.4: deterministic error review from saved final predictions, never raw test data."""

import argparse
import csv
import hashlib
import io
import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file

SUPPORT = {"gsm8k_test": 50, "param_test": 25, "math500": 25}
GSM8K_SUPPORT = {"gsm8k_test": 100}
CATEGORIES = (
    "arithmetic slip", "misread quantity", "wrong operation or setup", "missing step",
    "invented number", "scorer or extraction error", "truncation or looping", "format failure",
)
LABEL_COLUMNS = ("label_a", "notes_a", "label_b", "notes_b")
CONTENT_COLUMNS = (
    "benchmark", "id", "template_id", "question", "gold", "raw_output", "v0_output",
    "v0_correct", "format_failure", "truncated",
)
ROOT = Path(__file__).resolve().parents[3]


def _index(rows):
    indexed, configurations = {}, set()
    for row in rows:
        if row.get("benchmark") not in SUPPORT or not isinstance(row.get("id"), str):
            raise ValueError("known benchmark and nonempty prediction ID required")
        if not row["id"] or type(row.get("correct")) is not bool:
            raise ValueError("nonempty ID and Boolean correctness required")
        if (not isinstance(row.get("config_id"), str) or not row["config_id"].strip()
                or type(row.get("seed")) is not int or row["seed"] < 0):
            raise ValueError("explicit config and seed required; do not pool seed rows")
        key = row["benchmark"], row["id"]
        if key in indexed:
            raise ValueError("duplicate benchmark/ID")
        indexed[key] = row
        configurations.add((row["config_id"], row["seed"]))
    if not indexed or len(configurations) != 1:
        raise ValueError("exactly one config/seed per prediction stream required")
    return indexed


def content_hash(row):
    values = {key: str(row[key]) for key in CONTENT_COLUMNS}
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def sample_errors(best, baseline, *, seed=0, support=None):
    """Select the exact fixed strata. Insufficient support is an explicit stop.

    Baseline and best must contain identical complete benchmark/ID support. The
    sampler does not select the best model or average training seeds. Its caller
    supplies the D15/freeze-selected model and one explicitly recorded seed.
    """
    if type(seed) is not int:
        raise ValueError("integer sampling seed required")
    best, baseline = _index(best), _index(baseline)
    if best.keys() != baseline.keys():
        raise ValueError("baseline and best must have identical question support")
    rng, selected = random.Random(seed), []
    for benchmark, count in (SUPPORT if support is None else support).items():
        eligible = sorted(key for key, row in best.items()
                          if key[0] == benchmark and not row["correct"])
        if len(eligible) < count:
            raise ValueError(f"{benchmark}: need {count} errors, found {len(eligible)}")
        for key in rng.sample(eligible, count):
            row, control = best[key], baseline[key]
            if (any(not isinstance(row.get(k), str) or not row[k].strip()
                    for k in ("question", "gold"))
                    or not isinstance(row.get("raw_output"), str)):
                raise ValueError("saved prediction must include question/output/gold metadata")
            if control.get("question") != row["question"] or control.get("gold") != row["gold"]:
                raise ValueError("paired question or reference metadata differs")
            if not isinstance(control.get("raw_output"), str):
                raise ValueError("baseline output required")
            if benchmark == "param_test" and (
                not isinstance(row.get("template_id"), str) or not row["template_id"]
                or control.get("template_id") != row["template_id"]
            ):
                raise ValueError("saved parameterized prediction requires template_id")
            if any(type(row.get(k)) is not bool for k in ("format_failure", "truncated")):
                raise ValueError("Boolean format/truncation metadata required")
            record = {k: row[k] for k in ("benchmark", "id", "question", "gold", "raw_output",
                                          "format_failure", "truncated")}
            record.update(template_id=row.get("template_id") or "", v0_output=control["raw_output"],
                          v0_correct=control["correct"])
            record["content_sha256"] = content_hash(record)
            record.update(dict.fromkeys(LABEL_COLUMNS, ""))
            selected.append(record)
    return selected


def summarize_labels(rows, manifest):
    """Summarize actual completed H18 labels; never infer missing labels."""
    expected = {(r["benchmark"], r["id"]): r["content_sha256"] for r in manifest["sample"]}
    support = manifest.get("support", SUPPORT)
    if (support not in (SUPPORT, GSM8K_SUPPORT)
            or len(expected) != sum(support.values())
            or Counter(r["benchmark"] for r in manifest["sample"]) != support):
        raise ValueError("manifest must preserve the complete declared sample")
    seen, a, b, templates = set(), Counter(), Counter(), {}
    matches = scorer_error = v0_correct = 0
    for row in rows:
        key = row["benchmark"], row["id"]
        if key in seen or key not in expected or content_hash(row) != expected[key]:
            raise ValueError("review content differs from original sample")
        seen.add(key)
        left, right = row.get("label_a"), row.get("label_b")
        if left not in CATEGORIES or right not in CATEGORIES:
            raise ValueError("both actual human category labels are required")
        a[left] += 1
        b[right] += 1
        matches += left == right
        scorer_error += "scorer or extraction error" in (left, right)
        if str(row["v0_correct"]) not in ("True", "False"):
            raise ValueError("invalid saved baseline correctness")
        v0_correct += str(row["v0_correct"]) == "True"
        if row["benchmark"] == "param_test":
            group = templates.setdefault(row["template_id"], {"n": 0, "agreement": 0})
            group["n"] += 1
            group["agreement"] += left == right
    if seen != set(expected) or not seen:
        raise ValueError("complete original sample required")
    n = len(seen)
    chance = sum(a[c] * b[c] for c in CATEGORIES) / n**2
    return {
        "scope": "descriptive best-model errors only; not a population accuracy estimate",
        "n": n, "agreement": matches / n,
        "cohen_kappa": (matches / n - chance) / (1 - chance) if chance < 1 else None,
        "counts_a": dict(a), "counts_b": dict(b), "disagreements": n - matches,
        "parameterized_templates": templates,
        "same_sample_comparison": {"best_correct": 0, "v0_correct": v0_correct, "n": n},
        "scorer_error_flagged_rows": scorer_error,
        "scorer_review_required": scorer_error > 0,
        "scorer_note": "Review scorer incidents first; no automatic rescore/repair.",
    }


def _read_final_directory(root, directory, config_id, seed, *, support=SUPPORT,
                          accepted_summary_sha256=None, private_root=None):
    directory = Path(directory).resolve()
    allowed = ((private_root or root) / "results/final/model_only").resolve()
    if not directory.is_relative_to(allowed):
        raise ValueError("only saved model-only final prediction directories may be read")
    def plain_file(path):
        if path.is_symlink() or not path.resolve().is_relative_to(directory):
            raise ValueError("symlinked or escaping final result file")
        return path

    summary_bytes = plain_file(directory / "summary.json").read_bytes()
    if (accepted_summary_sha256 is not None
            and hashlib.sha256(summary_bytes).hexdigest() != accepted_summary_sha256):
        raise ValueError("final summary differs from published aggregate receipt")
    summary = json.loads(summary_bytes)
    if (summary["phase"] != "final" or summary["config_id"] != config_id
            or summary["seed"] != seed or summary["generation_mode"] not in {"hf", "custom"}
            or summary["frozen_configs_sha256"] != sha256_file(root / "frozen_configs.json")):
        raise ValueError("final summary is not the requested genuine frozen result")
    rows, hashes = [], {}
    for benchmark in support:
        path = plain_file(directory / f"{benchmark}.jsonl")
        expected = summary["datasets"][benchmark]["predictions_sha256"]
        if sha256_file(path) != expected:
            raise ValueError("final predictions differ from accepted summary")
        part = list(read_jsonl(path))
        if len(part) != summary["datasets"][benchmark]["n"] or any(
            r.get("benchmark") != benchmark or r.get("config_id") != config_id
            or r.get("seed") != seed for r in part
        ) or sha256_file(path) != expected:
            raise ValueError("final prediction identity/support differs")
        rows.extend(part)
        hashes[path.relative_to(root.resolve()).as_posix()] = expected
    return rows, summary, hashes


def _require_ready(root, runner):
    check = (runner or subprocess.run)(
        [sys.executable, str(root / "scripts/coord/check_ready.py"), "T5.4", "--finish"],
        cwd=root, capture_output=True, text=True, check=False,
    )
    if check.returncode:
        raise PermissionError((check.stdout + check.stderr).strip())


def export_sample(root, best_dir, v0_dir, *, best_config, v0_config, best_seed=0,
                  v0_seed=0, sampling_seed=0, gsm8k_only=False, private_root=None, runner=None):
    """Production entry: official finish readiness before reading any results.

    The human supplies the accepted D15 best model and D1 reference IDs. No raw
    dataset loader, model, generation, final-evaluation execution or upload occurs.
    """
    root = Path(root)
    _require_ready(root, runner)
    target = root / "reports/audit/errors.csv"
    manifest_path = target.with_suffix(".manifest.json")
    if target.exists() or manifest_path.exists():
        raise FileExistsError("preserve existing review sheets; no overwrite or silent resample")
    if not target.parent.resolve().is_relative_to(root.resolve()):
        raise ValueError("review output directory escapes repository")
    if private_root is not None:
        private_root = Path(private_root).resolve()
        cache = (root / ".cache").resolve()
        if not gsm8k_only or private_root == cache or not private_root.is_relative_to(cache):
            raise ValueError("private result root must be under .cache for GSM8K-only review")
        result_tree = private_root / "results/final/model_only"
        if not result_tree.resolve().is_relative_to(private_root):
            raise ValueError("private result tree escapes the workspace")
    support = GSM8K_SUPPORT if gsm8k_only else SUPPORT
    accepted = {}
    if gsm8k_only:
        if (best_config, best_seed, v0_config, v0_seed, sampling_seed) != (
            "V2", 0, "V0_five_A", 0, 0,
        ):
            raise ValueError("GSM8K closeout is bound to V2, five-shot, and seed 0")
        evidence = root / "results/final/model_only/aggregate.json"
        accepted = json.loads(evidence.read_bytes())["evaluations"]
    best, best_summary, best_hashes = _read_final_directory(
        root, best_dir, best_config, best_seed, support=support, private_root=private_root,
        accepted_summary_sha256=accepted[best_config]["summary_sha256"] if gsm8k_only else None,
    )
    baseline, v0_summary, v0_hashes = _read_final_directory(
        root, v0_dir, v0_config, v0_seed, support=support, private_root=private_root,
        accepted_summary_sha256=accepted[v0_config]["summary_sha256"] if gsm8k_only else None,
    )
    for key in ("freeze_commit", "frozen_configs_sha256", "scorer_commit", "data_manifest_hash"):
        if best_summary[key] != v0_summary[key]:
            raise ValueError("best and baseline results use different frozen evaluation policies")
    sample = sample_errors(best, baseline, seed=sampling_seed, support=support)
    manifest = {
        "sampling_seed": sampling_seed, "support": support,
        "best_config": best_config, "best_seed": best_seed,
        "v0_config": v0_config, "v0_seed": v0_seed,
        "source_hashes": {**best_hashes, **v0_hashes},
        "sample": [{k: row[k] for k in ("benchmark", "id", "content_sha256")} for row in sample],
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also prevents two concurrent invocations replacing labels.
    with manifest_path.open("x") as stream:
        json.dump(manifest, stream, indent=2)
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(sample[0]))
        writer.writeheader()
        writer.writerows(sample)
    return target


def export_summary(root, *, runner=None):
    """Consume completed labels only after the same accepted-result readiness."""
    root = Path(root)
    _require_ready(root, runner)
    folder = root / "reports/audit"
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("review directory escapes repository")
    path = folder / "errors.csv"
    if any(p.is_symlink() for p in (path, path.with_suffix(".manifest.json"))):
        raise ValueError("symlinked review file refused")
    before = sha256_file(path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    manifest = json.loads(path.with_suffix(".manifest.json").read_text())
    result = summarize_labels(rows, manifest)
    if before != sha256_file(path):
        raise ValueError("human labels changed during analysis")
    result.update(labels_sha256=before, sample_manifest_sha256=sha256_file(
        path.with_suffix(".manifest.json"),
    ))
    target = folder / "errors_summary.json"
    with target.open("x") as stream:
        json.dump(result, stream, indent=2)
    return target


def _read_review(path):
    if path.is_symlink():
        raise ValueError("symlinked review file refused")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _review_csv(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def prepare_review_sheets(folder):
    """Create isolated first-pass sheets from the original unlabeled sample."""
    folder = Path(folder)
    original = _read_review(folder / "errors.csv")
    if not original or any(r[col] for r in original for col in LABEL_COLUMNS):
        raise ValueError("original sheet must be unlabeled")
    paths = [folder / f"errors_reviewer_{role}.csv" for role in ("a", "b")]
    if any(p.exists() or p.is_symlink() for p in paths):
        raise FileExistsError("reviewer sheets already exist")
    rows = [
        {**{k: v for k, v in row.items() if k not in LABEL_COLUMNS}, "label": "", "notes": ""}
        for row in original
    ]
    for path in paths:
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(_review_csv(rows))
    return paths


def merge_review_sheets(folder):
    """Merge sealed human submissions only, preserving both source sheets."""
    folder = Path(folder)
    path = folder / "errors.csv"
    original = _read_review(path)
    if not original or any(r[col] for r in original for col in LABEL_COLUMNS):
        raise ValueError("original sheet must be unlabeled")
    indexed = {(row["benchmark"], row["id"]): row for row in original}
    if len(indexed) != len(original):
        raise ValueError("duplicate original sample rows")
    for role in ("a", "b"):
        seen = set()
        for reviewed in _read_review(folder / f"errors_reviewer_{role}.csv"):
            key = reviewed["benchmark"], reviewed["id"]
            if key not in indexed or key in seen:
                raise ValueError("invalid or duplicate reviewed sample row")
            row = indexed[key]
            if (reviewed["content_sha256"] != row["content_sha256"]
                    or content_hash(reviewed) != row["content_sha256"]):
                raise ValueError("reviewer changed original sample content")
            row[f"label_{role}"] = reviewed["label"]
            row[f"notes_{role}"] = reviewed["notes"]
            seen.add(key)
        if seen != indexed.keys():
            raise ValueError("review sheet is incomplete")
    manifest_path = folder / "errors.manifest.json"
    if manifest_path.is_symlink():
        raise ValueError("symlinked sample manifest refused")
    manifest = json.loads(manifest_path.read_bytes())
    summarize_labels(original, manifest)  # Fail closed on labels or immutable fields.
    atomic_write_text(path, _review_csv(original))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("sample", help="Export errors from accepted final predictions")
    sample.add_argument("--best-dir", type=Path, required=True)
    sample.add_argument("--v0-dir", type=Path, required=True)
    sample.add_argument("--best-config", required=True)
    sample.add_argument("--v0-config", required=True)
    sample.add_argument("--best-seed", type=int, default=0)
    sample.add_argument("--v0-seed", type=int, default=0)
    sample.add_argument("--sampling-seed", type=int, default=0)
    sample.add_argument("--gsm8k-only", action="store_true")
    sample.add_argument("--private-root", type=Path,
                        help="Ignored .cache subdirectory holding the original result tree")
    commands.add_parser("summarize", help="Summarize completed H18 labels")
    commands.add_parser("split-review", help="Create two separate unlabeled review sheets")
    commands.add_parser("merge-review", help="Merge two completed independent review sheets")
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "sample":
        print(export_sample(ROOT, **args))
    elif command == "summarize":
        print(export_summary(ROOT))
    else:
        _require_ready(ROOT, None)
        folder = ROOT / "reports/audit"
        if not folder.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("review directory escapes repository")
        action = prepare_review_sheets if command == "split-review" else merge_review_sheets
        print(action(folder))


if __name__ == "__main__":
    main()
