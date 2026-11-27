"""D8 text normalization: preserve numbers; never inspect held-out answers."""

import re
import unicodedata


def _text(text: str, mask_numbers: bool) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\d+(?:[.,]\d+)*", " num ", text) if mask_numbers else text


def normalize(text: str, *, mask_numbers: bool = False) -> str:
    return "".join(c for c in _text(text, mask_numbers) if c.isalnum())


def words(text: str, *, mask_numbers: bool = False) -> tuple[str, ...]:
    return tuple(re.findall(r"[^\W_]+", _text(text, mask_numbers), flags=re.UNICODE))
