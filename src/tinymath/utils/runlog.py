"""Per-run evidence and an atomic, idempotent CSV index."""

import csv
import io
import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tinymath.utils.io import atomic_write_text


@dataclass(frozen=True)
class RunLog:
    config_id: str
    run_id: str
    seed: int
    git_commit: str
    library_versions: dict[str, str]
    model_revisions: dict[str, str]
    dataset_revisions: dict[str, str]
    data_manifest_hash: str
    source_sample_count: int | None = None
    unique_problem_count: int | None = None
    trained_tokens: int | None = None
    lr: float | None = None
    batch_size: int | None = None
    epochs: int | None = None
    max_length: int | None = None
    gpu_type: str | None = None
    gpu_hours: float | None = None
    wall_time_s: float | None = None
    validation_metrics: list[dict[str, Any]] = field(default_factory=list)
    output_dir: str | None = None

    def write(self, root: str | Path = ".") -> Path:
        """Retry an identical run safely; reject a changed record under the same id.

        The JSON is authoritative. If CSV replacement fails, retrying repairs the
        index from the same JSON. A lock rejects competing writers explicitly;
        a lock left by a killed process needs human inspection before removal.
        """
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", self.run_id):
            raise ValueError("run_id must be a safe filename identifier")
        record = asdict(self)
        encoded = json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n"
        results = Path(root) / "results"
        results.mkdir(parents=True, exist_ok=True)
        lock = results / ".runlog.lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as error:
            message = f"Another run-log writer holds {lock}; retry after inspection"
            raise RuntimeError(message) from error
        try:
            os.close(fd)
            return self._write_locked(results, record, encoded)
        finally:
            lock.unlink()

    def _write_locked(self, results: Path, record: dict[str, Any], encoded: str) -> Path:
        destination = results / "runs" / f"{self.run_id}.json"
        if destination.exists() and json.loads(destination.read_text(encoding="utf-8")) != record:
            raise ValueError(f"run_id {self.run_id} already has different JSON evidence")
        row = {
            key: json.dumps(value, sort_keys=True, allow_nan=False)
            if isinstance(value, (dict, list)) else "" if value is None else str(value)
            for key, value in record.items()
        }
        index = results / "results.csv"
        rows = []
        if index.exists():
            with index.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                if reader.fieldnames != list(row):
                    raise ValueError("results.csv has a different run-log schema")
                rows = list(reader)
        matches = [r for r in rows if r["run_id"] == self.run_id]
        if len(matches) > 1 or (matches and matches[0] != row):
            raise ValueError(f"run_id {self.run_id} already has different CSV evidence")
        if not destination.exists():
            atomic_write_text(destination, encoded)
        if not matches:
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=list(row), lineterminator="\n")
            writer.writeheader()
            writer.writerows([*rows, row])
            atomic_write_text(index, buffer.getvalue())
        return destination
