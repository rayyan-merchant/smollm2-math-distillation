"""Export the pinned benchmark files and a bounded OpenMathInstruct-2 sample."""

import argparse
from collections import Counter
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import pyarrow.parquet as parquet
import yaml

from tinymath.utils.io import write_jsonl
from tinymath.utils.manifest import write_manifest


def download(pin, relative_path, directory, cache):
    url = f"https://huggingface.co/datasets/{pin['id']}/resolve/{pin['sha']}/{relative_path}"
    destination = directory / Path(relative_path).name
    cached = cache / destination.name if cache is not None else None
    if cached is not None and cached.is_file():
        return cached
    with urlopen(url, timeout=90) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)
    return destination


class RemoteParquet(io.RawIOBase):
    """Read only the Parquet metadata and data ranges requested by Arrow."""

    def __init__(self, url):
        self.url = url
        self.position = 0
        with self.request("bytes=-1") as response:
            self.size = int(response.headers["Content-Range"].rsplit("/", 1)[1])

    def request(self, byte_range):
        response = urlopen(Request(self.url, headers={"Range": byte_range}), timeout=45)
        if response.status != 206:
            response.close()
            raise OSError("The dataset host did not honor the requested byte range")
        return response

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        if base + offset < 0:
            raise ValueError("Negative byte offset")
        self.position = base + offset
        return self.position

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.position + size, self.size)
        if end <= self.position:
            return b""
        with self.request(f"bytes={self.position}-{end - 1}") as response:
            data = response.read()
        if len(data) != end - self.position:
            raise OSError("Incomplete dataset byte range")
        self.position = end
        return data


def run(config, out, cache=None):
    pins = yaml.safe_load(config.read_text(encoding="utf-8"))["datasets"]
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        for split, expected in (("train", 7473), ("test", 1319)):
            path = download(pins["gsm8k"], f"main/{split}-00000-of-00001.parquet", directory, cache)
            rows = parquet.read_table(path).to_pylist()
            if len(rows) != expected or set(rows[0]) != {"question", "answer"}:
                raise ValueError(f"Unexpected GSM8K {split} size or schema")
            write_jsonl(out / f"gsm8k_{split}.jsonl", rows)
            print(f"GSM8K {split}: {len(rows)}", flush=True)

        path = download(pins["math500"], "test.jsonl", directory, cache)
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        print(f"MATH-500: {len(rows)}; columns {sorted(rows[0])}", flush=True)
        if len(rows) != 500 or not {"problem", "answer", "unique_id"} <= rows[0].keys():
            raise ValueError("Unexpected MATH-500 size or schema")
        write_jsonl(
            out / "math500.jsonl",
            ({"id": row["unique_id"], "question": row["problem"], "gold_answer": row["answer"]} for row in rows),
        )

        pin = pins["omi2"]
        url = f"https://huggingface.co/api/datasets/{pin['id']}/revision/{pin['sha']}"
        with urlopen(url, timeout=30) as response:
            siblings = json.load(response)["siblings"]
        shards = sorted(item["rfilename"] for item in siblings if item["rfilename"].endswith(".parquet"))
        print("OMI-2 splits:", sorted({Path(shard).name.split("-")[0] for shard in shards}), flush=True)
        shard = next(shard for shard in shards if Path(shard).name.startswith("train_1M-"))
        print(f"Reading OMI-2 shard {shard}", flush=True)
        shard_url = f"https://huggingface.co/datasets/{pin['id']}/resolve/{pin['sha']}/{shard}?download=true"
        table = parquet.ParquetFile(RemoteParquet(shard_url))
        columns = set(table.schema_arrow.names)
        if columns != {"problem", "generated_solution", "expected_answer", "problem_source"}:
            raise ValueError(f"Unexpected OMI-2 columns: {sorted(columns)}")
        sample = next(table.iter_batches(batch_size=10000)).to_pylist()
        print(f"OMI-2 columns: {sorted(columns)}", flush=True)
        print(f"OMI-2 sample sources: {dict(Counter(row['problem_source'] for row in sample))}", flush=True)
        rows = [row for row in sample if row["problem_source"].lower().startswith("gsm8k")]
        if not rows:
            raise ValueError("No GSM8K rows found in the selected OMI-2 shard")
        write_jsonl(out / "omi2.jsonl", rows)
        print(f"OMI-2 GSM8K rows: {len(rows)}", flush=True)

    (out / "sources.json").write_text(
        json.dumps({"pins": pins, "omi2_shard": shard, "omi2_sample_rows": len(sample)}, indent=2) + "\n", encoding="utf-8"
    )
    print(write_manifest(out), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/revisions.yaml"))
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    run(args.config, args.out, args.cache)
