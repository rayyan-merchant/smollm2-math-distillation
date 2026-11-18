"""Test isolation with synthetic files only; never read real held-out data."""

import ast
import re
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from tinymath.data import loaders
from tinymath.utils.io import write_jsonl

ROOT = Path(__file__).resolve().parents[1]
HELDOUT = ("gsm8k_test", "math500", "param_test")
PINS = {
    "schema_version": 1,
    "datasets": {
        "gsm8k": {"id": "openai/gsm8k", "sha": "a" * 40, "date": "2026-11-12T00:00:00Z"},
        "math500": {
            "id": "HuggingFaceH4/MATH-500", "sha": "b" * 40, "date": "2026-11-12T00:00:00Z",
        },
    },
}


@pytest.fixture
def repository(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYMATH_ROOT", str(tmp_path))
    monkeypatch.delenv("TINYMATH_FINAL", raising=False)
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/revisions.yaml").write_text(yaml.safe_dump(PINS))
    for name, (relative, _) in loaders._SPLITS.items():
        write_jsonl(tmp_path / relative, [{
            "id": f"{name}_0", "question": "How much is 2 plus 3?",
            "solution": "2 + 3 = 5", "gold_answer": "5",
        }])
    write_jsonl(tmp_path / "data/param/param_heldout_questions.jsonl", [
        {"id": "param_dev_0", "question": "Synthetic development question?"},
        {"id": "param_test_0", "question": "Synthetic test question?"},
    ])
    return tmp_path


@pytest.mark.parametrize("name", HELDOUT)
@pytest.mark.parametrize("final,environment", [
    (False, None), (False, "1"), (True, None), (True, "0"), (True, "true"),
])
def test_heldout_answers_require_both_opt_ins(repository, monkeypatch, name, final, environment):
    if environment is not None:
        monkeypatch.setenv("TINYMATH_FINAL", environment)
    reader = Mock(side_effect=AssertionError("locked request must not open data"))
    monkeypatch.setattr(loaders, "read_jsonl", reader)
    revision_reader = Mock(side_effect=AssertionError("locked request must not read pins"))
    monkeypatch.setattr(loaders, "load_yaml", revision_reader)
    with pytest.raises(PermissionError, match="locked"):
        loaders.load_split(name, final=final)
    reader.assert_not_called()
    revision_reader.assert_not_called()


@pytest.mark.parametrize("name", HELDOUT)
def test_final_access_works_with_both_opt_ins(repository, monkeypatch, name):
    monkeypatch.setenv("TINYMATH_FINAL", "1")
    assert loaders.load_split(name, final=True)[0]["gold_answer"] == "5"


@pytest.mark.parametrize("name", ("gsm8k_train", "gsm8k_val", "param_dev"))
def test_development_splits_are_available_without_final_access(repository, name):
    assert loaders.load_split(name)[0]["id"] == f"{name}_0"


@pytest.mark.parametrize("name", ["train", "../gsm8k_test", "", None, []])
def test_unknown_names_are_rejected_before_io(monkeypatch, name):
    reader = Mock()
    monkeypatch.setattr(loaders, "read_jsonl", reader)
    with pytest.raises(ValueError, match="Unknown split"):
        loaders.load_split(name)
    reader.assert_not_called()


@pytest.mark.parametrize("final", [1, "true", None])
def test_final_flag_is_not_coerced(repository, monkeypatch, final):
    monkeypatch.setenv("TINYMATH_FINAL", "1")
    with pytest.raises(TypeError, match="bool"):
        loaders.load_split("gsm8k_test", final=final)


@pytest.mark.parametrize("dataset,name", [("gsm8k", "gsm8k_train"), ("math500", "math500")])
@pytest.mark.parametrize("mutation", [
    "file", "schema", "datasets", "entry", "id", "sha", "mutable", "date", "timezone",
])
def test_real_loader_rejects_bad_pins_before_data_access(
    repository, monkeypatch, dataset, name, mutation,
):
    config = deepcopy(PINS)
    path = repository / "configs/revisions.yaml"
    if mutation == "file":
        path.unlink()
    else:
        if mutation == "schema":
            config["schema_version"] = 2
        elif mutation == "datasets":
            del config["datasets"]
        elif mutation == "entry":
            del config["datasets"][dataset]
        elif mutation == "id":
            config["datasets"][dataset]["id"] = "other/dataset"
        elif mutation == "sha":
            del config["datasets"][dataset]["sha"]
        elif mutation == "mutable":
            config["datasets"][dataset]["sha"] = "main"
        elif mutation == "date":
            config["datasets"][dataset]["date"] = "invalid"
        else:
            config["datasets"][dataset]["date"] = "2026-11-12"
        path.write_text(yaml.safe_dump(config))
    monkeypatch.setenv("TINYMATH_FINAL", "1")
    reader = Mock(side_effect=AssertionError("invalid pins must fail before data access"))
    monkeypatch.setattr(loaders, "read_jsonl", reader)
    with pytest.raises((ValueError, FileNotFoundError)):
        loaders.load_split(name, final=True)
    reader.assert_not_called()


def test_real_loader_passes_the_configured_sha_to_its_reader(repository, monkeypatch):
    reader = Mock(wraps=loaders._read_records)
    monkeypatch.setattr(loaders, "_read_records", reader)
    loaders.load_split("gsm8k_val")
    reader.assert_called_once_with(
        repository / "data/splits/gsm8k_val.jsonl", revision=PINS["datasets"]["gsm8k"]["sha"],
    )


def test_missing_export_is_not_downloaded_or_replaced(repository):
    (repository / "data/splits/gsm8k_train.jsonl").unlink()
    with pytest.raises(FileNotFoundError):
        loaders.load_split("gsm8k_train")


@pytest.mark.parametrize("change", ["question", "id", "gold_answer", "solution", "duplicate"])
def test_invalid_split_records_are_rejected(repository, change):
    path = repository / "data/splits/gsm8k_train.jsonl"
    row = {"id": "train_0", "question": "Synthetic?", "gold_answer": "2", "solution": "1+1=2"}
    rows = [row]
    if change == "duplicate":
        rows.append(dict(row))
    else:
        row[change] = ""
    write_jsonl(path, rows)
    with pytest.raises(ValueError):
        loaders.load_split("gsm8k_train")


def test_decontamination_gets_questions_only_and_never_reads_private_param_data(
    repository, monkeypatch,
):
    for name in ("param_dev", "param_test"):
        (repository / loaders._SPLITS[name][0]).unlink()
    reader = Mock(wraps=loaders.read_jsonl)
    monkeypatch.setattr(loaders, "read_jsonl", reader)
    result = loaders.load_heldout_questions()
    assert set(result) == {"gsm8k_val", "gsm8k_test", "math500", "param_dev", "param_test"}
    assert all(set(row) == {"id", "question"} for rows in result.values() for row in rows)
    assert result["param_dev"][0]["id"] == "param_dev_0"
    assert result["param_test"][0]["id"] == "param_test_0"
    assert len(reader.call_args_list) == 4
    assert all("templates" not in str(call.args[0]) for call in reader.call_args_list)


@pytest.mark.parametrize("row", [
    {"id": "param_test_0", "question": "Synthetic?", "gold_answer": "5"},
    {"id": "unknown_0", "question": "Synthetic?"},
])
def test_parameterized_question_export_rejects_gold_or_ambiguous_ids(repository, row):
    write_jsonl(repository / "data/param/param_heldout_questions.jsonl", [row])
    with pytest.raises(ValueError):
        loaders.load_heldout_questions()


def test_missing_question_export_does_not_fall_back_to_gold_files(repository):
    (repository / "data/param/param_heldout_questions.jsonl").unlink()
    with pytest.raises(FileNotFoundError):
        loaders.load_heldout_questions()


def source_access_violations(source_root):
    """Text guard required by T0.4, plus AST detection of data imports."""
    violations = []
    allowed = {"tinymath/data/loaders.py", "tinymath/eval/final_eval.py"}
    prohibited = re.compile(
        r"gsm8k_test\.jsonl|math500\.jsonl|param_test\.jsonl|\bfinal\s*=\s*True"
    )
    for path in sorted(source_root.rglob("*.py")):
        relative = path.relative_to(source_root).as_posix()
        source = path.read_text(encoding="utf-8")
        guarded_source = source
        if relative == "tinymath/data/splits.py":
            # CLAUDE.md permits raw GSM8K export preparation before the split lock.
            # Other held-out sources and final=True remain prohibited here.
            guarded_source = guarded_source.replace("gsm8k_test.jsonl", "")
        if relative not in allowed and prohibited.search(guarded_source):
            violations.append(f"{relative}: direct held-out filename or final access")
        if relative.startswith("tinymath/agent/"):
            for node in ast.walk(ast.parse(source)):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    if node.level:
                        package = relative.removesuffix(".py").split("/")[:-1]
                        module = ".".join(package[:len(package) - node.level + 1] + [module])
                        module = module.rstrip(".")
                    modules = [module] + [f"{module}.{alias.name}" for alias in node.names]
                if any(module == "tinymath.data" or module.startswith("tinymath.data.")
                       for module in modules):
                    violations.append(f"{relative}: agent imports data")
    return violations


def test_source_cannot_bypass_the_test_loader():
    assert source_access_violations(ROOT / "src") == []


@pytest.mark.parametrize("source,permitted", [
    ('PATH = "gsm8k_test.jsonl"', True),
    ('PATH = "math500.jsonl"', False),
    ('PATH = "param_test.jsonl"', False),
    ('load_split("gsm8k_test", final=True)', False),
])
def test_preparation_exception_is_limited_to_gsm8k_export(tmp_path, source, permitted):
    path = tmp_path / "tinymath/data/splits.py"
    path.parent.mkdir(parents=True)
    path.write_text(source)
    assert (source_access_violations(tmp_path) == []) == permitted


@pytest.mark.parametrize("source", [
    'PATH = "gsm8k_test.jsonl"', 'PATH = "math500.jsonl"', 'PATH = "param_test.jsonl"',
    "load_split(name, final = True)", "import tinymath.data.loaders as data",
    "from tinymath.data import loaders", "from tinymath import data",
    "from ..data import loaders", "from .. import data",
])
def test_source_guard_detects_forbidden_access(tmp_path, source):
    path = tmp_path / "tinymath/agent/example.py"
    path.parent.mkdir(parents=True)
    path.write_text(source)
    assert source_access_violations(tmp_path)
