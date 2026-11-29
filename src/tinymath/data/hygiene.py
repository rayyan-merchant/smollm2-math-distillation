"""Pure T3.3 preparation helpers; accepted extraction is supplied by the caller."""

import re
import unicodedata
from collections import Counter


def repeated(text, *, line_threshold=3, ngram_words=8, ngram_threshold=5):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    words = text.split()
    grams = [tuple(words[i : i + ngram_words]) for i in range(len(words) - ngram_words + 1)]
    return any(n >= line_threshold for n in Counter(lines).values()) or any(
        n >= ngram_threshold for n in Counter(grams).values()
    )


def _boxes(text):
    values = []
    for match in re.finditer(r"\\boxed\s*\{", text):
        depth = 1
        end = match.end()
        while end < len(text) and depth:
            depth += (text[end] == "{") - (text[end] == "}")
            end += 1
        if depth == 0:
            values.append(text[match.end() : end - 1])
    return values


def hygiene(
    record, cap_tokens, *, extract_fn, equivalent_fn=lambda a, b: a == b, max_non_ascii_ratio=0.5
):
    if type(cap_tokens) is not int or cap_tokens < 1 or not 0 <= max_non_ascii_ratio <= 1:
        raise ValueError("explicit positive cap and language ratio in [0,1] required")
    text = record.get("solution")
    if not isinstance(text, str) or not text.strip():
        return False, "empty"
    extracted = extract_fn(text)
    if getattr(extracted, "answer", extracted) is None:
        return False, "no_answer"
    boxes = _boxes(text)
    if boxes and any(not equivalent_fn(boxes[0], value) for value in boxes[1:]):
        return False, "multiple_boxed"
    if re.search(r"<think>|<\|im_start\|>|assistant:", text, re.I):
        return False, "leaked_tags"
    if repeated(text):
        return False, "loop"
    letters = [ch for ch in text if unicodedata.category(ch).startswith("L")]
    if letters and sum(not ch.isascii() for ch in letters) / len(letters) > max_non_ascii_ratio:
        return False, "language_switch"
    count = record.get("n_completion_tokens")
    if type(count) is not int or count < 0:
        raise ValueError("measured pinned-student completion count required")
    if count > cap_tokens:
        return False, "too_long"
    return True, "kept"
