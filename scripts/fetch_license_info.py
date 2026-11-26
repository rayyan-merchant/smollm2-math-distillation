"""Collect pinned Hub cards and license metadata for human H2 review."""

import argparse
import hashlib
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def pinned_sources(path):
    pins = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sources = []
    for section, kind in (("models", "model"), ("datasets", "dataset")):
        for name, item in pins[section].items():
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
                raise ValueError("Invalid source label")
            if not re.fullmatch(r"[a-f0-9]{40}", item["sha"]):
                raise ValueError("License collection requires immutable revision pins")
            sources.append((name, kind, item["id"], item["sha"]))
    return sources


def fetch_source(api, download, source, output):
    name, kind, repo, revision = source
    info = api.repo_info(repo, repo_type=kind, revision=revision)
    if info.sha != revision:
        raise ValueError("Hub metadata revision differs from the pin")
    names = [item.rfilename for item in info.siblings]
    cards = [name for name in names if name.lower() == "readme.md"]
    if len(cards) != 1:
        raise ValueError(f"{repo}: expected one root README.md")
    files = cards + [name for name in names if re.fullmatch(
        r"(?:LICENSE|LICENCE|NOTICE)(?:[._-][A-Za-z0-9_.-]+)?", name, re.I,
    )]
    destination = Path(output) / name
    # Preserve earlier receipts. Use a fresh directory for a new collection.
    if destination.exists():
        raise FileExistsError(destination)
    payloads = {}
    for filename in files:
        local = download(repo, filename, repo_type=kind, revision=revision)
        payloads[filename] = Path(local).read_bytes()
    card = info.card_data
    card = card.to_dict() if card is not None else {}
    records = [{"path": filename, "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
               for filename, data in sorted(payloads.items())]
    metadata = {
        "repository": repo, "repo_type": kind, "revision": revision,
        "card_url": f"https://huggingface.co/{'datasets/' if kind == 'dataset' else ''}"
                    f"{repo}/blob/{revision}/{cards[0]}",
        "license_fields": {key: card.get(key) for key in
                           ("license", "license_name", "license_link")},
        "files": records, "scope": "Raw source material for human H2 review",
    }
    destination.mkdir(parents=True)
    for filename, data in payloads.items():
        (destination / filename).write_bytes(data)
    encoded = json.dumps(metadata, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    (destination / "metadata.json").write_bytes(encoded.encode("utf-8"))
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins", type=Path, default=ROOT / "configs/revisions.yaml")
    parser.add_argument("--out", type=Path, default=ROOT / "docs/licenses_raw")
    args = parser.parse_args()
    sources = pinned_sources(args.pins)
    from huggingface_hub import HfApi, hf_hub_download

    api = HfApi()
    for source in sources:
        result = fetch_source(api, hf_hub_download, source, args.out)
        print(f"Saved {result['repo_type']} {result['repository']} at {result['revision']}")


if __name__ == "__main__":
    main()
