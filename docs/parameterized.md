# Parameterized framework (T2.9)

The public framework and synthetic fixture tests can be shared. Actual benchmark
template source, answer-generating helpers, review packets and gold stay on Rija's
machine, as required by agents/RIJA.md and CLAUDE.md. Only question-only exports
will be handed to Rayyan through HO-09 after H15 and task completion.

Local Git exclusions protect the actual templates_dev/, templates_test/ and
private_support.py paths under src/tinymath/data/param, plus data/param/review/
and the private output manifest. These exclusions live in .git/info/exclude;
they are deliberately local, rather than a governance change to .gitignore.
Do not force-add or upload those paths. A shared checkout contains no benchmark
catalog, so its private-catalog test is skipped by default.

## Shared API

`Template` contains the required id/topic/steps/text and sampler/solve/check
callbacks. Templates use plain named placeholders; attribute/index access,
format specifications and conversions are refused. The generator requires exact
Fractions, independently matching answers, positive results representable with
at most two decimal places, and unique rendered questions.

`generate(templates, n_per_template, seed_base, split)` returns the six declared
instance fields. It sorts by template ID, uses local RNGs and bounds attempts to
obtain unique instances. Dev template seeds are even and test seeds odd, making
the two seed namespaces disjoint for every base and template. Partition checks
also reject overlapping template IDs or identical template text. This does not
replace human review of semantic overlap between differently worded templates.

`question_only` accepts only the private instance schema, rejects cross-partition
question/ID duplicates, and emits exactly id and question. Export IDs contain no
template label. `assert_private_isolation` rejects private-template references
in teacher and pool source, including straightforward dynamic-import references.

## Private drafting evidence

The local drafts contain 10 dev templates and 34 test templates covering rates,
percent, ratios, unit conversion, multi-item purchases and time. All template
files carry HUMAN-REVIEW REQUIRED; none is approved yet. Independent methods
agree on 1,000 random instances per template (44,000 checks total). Draft
in-memory generation produces 50 dev and 204 test instances, is deterministic,
and passes uniqueness, partition, precision and question-only export checks.
These are authoring checks, not evaluation of a model on held-out answers.

Run local acceptance with:

```sh
TINYMATH_PARAM_PRIVATE_CHECK=1 python -m pytest tests/test_param.py -q
python scripts/make_param_set.py --check
```

The framework tests use explicitly synthetic examples, not actual benchmark
wording or answer functions. All 42 focused tests pass locally with the private
catalog check enabled. The actual catalog is absent from the shared PR.

## H15 review and final export

The private review packet is data/param/review/2026-11-19/. Its review_manifest.json
lists all 44 draft texts/metadata and hashes the reviewed private sources plus the
framework. twenty_questions.csv holds 20 seeded sample questions with blank answer
columns for Rija and an independent second person. It contains no gold answers.
Review every template/source and independently solve those 20 questions. Discuss
and resolve discrepancies; do not mark H15 done based only on automated checks.

After the humans complete H15, its evidence must include the exact SHA-256 of
review_manifest.json so the exporter can bind the approval to unchanged sources
and the reviewed seed. H15 is a human task; the agent does not record approval.
No final dataset exports have been written during drafting.

After H15, run:

```sh
python scripts/make_param_set.py \
  --review-manifest data/param/review/2026-11-19/review_manifest.json
```

This refuses missing/stale human review and a live HO-09. It writes the private
dev/test gold files and the separate question-only JSONL, with a manifest over
only those exports. Identical retries repair interrupted exports; changed existing
exports are refused. Gold files and the private manifest remain local. Publish
and transfer only the question-only file through the separate human HO-09 process.

T2.9 remains partial until framework peer review/merge, actual human H15 review,
final reviewed export acceptance and the normal task completion checks.

Full local repository verification, including coordination simulations and all
Rija opt-in acceptance checks: **551 passed, 1 skipped** in 183.57 seconds.
The skip is Riya’s separately opted-in full real training-export check; all
42 parameterized tests and real scorer/prompt checks ran.
