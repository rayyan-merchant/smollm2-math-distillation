#!/usr/bin/env python3
"""Build the source-bound, CPU-only current-scope demo notebook."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def markdown(source: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def code(source: str) -> dict:
    return {
        "cell_type": "code", "execution_count": None, "metadata": {},
        "outputs": [], "source": source.splitlines(keepends=True),
    }


def build_notebook() -> dict:
    cells = [
        markdown("""# TinyMath current-scope demo\n\nThis CPU notebook displays only committed, source-bound aggregate evidence. It does not load model weights, generate answers, access validation/test rows, call an API, or use a GPU. It is a reproducibility/status demo, not an interactive inference demonstration.\n\nThe trained-checkpoint and verifier demo remains unavailable until the required checkpoint and T6.4 evidence handoffs exist. Missing checkpoints are reported without download attempts or fabricated examples. TinyMath models are experimental and not suitable for high-stakes use.\n"""),
        code("""from pathlib import Path\nimport json\nimport os\nimport re\nimport subprocess\nimport sys\n\nROOT = Path(os.environ.get(\"TINYMATH_ROOT\", Path.cwd())).resolve()\nEXPECTED_COMMIT = os.environ.get(\"TINYMATH_SOURCE_COMMIT\", \"\")\nif not (ROOT / \"pyproject.toml\").is_file():\n    raise RuntimeError(\"Set TINYMATH_ROOT to the TinyMath source checkout.\")\nif not re.fullmatch(r\"[0-9a-f]{40}\", EXPECTED_COMMIT):\n    raise RuntimeError(\"Set TINYMATH_SOURCE_COMMIT to the exact approved source commit.\")\nactual = subprocess.run(\n    [\"git\", \"-C\", str(ROOT), \"rev-parse\", \"HEAD\"],\n    check=True, capture_output=True, text=True,\n).stdout.strip()\nif actual != EXPECTED_COMMIT:\n    raise RuntimeError(f\"Source mismatch: {actual} != {EXPECTED_COMMIT}\")\ndirty = subprocess.run(\n    [\"git\", \"-C\", str(ROOT), \"status\", \"--porcelain\", \"--untracked-files=no\"],\n    check=True, capture_output=True, text=True,\n).stdout.strip()\nif dirty:\n    raise RuntimeError(\"Run from the exact source checkout with no modified tracked files.\")\nsys.path.insert(0, str(ROOT / \"src\"))\nprint(\"Verified source commit:\", actual)\n"""),
        code("""from tinymath.demo import load_validation_results\n\nbaselines = load_validation_results(ROOT)\nif len(baselines) != 4:\n    raise RuntimeError(f\"Expected four committed T2.8 conditions, found {len(baselines)}.\")\nprint(\"Validation baseline aggregates (500 questions per condition):\")\nfor row in baselines:\n    print(\n        f\"{row['condition']}: {row['correct']}/{row['n']} correct; \"\n        f\"accuracy={row['accuracy']:.1%}; valid numeric={row['valid_numeric']}/{row['n']}\"\n    )\n"""),
        code("""from tinymath.demo import load_teacher_pilot\n\npilot = load_teacher_pilot(ROOT)\nif pilot is None:\n    print(\"Teacher pilot aggregate report is not present.\")\nelse:\n    print(\"Committed teacher-pilot aggregate (not full-generation evidence):\")\n    for key, value in pilot.items():\n        print(f\"{key}: {value}\")\n"""),
        code("""from tinymath.demo import load_wsp_results\n\nwsp = load_wsp_results(ROOT)\nif wsp is None:\n    print(\"WSP calibration aggregates are not present.\")\nelse:\n    print(\"CPU calibration only; no WSP validation or final-test results:\")\n    for row in wsp:\n        print(\n            f\"{row['condition']}: {row['correct']}/50 correct; \"\n            f\"repeated={row['repeated']}; truncated={row['truncated']}; \"\n            f\"mean tokens={row['mean_output_tokens']}\"\n        )\n"""),
        code("""from tinymath.demo import model_source\n\nfor label in (\"Human SFT (V2)\", \"Raw Luna distillation (V3b)\"):\n    checkpoint = model_source(ROOT, label)\n    if checkpoint is None:\n        print(f\"{label}: checkpoint unavailable; skipping model load and inference.\")\n    else:\n        print(f\"{label}: checkpoint path configured at {checkpoint}; this evidence-only notebook does not load it.\")\n"""),
        markdown("""## Current limitation\n\nNo curated verifier examples are included: the required T6.4 evidence and trained checkpoints are not available in this checkout. The notebook deliberately does not invent questions, predictions, verifier outcomes, or model results. Once those accepted artifacts exist, the interactive CPU/GPU model demo can be completed from those source-bound records.\n"""),
    ]
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("demo.ipynb"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(build_notebook(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
