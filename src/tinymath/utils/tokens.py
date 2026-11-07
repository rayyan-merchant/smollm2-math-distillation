"""Completion-token accounting with an explicitly pinned student tokenizer."""

import re
from functools import lru_cache
from typing import Any

STUDENT_ID = "HuggingFaceTB/SmolLM2-360M-Instruct"
_active_revision: str | None = None


@lru_cache(maxsize=4)
def _load_tokenizer(revision: str) -> Any:
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(STUDENT_ID, revision=revision, trust_remote_code=False)


def get_student_tokenizer(revision: str) -> Any:
    """Load/select a student revision for subsequent count_tokens(text) calls."""
    if not isinstance(revision, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", revision):
        raise ValueError("revision must be a full, pinned model commit SHA")
    tokenizer = _load_tokenizer(revision)
    global _active_revision
    _active_revision = revision
    return tokenizer


def count_tokens(text: str, *, revision: str | None = None) -> int:
    """Count completion text only, without automatically adding special tokens."""
    selected = revision if revision is not None else _active_revision
    if selected is None:
        raise RuntimeError("Call get_student_tokenizer(revision) before counting tokens")
    tokenizer = get_student_tokenizer(selected)
    return len(tokenizer.encode(text, add_special_tokens=False))
