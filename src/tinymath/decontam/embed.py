"""CPU embeddings with content-addressed, non-pickle cache files."""

import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np


def cached_embeddings(texts, model, revision, cache_dir, *, encode_fn=None):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("embedding model requires an immutable revision SHA")
    identity = json.dumps([model, revision, texts], ensure_ascii=False).encode("utf-8")
    # Synthetic/injected encoders must never populate a production model cache.
    mode = "injected" if encode_fn is not None else "sentence-transformers"
    key = hashlib.sha256(mode.encode() + identity).hexdigest()
    directory = Path(cache_dir) / mode
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{key}.npy"
    if path.exists():
        values = np.load(path, allow_pickle=False)
    else:
        if encode_fn is None:
            from sentence_transformers import SentenceTransformer

            encoder = SentenceTransformer(
                model, revision=revision, device="cpu", trust_remote_code=False
            )
            values = encoder.encode(
                texts,
                batch_size=32,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        else:
            values = encode_fn(texts)
        values = _validate(values, len(texts))
        temporary = None
        try:
            with NamedTemporaryFile(dir=directory, suffix=".npy", delete=False) as stream:
                temporary = Path(stream.name)
                np.save(stream, values, allow_pickle=False)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return _validate(values, len(texts))


def _validate(values, n):
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 2 or len(values) != n or not np.isfinite(values).all():
        raise ValueError("invalid embedding matrix")
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    if (norms == 0).any():
        raise ValueError("zero embedding vector")
    return values / norms
