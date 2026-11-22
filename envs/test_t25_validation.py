"""Regression checks for the private acceptance worker's environment boundary."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


def test_bootstrap_tools_do_not_shadow_target_packages(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "t25_worker", Path(__file__).parent / "kaggle/t25-validation/run.py",
    )
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    tools = tmp_path / "tools"
    metadata = tools / "uv-99.0.dist-info"
    metadata.mkdir(parents=True)
    metadata.joinpath("METADATA").write_text(
        "Metadata-Version: 2.1\nName: uv\nVersion: 99.0\n",
    )
    monkeypatch.setenv("PYTHONPATH", str(tools))
    monkeypatch.setenv("PATH", os.environ["PATH"])
    worker.use_bootstrap_tools(tools)
    assert os.environ["PATH"].split(os.pathsep)[0] == str(tools / "bin")
    result = subprocess.run(
        [sys.executable, "-c", "import importlib.metadata as m; "
         "print(any(d.version == '99.0' and d.metadata['Name'] == 'uv' "
         "for d in m.distributions()))"],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout.strip() == "False"
