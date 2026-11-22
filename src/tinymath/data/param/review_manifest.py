"""Private review sheets and canonical bindings; never export gold or finalize H15."""

import ast
import csv
import hashlib
import io
import json
import platform
import random
import re
import string
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from tinymath.data.param import framework


@dataclass(frozen=True)
class PacketSettings:
    dev_count: int
    test_count: int
    seed_base: int
    dev_split: str
    test_split: str
    sample_size: int
    sampling_seed: int
    sampling_method_source: str


def canonical_bytes(value: dict) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_cli_settings(root: Path, seed: int = 0) -> PacketSettings:
    """Read the actual CLI literals instead of duplicating count/sample defaults."""
    module = ast.parse((root / "scripts/make_param_set.py").read_text())
    counts, splits, samples = {}, {}, []
    for node in ast.walk(module):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "generate"
            and len(node.args) == 4
        ):
            name = node.args[0].id
            if name not in ("dev", "test"):
                continue
            counts[name] = ast.literal_eval(node.args[1])
            splits[name] = ast.literal_eval(node.args[3])
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "sample"
        ):
            samples.append(node)
    if set(counts) != {"dev", "test"} or len(samples) != 1:
        raise ValueError("CLI generation/sampling discovery is ambiguous")
    call = samples[0]
    random_call = call.func.value
    if (
        not isinstance(random_call, ast.Call)
        or not isinstance(random_call.func, ast.Attribute)
        or not isinstance(random_call.func.value, ast.Name)
        or random_call.func.value.id != "random"
        or random_call.func.attr != "Random"
        or len(random_call.args) != 1
        or len(call.args) != 2
    ):
        raise ValueError("unsupported sampling method")
    argument = random_call.args[0]
    sampling_seed = (
        seed
        if isinstance(argument, ast.Name) and argument.id == "seed"
        else ast.literal_eval(argument)
    )
    values = PacketSettings(
        counts["dev"],
        counts["test"],
        seed,
        splits["dev"],
        splits["test"],
        ast.literal_eval(call.args[1]),
        sampling_seed,
        ast.unparse(call),
    )
    if (
        any(
            type(v) is not int or v <= 0
            for v in (values.dev_count, values.test_count, values.sample_size)
        )
        or type(values.seed_base) is not int
        or type(values.sampling_seed) is not int
        or values.dev_split != "dev"
        or values.test_split != "test"
    ):
        raise ValueError("invalid discovered packet settings")
    return values


def build_review_manifest(
    root: Path,
    private_root: Path,
    settings: PacketSettings,
    *,
    packet_directory: str,
) -> dict:
    """Regenerate only in memory; sheet hashes deliberately remain pending Phase 4."""
    root, private_root = root.resolve(), private_root.resolve()
    framework.assert_private_isolation(root / "src/tinymath")
    paths = {
        "scripts/make_param_set.py": root / "scripts/make_param_set.py",
        "src/tinymath/data/param/review_manifest.py": Path(__file__).resolve(),
        "src/tinymath/data/param/framework.py": Path(framework.__file__).resolve(),
        "src/tinymath/data/param/private_support.py": private_root / "private_support.py",
        "src/tinymath/utils/config.py": root / "src/tinymath/utils/config.py",
        "src/tinymath/utils/io.py": root / "src/tinymath/utils/io.py",
        "src/tinymath/utils/manifest.py": root / "src/tinymath/utils/manifest.py",
    }
    for split in ("dev", "test"):
        for path in sorted((private_root / f"templates_{split}").glob("*.py")):
            paths[f"src/tinymath/data/param/templates_{split}/{path.name}"] = path
    before = {label: sha256(path) for label, path in sorted(paths.items())}
    dev = framework.load_templates(private_root / "templates_dev")
    test = framework.load_templates(private_root / "templates_test")
    framework.check_partition(dev, test)
    dev_rows = framework.generate(dev, settings.dev_count, settings.seed_base, settings.dev_split)
    test_rows = framework.generate(
        test, settings.test_count, settings.seed_base, settings.test_split
    )
    framework.question_only(dev_rows + test_rows)
    selected = random.Random(settings.sampling_seed).sample(
        dev_rows + test_rows, settings.sample_size
    )
    if before != {label: sha256(path) for label, path in sorted(paths.items())}:
        raise ValueError("source changed during manifest generation")
    return {
        "schema_version": 2,
        "status": "pending_phase4_sheet_hashes",
        "settings": asdict(settings),
        "population_order": ["dev_rows", "test_rows"],
        "commands": {
            **commands_for(settings.seed_base, packet_directory),
            "working_directory": "repository root",
        },
        "sources_sha256": before,
        "selected_h15_ids": [row["id"] for row in selected],
        "population": {
            "dev_templates": len(dev),
            "test_templates": len(test),
            "dev_instances": len(dev_rows),
            "test_instances": len(test_rows),
        },
        "runtime": {
            "python_version": platform.python_version(),
            "implementation": platform.python_implementation(),
        },
        "platform_info": {
            "platform": platform.platform(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "sys_platform": sys.platform,
        },
        "exports": {
            "status": "pending_phase4",
            "sheets": {
                "random": {
                    "relative_path": "twenty_questions.csv",
                    "rows": settings.sample_size,
                    "sha256": None,
                },
                "supplementary_nonrandom": {"relative_path": None, "rows": None, "sha256": None},
            },
            "hash_definition": (
                "SHA256 of exact exported sheet bytes; no manifest digest in sheet content"
            ),
            "completion_rule": (
                "Phase 4 fills paths/rows/hashes after writing independent "
                "sheet bytes; then reserialize and re-review final manifest digest"
            ),
        },
    }


COLUMNS = ["id", "question", "labeler_1_answer", "labeler_2_answer", "notes"]
LABEL_COLUMNS = COLUMNS[2:]


class ReviewRefused(PermissionError):
    """Review input verification failed; messages never include private values."""


def commands_for(seed: int, packet_directory: str) -> dict:
    return {
        "manifest_generation": [
            "python",
            "scripts/make_param_set.py",
            "--seed",
            str(seed),
            "--packet-dir",
            packet_directory,
            "--manifest-only",
            "<MANIFEST_PATH>",
        ],
        "packet_generation": [
            "python",
            "scripts/make_param_set.py",
            "--seed",
            str(seed),
            "--review-packet",
            packet_directory,
        ],
    }


def population(private_root: Path, settings: PacketSettings):
    dev = framework.load_templates(private_root / "templates_dev")
    test = framework.load_templates(private_root / "templates_test")
    framework.check_partition(dev, test)
    rows = framework.generate(dev, settings.dev_count, settings.seed_base, settings.dev_split)
    rows += framework.generate(test, settings.test_count, settings.seed_base, settings.test_split)
    framework.question_only(rows)
    return dev, test, rows


def sheet_bytes(rows) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, dialect="excel", lineterminator="\r\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({"id": row["id"], "question": row["question"]})
    return buffer.getvalue().encode("utf-8")


def safe_path(base: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ReviewRefused("Invalid review path")
    relative_path = Path(relative)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ReviewRefused("Unsafe review path")
    current = base
    for part in relative_path.parts:
        current = current / part
        if current.is_symlink():
            raise ReviewRefused("Symlinked review path")
    if not current.resolve().is_relative_to(base.resolve()):
        raise ReviewRefused("Review path escaped its directory")
    return current


def normalize_packet_directory(root: Path, packet: Path) -> Path:
    """Resolve a root-relative output and reject unsafe paths before any write."""
    root = root.resolve()
    packet = Path(packet)
    if packet.is_absolute():
        try:
            relative = packet.relative_to(root)
        except ValueError as error:
            raise ReviewRefused("Packet directory is outside the repository") from error
    else:
        relative = packet
    if not relative.parts:
        raise ReviewRefused("Packet directory must not be the repository root")
    return safe_path(root, relative.as_posix())


def verify_review_manifest(
    root: Path, manifest_path: Path, *, seed: int = 0, private_root: Path | None = None
) -> dict:
    """Fail closed before export, independently rebuilding all live bindings."""
    root = root.resolve()
    path = Path(manifest_path).absolute()
    try:
        relative = path.relative_to(root)
    except ValueError as error:
        raise ReviewRefused("Manifest path is outside the repository") from error
    path = safe_path(root, relative.as_posix())
    try:
        encoded = path.read_bytes()
        doc = json.loads(encoded)
    except (OSError, ValueError, UnicodeError) as error:
        raise ReviewRefused("Unreadable review manifest") from error
    if not isinstance(doc, dict) or doc.get("schema_version") != 2:
        raise ReviewRefused("Unsupported review schema")
    try:
        canonical = canonical_bytes(doc)
    except (ValueError, TypeError) as error:
        raise ReviewRefused("Invalid review serialization") from error
    if encoded != canonical:
        raise ReviewRefused("Noncanonical review manifest")
    if doc.get("status") != "complete":
        raise ReviewRefused("Review manifest is incomplete")
    private = private_root or root / "src/tinymath/data/param"
    settings = read_cli_settings(root, seed)
    packet_directory = path.parent.relative_to(root).as_posix()
    expected = build_review_manifest(root, private, settings, packet_directory=packet_directory)
    if set(doc) != set(expected):
        raise ReviewRefused("Unexpected review manifest fields")
    for key in expected:
        if key not in ("status", "exports", "platform_info"):
            if canonical_bytes({key: doc[key]}) != canonical_bytes({key: expected[key]}):
                raise ReviewRefused("Live review bindings differ")
    if not isinstance(doc["platform_info"], dict):
        raise ReviewRefused("Invalid informational platform fields")
    exports = doc.get("exports")
    if not isinstance(exports, dict) or set(exports) != set(expected["exports"]):
        raise ReviewRefused("Invalid sheet bindings")
    if exports.get("status") != "complete":
        raise ReviewRefused("Sheet bindings are incomplete")
    for key in ("hash_definition", "completion_rule"):
        if exports.get(key) != expected["exports"][key]:
            raise ReviewRefused("Sheet binding policy differs")
    sheets = exports.get("sheets")
    if not isinstance(sheets, dict) or set(sheets) != {"random", "supplementary_nonrandom"}:
        raise ReviewRefused("Required review sheets missing")
    _, _, live_rows = population(private, settings)
    live = {row["id"]: row["question"] for row in live_rows}
    selected = doc["selected_h15_ids"]
    paths, all_ids = set(), set()
    for name, binding in sheets.items():
        if not isinstance(binding, dict) or set(binding) != {"relative_path", "rows", "sha256"}:
            raise ReviewRefused("Invalid sheet binding fields")
        if (
            type(binding["rows"]) is not int
            or binding["rows"] < 0
            or not isinstance(binding["sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", binding["sha256"])
        ):
            raise ReviewRefused("Pending or invalid sheet binding")
        file = safe_path(path.parent, binding["relative_path"])
        if file in paths or not file.is_file():
            raise ReviewRefused("Missing or repeated sheet path")
        paths.add(file)
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != binding["sha256"]:
            raise ReviewRefused("Sheet byte hash differs")
        try:
            reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
            if reader.fieldnames != COLUMNS:
                raise ReviewRefused("Sheet columns differ")
            entries = list(reader)
        except (UnicodeError, csv.Error) as error:
            raise ReviewRefused("Invalid sheet encoding") from error
        if len(entries) != binding["rows"]:
            raise ReviewRefused("Sheet row count differs")
        if name == "random" and [row.get("id") for row in entries] != selected:
            raise ReviewRefused("Random sheet IDs differ")
        if name == "supplementary_nonrandom" and len(entries) > 12:
            raise ReviewRefused("Supplementary sheet exceeds its cap")
        for row in entries:
            if set(row) != set(COLUMNS) or any(row[key] != "" for key in LABEL_COLUMNS):
                raise ReviewRefused("Unexpected columns or nonblank labeler cells")
            if row["id"] in all_ids or live.get(row["id"]) != row["question"]:
                raise ReviewRefused("Sheet row differs from live questions")
            all_ids.add(row["id"])
        if raw != sheet_bytes(entries):
            raise ReviewRefused("Sheet CSV format differs")
    framework.assert_private_isolation(root / "src/tinymath")
    return doc


def complete_manifest(root: Path, packet: Path, *, seed: int = 0, private_root=None) -> dict:
    """Bind already-written sheets; write canonical manifest only after isolation."""
    root = root.resolve()
    packet = normalize_packet_directory(root, packet)
    private = private_root or root / "src/tinymath/data/param"
    doc = build_review_manifest(
        root,
        private,
        read_cli_settings(root, seed),
        packet_directory=packet.relative_to(root).as_posix(),
    )
    for key, filename in (
        ("random", "twenty_questions.csv"),
        ("supplementary_nonrandom", "supplementary_NON_RANDOM.csv"),
    ):
        file = safe_path(packet, filename)
        raw = file.read_bytes()
        entries = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))
        doc["exports"]["sheets"][key] = {
            "relative_path": filename,
            "rows": len(entries),
            "sha256": sha256(file),
        }
    doc["status"] = doc["exports"]["status"] = "complete"
    framework.assert_private_isolation(root / "src/tinymath")
    path = packet / "review_manifest.json"
    if path.exists():
        raise FileExistsError("Preserve existing review manifest")
    path.write_bytes(canonical_bytes(doc))
    verify_review_manifest(root, path, seed=seed, private_root=private)
    return doc


def supplementary_rows(private: Path, settings: PacketSettings, random_ids):
    """Choose at most 12 existing eligible rows, deterministically by ID/rule."""
    dev, test, rows = population(private, settings)
    by_id = {row["id"]: row for row in rows}
    eligible = sorted(set(by_id) - set(random_ids))
    slots_by_id, kinds = {}, {}
    for directory in ("templates_dev", "templates_test"):
        for file in (private / directory).glob("*.py"):
            for node in ast.walk(ast.parse(file.read_text())):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "draft"
                ):
                    kinds[node.args[0].value] = node.args[2].value
    for split, catalog, n in (
        ("dev", dev, settings.dev_count),
        ("test", test, settings.test_count),
    ):
        for template in catalog:
            wanted = {
                row["question"]: row["id"]
                for row in rows
                if row["template_id"] == template.template_id
            }
            rng = random.Random(
                framework.template_seed(template.template_id, settings.seed_base, split)
            )
            for _ in range(max(1000, n * 100)):
                slots = template.sampler(rng)
                question = template.text.format(**slots).strip()
                if question in wanted:
                    slots_by_id[wanted.pop(question)] = slots
                if not wanted:
                    break
            if wanted:
                raise ValueError("Supplementary slot replay differs")
    templates = {template.template_id: template for template in dev + test}
    selected, rules, unavailable = [], {}, []

    def pick(rule, candidates):
        candidates = sorted(candidates)
        if not candidates:
            unavailable.append(rule)
            return
        chosen = next((item for item in selected if item in candidates), candidates[0])
        if chosen not in selected:
            selected.append(chosen)
        rules.setdefault(chosen, []).append(rule)

    units = [item for item in eligible if by_id[item]["topic"] == "unit_conversion"]
    for item in units[:2]:
        selected.append(item)
        rules[item] = ["two smallest eligible unit_conversion IDs"]
    if len(units) < 2:
        unavailable.append("two unit_conversion instances")
    topic_counts = Counter(by_id[item]["topic"] for item in random_ids)
    for topic in sorted({row["topic"] for row in rows}):
        if topic_counts[topic] < 3:
            pick(
                "underrepresented topic: " + topic,
                [item for item in eligible if by_id[item]["topic"] == topic],
            )
    singular = []
    for item in eligible:
        template = templates[by_id[item]["template_id"]]
        fields = {name for _, name, _, _ in string.Formatter().parse(template.text) if name}
        if any(name in fields and slots_by_id[item][name] == 1 for name in ("c", "d", "e")):
            singular.append(item)
    pick("rendered c/d/e count equals 1", singular)
    remaining = [item for item in eligible if kinds[by_id[item]["template_id"]] == "remaining"]
    if remaining:
        maximum = max(slots_by_id[item]["c"] for item in remaining)
        pick(
            "largest available remaining c; ID tie-break",
            [item for item in remaining if slots_by_id[item]["c"] == maximum],
        )
    else:
        unavailable.append("remaining boundary")
    elapsed = [item for item in eligible if kinds[by_id[item]["template_id"]] == "elapsed"]
    if elapsed:
        minimum = min(slots_by_id[item]["end"] - slots_by_id[item]["start"] for item in elapsed)
        pick(
            "smallest available elapsed time; ID tie-break",
            [
                item
                for item in elapsed
                if slots_by_id[item]["end"] - slots_by_id[item]["start"] == minimum
            ],
        )
    else:
        unavailable.append("elapsed boundary")
    pick(
        "sessions b=2",
        [
            item
            for item in eligible
            if kinds[by_id[item]["template_id"]] == "sessions" and slots_by_id[item]["b"] == 2
        ],
    )
    if len(selected) > 12:
        raise ValueError("Supplementary cap exceeded")
    return [by_id[item] for item in selected], {
        "rules_by_id": rules,
        "unavailable": unavailable,
        "selection_policy": (
            "exclude random IDs; lexicographic ID order; reuse selected rows "
            "satisfying a rule; metric extrema over eligible existing rows, "
            "ties by ID"
        ),
    }


def finish_review_packet(root: Path, packet: Path, seed: int, *, private_root=None):
    """CLI integration after the unchanged random-sheet sampling loop."""
    root = root.resolve()
    packet = normalize_packet_directory(root, packet)
    private = private_root or root / "src/tinymath/data/param"
    settings = read_cli_settings(root, seed)
    random_rows = list(
        csv.DictReader(io.StringIO((packet / "twenty_questions.csv").read_text(), newline=""))
    )
    extra, _ = supplementary_rows(private, settings, [row["id"] for row in random_rows])
    file = packet / "supplementary_NON_RANDOM.csv"
    if file.exists():
        raise FileExistsError("Preserve existing supplementary sheet")
    framework.assert_private_isolation(root / "src/tinymath")
    file.write_bytes(sheet_bytes(extra))
    return complete_manifest(root, packet, seed=seed, private_root=private)
