"""LSH retrieves candidates; exact shingle Jaccard determines D8 actions."""

from collections import defaultdict

from datasketch import MinHash, MinHashLSH

from tinymath.decontam.ngram import shingles


class ShingleIndex:
    def __init__(self, texts: list[str], *, mask_numbers: bool = False):
        self.mask_numbers = mask_numbers
        self.sets = [shingles(t, 5, mask_numbers=mask_numbers) for t in texts]
        self.lsh = MinHashLSH(threshold=0.7, num_perm=128)
        # Exact inverted retrieval supplements probabilistic LSH so >=.7 pairs
        # cannot be lost to LSH false negatives. Empty shingle sets never match.
        self.postings = defaultdict(set)
        for i, grams in enumerate(self.sets):
            if grams:
                self.lsh.insert(str(i), self.signature(grams))
                for gram in grams:
                    self.postings[gram].add(i)

    @staticmethod
    def signature(grams):
        signature = MinHash(num_perm=128, seed=42)
        for gram in sorted(grams):
            signature.update(" ".join(gram).encode("utf-8"))
        return signature

    def query(self, text: str) -> dict[int, float]:
        grams = shingles(text, 5, mask_numbers=self.mask_numbers)
        if not grams:
            return {}
        candidates = {int(i) for i in self.lsh.query(self.signature(grams))}
        for gram in grams:
            candidates.update(self.postings.get(gram, ()))
        scores = {}
        for i in sorted(candidates):
            other = self.sets[i]
            score = len(grams & other) / len(grams | other)
            if score >= 0.7:
                scores[i] = score
        return scores
