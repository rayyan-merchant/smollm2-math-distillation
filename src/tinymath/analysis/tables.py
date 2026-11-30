"""Results-only, provenance-bound report preparation; never loads benchmark gold."""

import argparse
import csv
import hashlib
import io
import json
import math
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

from tinymath.eval.stats import mcnemar_exact, paired_bootstrap, seed_average

ROOT = Path(__file__).resolve().parents[3]
BENCHMARKS = ("gsm8k_test", "math500", "param_test")
NA = "not available"
BOOTSTRAP = {"n_boot": 10000, "seed": 0}


def number(value: object) -> float | None:
    """CSV's missing values stay missing; booleans/NaN are never numeric metrics."""
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not a numeric metric")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError("nonfinite or negative metric")
    return result


class Inputs:
    def __init__(self, root: Path | str, manifest: str = "report_inputs.json") -> None:
        self.root = Path(root).resolve()
        self.sources = {}
        self.manifest = json.loads(self.read({"path": manifest}, require_hash=False))
        if self.manifest.get("schema_version") != 1:
            raise ValueError("unsupported report input schema")

    def read(self, reference: dict, *, require_hash: bool = True) -> str:
        if require_hash and not reference.get("sha256"):
            raise ValueError("every referenced artifact needs an expected SHA256")
        name = reference["path"]
        path = Path(name)
        target = (self.root / path).resolve()
        if path.is_absolute() or ".." in path.parts or not target.is_relative_to(self.root):
            raise ValueError("input must remain within results directory")
        data = target.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if reference.get("sha256", sha) != sha:
            raise ValueError("result source hash differs: " + name)
        self.sources[name] = {"sha256": sha, "bytes": len(data)}
        return data.decode("utf-8")

    def optional_csv(self, name: str) -> list[dict]:
        reference = self.manifest.get(name)
        return list(csv.DictReader(io.StringIO(self.read(reference)))) if reference else []


def _seed(value: int) -> int:
    if type(value) is not int or not 0 <= value < 2**32:
        raise ValueError("invalid seed")
    return value


def load_runs(inputs: Inputs) -> tuple[dict, dict]:
    configs = inputs.manifest["configs"]
    if not configs or len({c["id"] for c in configs}) != len(configs):
        raise ValueError("unique expected configurations required")
    for cfg in configs:
        seeds = cfg["seeds"]
        if not seeds or len(set(seeds)) != len(seeds):
            raise ValueError("unique expected seeds required")
        for seed in seeds:
            _seed(seed)
        if cfg.get("fixed_reference", False) and len(seeds) != 1:
            raise ValueError("fixed reference must have exactly one observed run")
    known = {c["id"]: c for c in configs}
    runs, policies = {}, {}
    for entry in inputs.manifest.get("runs", []):
        cfg, split, benchmark, seed = (
            entry["config"],
            entry["split"],
            entry["benchmark"],
            _seed(entry["seed"]),
        )
        key = (cfg, split, benchmark, seed)
        if (
            cfg not in known
            or seed not in known[cfg]["seeds"]
            or key in runs
            or split not in {"test", "validation"}
            or benchmark not in BENCHMARKS
        ):
            raise ValueError("duplicate or unexpected run")
        if not entry.get("sha256"):
            raise ValueError("every prediction source requires an expected SHA256")
        policy = (entry["data_sha256"], entry["evaluation_policy_sha256"])
        if any(
            not isinstance(p, str) or len(p) != 64 or any(c not in "0123456789abcdef" for c in p)
            for p in policy
        ):
            raise ValueError("dataset and evaluation-policy hashes required")
        if policies.setdefault((split, benchmark), policy) != policy:
            raise ValueError("incompatible dataset/evaluation policies in comparison")
        metadata = None
        if entry.get("run_metadata"):
            metadata = json.loads(inputs.read(entry["run_metadata"]))
            if _seed(metadata["seed"]) != seed or metadata["config_id"] != entry.get(
                "run_config_id", cfg
            ):
                raise ValueError("run-log seed/config provenance differs")
        records = {}
        for line in inputs.read(entry).splitlines():
            if not line.strip():
                continue
            raw = json.loads(line)
            identifier = raw["id"]
            if not isinstance(identifier, str) or not identifier or identifier in records:
                raise ValueError("unique nonempty question IDs required")
            if type(raw["correct"]) is not bool:
                raise ValueError("correctness must be a scored boolean")
            if raw.get("config_id") != entry.get("run_config_id", cfg):
                raise ValueError("prediction config differs from input manifest")
            if "seed" in raw:
                if _seed(raw["seed"]) != seed:
                    raise ValueError("prediction seed differs from input manifest")
            elif (
                metadata is None or not raw.get("run_id") or raw["run_id"] != metadata.get("run_id")
            ):
                raise ValueError("prediction without seed needs matching run-log provenance")
            if "benchmark" in raw and raw["benchmark"] != entry.get("record_benchmark", benchmark):
                raise ValueError("prediction benchmark differs from input manifest")
            row = {"id": identifier, "correct": raw["correct"]}
            for field in ("n_output_tokens", "total_generated_tokens", "n_candidates", "latency_s"):
                if field in raw:
                    value = number(raw[field])
                    if field != "latency_s" and value is not None and value != int(value):
                        raise ValueError("token and candidate counts must be integers")
                    row[field] = value
            records[identifier] = row
        if not records:
            raise ValueError("empty prediction source is not a measured zero")
        runs[key] = records
    return known, runs


def support(config: str, split: str, benchmark: str, configs: dict, runs: dict) -> tuple | None:
    selected = [runs.get((config, split, benchmark, s)) for s in configs[config]["seeds"]]
    if any(r is None for r in selected):
        return None
    ids = sorted(selected[0])
    if any(set(r) != set(ids) for r in selected):
        raise ValueError("seed runs have different item support")
    arrays = {s: [r[i]["correct"] for i in ids] for s, r in zip(configs[config]["seeds"], selected)}
    return ids, arrays, selected


def clusters_for(benchmark: str, ids: list[str], template_map: dict) -> list | bool | None:
    if benchmark != "param_test":
        return None
    if any(i not in template_map for i in ids):
        return False
    return [template_map[i] for i in ids]


def interval(a, b, benchmark: str, ids: list[str], template_map: dict) -> tuple:
    clusters = clusters_for(benchmark, ids, template_map)
    if clusters is False:
        return None, None
    _, (low, high) = paired_bootstrap(a, b, clusters=clusters, **BOOTSTRAP)
    return 100 * low, 100 * high


def observed_mean(records: list[dict], field: str) -> float | None:
    values = [r.get(field) for run in records for r in run.values()]
    return statistics.mean(values) if values and all(v is not None for v in values) else None


def main_rows(configs: dict, runs: dict, template_map: dict) -> list[dict]:
    rows = []
    for cfg in configs:
        for benchmark in BENCHMARKS:
            row = {"config": cfg, "benchmark": benchmark, "status": NA}
            data = support(cfg, "test", benchmark, configs, runs)
            if data:
                ids, arrays, records = data
                average = seed_average(arrays)
                accuracies = [100 * statistics.mean(a) for a in arrays.values()]
                low, high = interval(average, [0] * len(ids), benchmark, ids, template_map)
                row.update(
                    status="available",
                    n_items=len(ids),
                    n_seeds=len(arrays),
                    accuracy_pp=100 * float(average.mean()),
                    ci_low_pp=low,
                    ci_high_pp=high,
                    seed_sd_pp=statistics.stdev(accuracies) if len(accuracies) > 1 else None,
                    seed_min_pp=min(accuracies),
                    seed_max_pp=max(accuracies),
                    mean_output_tokens=observed_mean(records, "n_output_tokens"),
                    mean_generated_tokens=observed_mean(records, "total_generated_tokens"),
                    mean_candidates=observed_mean(records, "n_candidates"),
                    mean_latency_s=observed_mean(records, "latency_s"),
                    ci_method="template-cluster bootstrap"
                    if benchmark == "param_test"
                    else "item bootstrap, observed seed averages",
                    ci_note="missing template mapping"
                    if low is None
                    else "conditional on observed seeds",
                )
            rows.append(row)
    return rows


def comparison(
    left: str, right: str, benchmark: str, configs: dict, runs: dict, template_map: dict
) -> dict:
    result = {"left": left, "right": right, "benchmark": benchmark, "status": NA}
    if left not in configs or right not in configs:
        return result
    a = support(left, "test", benchmark, configs, runs)
    b = support(right, "test", benchmark, configs, runs)
    if a is None or b is None:
        return result
    ids, aa, _ = a
    other_ids, bb, _ = b
    if ids != other_ids:
        raise ValueError("paired configurations have different item support")
    if set(aa) != set(bb):
        if configs[left].get("fixed_reference"):
            aa = {s: next(iter(aa.values())) for s in bb}
        elif configs[right].get("fixed_reference"):
            bb = {s: next(iter(bb.values())) for s in aa}
        else:
            raise ValueError("paired configurations have different seed support")
    av, bv = seed_average(aa), seed_average(bb)
    low, high = interval(av, bv, benchmark, ids, template_map)
    gains = [100 * (statistics.mean(aa[s]) - statistics.mean(bb[s])) for s in aa]
    result.update(
        status="available",
        n_items=len(ids),
        n_seeds=len(aa),
        difference_pp=100 * float((av - bv).mean()),
        ci_low_pp=low,
        ci_high_pp=high,
        per_seed_min_pp=min(gains),
        per_seed_max_pp=max(gains),
        mcnemar_p_by_seed=(
            {str(s): mcnemar_exact(aa[s], bb[s]) for s in sorted(aa)}
            if benchmark != "param_test"
            else None
        ),
        mcnemar_note=(
            "per seed, not pooled; no fractional-score McNemar"
            if benchmark != "param_test"
            else "not available: template-correlated items; use cluster bootstrap CI"
        ),
        reference_reuse="single fixed reference reused"
        if configs[left].get("fixed_reference") or configs[right].get("fixed_reference")
        else "matched seeds",
    )
    return result


def target_outcome(row: dict) -> str:
    if row["status"] != "available":
        return NA
    if row["ci_low_pp"] is not None and row["ci_low_pp"] >= 10:
        return "reached"
    if row["difference_pp"] >= 10:
        return "reached in point estimate only"
    return "not reached"


def merge_run_logs(inputs: Inputs, ledger: list[dict]) -> None:
    """Fill measured fields once per run; never double-count a ledger plus its log."""
    known = {}
    for row in ledger:
        identifier = row.get("run_id")
        if not identifier or identifier in known:
            raise ValueError("unique compute run IDs required")
        known[identifier] = row
    for reference in inputs.manifest.get("run_logs", []):
        raw = json.loads(inputs.read(reference))
        identifier = raw.get("run_id")
        if not identifier:
            raise ValueError("run log has no run ID")
        wall = number(raw.get("wall_time_s"))
        values = {
            "gpu_hours": number(raw.get("gpu_hours")),
            "worker_wall_hours": wall / 3600 if wall is not None else None,
            "cost_usd": number(raw.get("cost_usd")),
        }
        target = known.get(identifier)
        if target is None:
            target = {"run_id": identifier, "stage": reference.get("stage")}
            known[identifier] = target
            ledger.append(target)
        for key, value in values.items():
            if value is None:
                continue
            old = target.get(key)
            if old is not None and not math.isclose(old, value, rel_tol=1e-9, abs_tol=1e-12):
                raise ValueError("conflicting ledger/run-log measurements")
            target[key] = value


def quantization_rows(inputs: Inputs, best: str) -> list[dict]:
    rows = inputs.optional_csv("quant_metrics")
    conditions = {}
    for row in rows:
        engine = row.get("engine")
        if engine not in {"hf", "vllm"}:
            raise ValueError("explicit quantization benchmark engine required")
        if engine == "hf" and row.get("config") not in {best, "Q"}:
            raise ValueError("HF quantization measurement has an unknown config")
        scope = row.get("scope", "request")
        value, batch = number(row.get("value")), number(row.get("batch_size"))
        if value is None or scope not in {"request", "model"}:
            raise ValueError("measured quantization value and scope required")
        if not all(row.get(k) for k in ("metric", "unit", "hardware")):
            raise ValueError("complete performance measurement conditions required")
        if scope == "request":
            if batch is None or batch < 1 or batch != int(batch):
                raise ValueError("request measurement needs integer batch size")
            sha = row.get("prompt_set_sha256", "")
            if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError("prompt-set hash required")
        else:
            if batch is not None or row.get("prompt_set_sha256"):
                raise ValueError(
                    "model-scoped size/load measurements have no request batch/prompts"
                )
            row["prompt_set_sha256"] = "not applicable"
        if engine == "hf":
            key = (row["metric"], scope, batch)
            condition = (row["hardware"], row["prompt_set_sha256"], row["unit"])
            if conditions.setdefault(key, condition) != condition:
                raise ValueError("quantization comparison conditions differ")
        row.update(
            value=value,
            batch_size=int(batch) if batch is not None else "not applicable",
            scope=scope,
            section="performance",
            status="available",
            comparison_role="canonical HF"
            if engine == "hf"
            else "separate vLLM performance reference; not student accuracy qualification",
        )
    return rows or [{"section": "performance", "status": NA}]


def build_report(
    results_root: Path | str,
    manifest: str = "report_inputs.json",
    *,
    expected_fixture: bool | None = None,
) -> dict:
    inputs = Inputs(results_root, manifest)
    if (
        expected_fixture is not None
        and (inputs.manifest.get("fixture") is True) != expected_fixture
    ):
        raise PermissionError("fixture marker and execution mode differ; no predictions read")
    configs, runs = load_runs(inputs)
    selection = json.loads(inputs.read(inputs.manifest["selection"]))
    if selection.get("basis") != "validation" or selection.get("frozen") is not True:
        raise ValueError("D1/D15 selections must be frozen from validation, never test")
    reference, best = selection["reference"], selection["best_model"]
    if (
        reference not in configs
        or best not in configs
        or reference == best
        or best not in {"V2", "V3a", "V4a", "V3b", "V4b"}
    ):
        raise ValueError("selected configs must be declared even when results are absent")
    mapping = inputs.optional_csv("template_map")
    templates = {r["id"]: r["template_id"] for r in mapping}
    if len(templates) != len(mapping) or any(not v for v in templates.values()):
        raise ValueError("unique complete template labels required")
    main = main_rows(configs, runs, templates)
    pairs = [("V2", reference), ("V4a", "V3a"), ("V4b", "V3b"), ("V6", best), ("Q", best)]
    differences = [
        comparison(a, b, bench, configs, runs, templates) for a, b in pairs for bench in BENCHMARKS
    ]
    target = comparison(best, reference, "gsm8k_test", configs, runs, templates)
    target["outcome"] = target_outcome(target)
    pools = inputs.optional_csv("pool_statistics")
    for row in pools:
        if not row.get("pool") or not row.get("stage"):
            raise ValueError("pool/statistics rows need pool and stage")
        for field in (
            "rows",
            "completion_tokens",
            "removed_rows",
            "auto_flagged_rows",
            "review_pairs",
        ):
            value = number(row.get(field))
            if value is not None and value != int(value):
                raise ValueError("pool counts must be integers")
            row[field] = int(value) if value is not None else None
    ledger = inputs.optional_csv("gpu_ledger")
    for row in ledger:
        for name in ("cost_usd", "gpu_hours", "worker_wall_hours", "provider_charged_quota_hours"):
            if name in row:
                row[name] = number(row[name])
        # Worker time, physical GPU-hours and charged quota are distinct measurements.
        row.setdefault("gpu_hours", None)
    merge_run_logs(inputs, ledger)
    if inputs.manifest.get("api_ledger"):
        api = inputs.optional_csv("api_ledger")
        for row in api:
            row["cost_usd"] = number(row.get("cost_usd"))
        ledger.extend(api)
    run_ids = [row.get("run_id") for row in ledger]
    if any(not r for r in run_ids) or len(set(run_ids)) != len(run_ids):
        raise ValueError("unique GPU/API cost record IDs required")
    budget_ref = inputs.manifest.get("budget")
    budget = json.loads(inputs.read(budget_ref)) if budget_ref else {}
    known_costs = [r["cost_usd"] for r in ledger if r.get("cost_usd") is not None]
    known_cost = sum(known_costs) if known_costs else None
    cap = number(budget.get("hard_total_cap_usd"))
    complete = (
        budget.get("accounting_complete") is True
        and bool(inputs.manifest.get("api_ledger"))
        and all(r.get("cost_usd") is not None for r in ledger)
        and bool(ledger)
    )
    budget_row = {
        "stage": "project budget",
        "known_recorded_cost_usd": known_cost,
        "planned_paid_cap_usd": number(budget.get("planned_paid_cap_usd")),
        "reserve_usd": number(budget.get("reserve_usd")),
        "hard_total_cap_usd": cap,
        "unspent_recorded_cap_usd": cap - known_cost if complete and cap is not None else None,
        "accounting_complete": complete,
    }
    ledger.append(budget_row)
    categories = inputs.optional_csv("error_categories")
    for row in categories:
        value = number(row["count"])
        if value is None or value != int(value):
            raise ValueError("error category counts must be nonnegative integers")
        row["count"] = int(value)
    val_test = []
    for cfg in configs:
        test = next(r for r in main if r["config"] == cfg and r["benchmark"] == "gsm8k_test")
        val = support(cfg, "validation", "gsm8k_test", configs, runs)
        if val and test["status"] == "available":
            val_test.append(
                {
                    "config": cfg,
                    "validation_pp": 100 * float(seed_average(val[1]).mean()),
                    "test_pp": test["accuracy_pp"],
                }
            )

    def selected_rows(names):
        return [
            next(
                (r for r in main if r["config"] == cfg and r["benchmark"] == bench),
                {"config": cfg, "benchmark": bench, "status": NA},
            )
            for cfg in names
            for bench in BENCHMARKS
        ]

    return {
        "fixture": inputs.manifest.get("fixture") is True,
        "tables": {
            "table1_main": main,
            "table2_primary_differences": differences,
            "table3_pool_statistics": pools or [{"status": NA}],
            "table4_compute_cost": ledger or [{"status": NA}],
            "table5_solver_vs_voting": selected_rows([best, "V6", "majority_vote5"]),
            "table6_quantization": [dict(r, section="accuracy") for r in selected_rows([best, "Q"])]
            + quantization_rows(inputs, best),
        },
        "target": target,
        "val_test": val_test,
        "error_categories": categories,
        "sources": inputs.sources,
        "run_inputs": inputs.manifest.get("runs", []),
        "analysis_source_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), ROOT / "src/tinymath/eval/stats.py")
        },
        "notes": [
            "Missing results are not measured zeros.",
            "95% bootstrap intervals use 10,000 resamples, seed 0, conditional on observed seeds.",
            (
                "Single fixed-reference reuse must be explicitly declared; "
                "no seed pooling for McNemar."
            ),
            (
                "Parameterized intervals require a result-side template map; "
                "no raw template/gold access."
            ),
            ("Compute ledger may be incomplete; no remaining-budget certification is inferred."),
            "Worker time is never relabeled as physical GPU-hours or provider-charged quota.",
        ],
    }


def display(value: object) -> str:
    if value is None:
        return NA
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True)
    if isinstance(value, float):
        return format(value, ".8g")
    return str(value)


def write_tables(report: dict, output: Path | str) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    label = "SYNTHETIC FIXTURE — NOT RESEARCH RESULTS" if report["fixture"] else "Research results"
    for name, rows in report["tables"].items():
        columns = list(dict.fromkeys(k for row in rows for k in row))
        with (output / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, ["evidence_kind", *columns])
            writer.writeheader()
            writer.writerows(
                {
                    "evidence_kind": "synthetic_fixture"
                    if report["fixture"]
                    else "research_results",
                    **{k: display(row.get(k)) for k in columns},
                }
                for row in rows
            )
        lines = [
            "# " + name,
            "",
            label,
            "",
            " | ".join(columns),
            " | ".join("---" for _ in columns),
        ]
        lines.extend(
            " | ".join(display(row.get(k)).replace("|", "\\|").replace("\n", " ") for k in columns)
            for row in rows
        )
        lines.extend(["", "Sources and methods: report.json."])
        (output / (name + ".md")).write_text("\n".join(lines) + "\n")
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    target = {k: display(v) for k, v in report["target"].items()}
    (output / "target.md").write_text(
        label + "\n\n" + "\n".join(f"- {k}: {v}" for k, v in target.items()) + "\n"
    )


def cli(*, figures: bool = False) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--manifest", default="report_inputs.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures:
        if args.results.resolve().is_relative_to(ROOT) or args.out.resolve().is_relative_to(ROOT):
            parser.error("fixture inputs and outputs must be outside the repository")
    else:
        if args.results.resolve() != (ROOT / "results").resolve():
            parser.error("real report inputs must be the repository results directory")
        allowed = ROOT / "reports" / ("figures" if figures else "tables")
        if not args.out.resolve().is_relative_to(allowed.resolve()):
            parser.error("real outputs must stay in their owned reports directory")
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/coord/check_ready.py"), "T5.3", "--finish"],
            check=True,
        )
    if args.out.exists():
        raise FileExistsError("refuse to overwrite an existing report")
    report = build_report(args.results, args.manifest, expected_fixture=args.fixtures)
    if report["fixture"] != args.fixtures:
        raise ValueError("fixture marker and explicit execution mode differ")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".report-", dir=args.out.parent))
    try:
        destination = staging / "report"
        if figures:
            from tinymath.analysis.figures import write_figures

            write_figures(report, destination)
        else:
            write_tables(report, destination)
        destination.rename(args.out)
    finally:
        shutil.rmtree(staging)
    print(args.out)
