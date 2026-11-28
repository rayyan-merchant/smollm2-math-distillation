"""Hash installed inference source without importing engines or constructing models."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

TARGETS = {
    "hf": ("transformers", "5.20.2", ["transformers/generation/utils.py"]),
    "vllm": (
        "vllm",
        "0.33.0",
        [
            "vllm/envs.py",
            "vllm/v1/engine/core_client.py",
            "vllm/v1/engine/input_processor.py",
            "vllm/v1/engine/llm_engine.py",
        ],
    ),
}


def capture(stack):
    package, expected, paths = TARGETS[stack]
    result = {
        "stack": stack,
        "package": package,
        "expected_version": expected,
        "installed_version": None,
        "files": {},
        "runtime_accessor_verified": False,
        "model_constructed": False,
        "status": "INCOMPLETE",
    }
    try:
        distribution = importlib.metadata.distribution(package)
    except importlib.metadata.PackageNotFoundError:
        result["reason"] = "package not installed; do not substitute upstream hashes"
        return result
    result["installed_version"] = distribution.version
    for name in paths:
        path = Path(distribution.locate_file(name))
        if path.is_file():
            result["files"][name] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }
        else:
            result["files"][name] = {"sha256": None, "reason": "source file missing"}
    if distribution.version == expected and all(x.get("sha256") for x in result["files"].values()):
        result["status"] = "SOURCE_CAPTURED_REVIEW_REQUIRED"
    else:
        result["reason"] = "version mismatch or missing source; review before instrumentation"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", choices=list(TARGETS), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = capture(args.stack)
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    raise SystemExit(0 if result["status"] == "SOURCE_CAPTURED_REVIEW_REQUIRED" else 2)


if __name__ == "__main__":
    main()
