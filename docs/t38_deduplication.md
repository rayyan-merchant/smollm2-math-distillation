# T3.8 verified-branch deduplication

`tinymath.data.dedup.deduplicate(pool, cfg, *, branch, seed=0, encode_fn=None)`
returns `(kept, removed, report)`. `cfg` is the existing decontamination `Config`.
This is a library stage for the later pool builders, not a new pool export command.

The verified branch requires `verified is True`, unique nonempty string IDs and
nonempty problem text. Verification itself remains T3.6 and must use the accepted
HO-07 scorer. This function does not verify answers or replace that prerequisite.
The raw branch passes rows through without embedding or removal.

Duplicate edges use the same problem-text normalization, real five-word-shingle
MinHash candidate index and exact Jaccard, and pinned CPU embedding implementation
as D8. Automatic edges are normalized exact equality, Jaccard at least 0.8, or
cosine at least 0.95 together with number-masked exact equality. Review-only
similarities (including cosine at least 0.90 without the automatic guard) are
counted as diagnostics; they do not merge clusters. No D8 threshold is changed.
These within-pool diagnostics do not adjudicate held-out contamination or H17.

Each connected component retains one randomly chosen member, using a local seeded
RNG over stable ID ordering. Transitive components retain one member even if its
endpoints do not directly match. Selection is independent of input ordering; the
returned kept and removed rows each preserve their input order. Inputs are not
modified. The choice does not favor the first or shortest completion.

The text-free report records cluster member IDs and survivor, matching methods
and scores for automatic pairs, and each removal's method and `via_id`. Removal
attribution follows a deterministic spanning tree rooted at the survivor. The
three method counts are disjoint and sum to total removals; `via_id` identifies
the actual edge when a removal is connected transitively rather than directly
to the survivor. Raw question text, completions and gold are not copied into logs.

Production embeddings use the existing immutable model revision and cache.
Tests inject synthetic embeddings, exercising the genuine normalization/shingle
index and all three matching methods without downloading weights or reading data.
The production cache-routing test is a mock contract check, not a live embedding
or production-pool quality result. No locked split, finalized pool, review decision
or benchmark result is modified by implementing this module.
