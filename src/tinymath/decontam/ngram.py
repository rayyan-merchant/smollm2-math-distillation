"""Exact word-shingle retrieval for shared phrases."""

from collections import defaultdict

from tinymath.decontam.normalize import words


def shingles(text: str, n: int, *, mask_numbers: bool = False) -> set[tuple[str, ...]]:
    tokens = words(text, mask_numbers=mask_numbers)
    return {tokens[i : i + n] for i in range(len(tokens) - n + 1)}


class NgramIndex:
    def __init__(self, texts: list[str], n: int = 8):
        self.n = n
        self.index = defaultdict(set)
        for i, text in enumerate(texts):
            for gram in shingles(text, n):
                self.index[gram].add(i)

    def query(self, text: str) -> dict[int, int]:
        counts = defaultdict(int)
        for gram in shingles(text, self.n):
            for i in self.index.get(gram, ()):
                counts[i] += 1
        return dict(counts)
