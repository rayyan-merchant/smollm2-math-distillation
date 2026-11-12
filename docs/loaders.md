# Protected local data loaders (T0.4)

`tinymath.data.loaders` consumes normalized local JSONL exports. It never downloads
data, regenerates splits, or substitutes another dataset when an export is absent.
Paths are relative to the project root; `TINYMATH_ROOT` can select a separate root
(including a temporary synthetic test repository).

| Name | Local export | Required source pin |
|---|---|---|
| `gsm8k_train` | `data/splits/gsm8k_train.jsonl` | `datasets.gsm8k` |
| `gsm8k_val` | `data/splits/gsm8k_val.jsonl` | `datasets.gsm8k` |
| `gsm8k_test` | `data/splits/gsm8k_test.jsonl` | `datasets.gsm8k` |
| `math500` | `data/raw/math500.jsonl` | `datasets.math500` |
| `param_dev` | `data/param/param_dev.jsonl` | Original local data |
| `param_test` | `data/param/param_test.jsonl` | Original local data |

`load_split(name, *, final=False)` requires unique nonempty string ids, question
text and string `gold_answer` values. GSM8K exports additionally require a string
`solution`. The MATH-500 row is a normalized export, not an assumption about the
upstream dataset's as-yet-undiscovered fields. Riya's discovery/conversion task
must supply this contract; an incompatible real export must be reported.

GSM8K and MATH-500 source pins are read from `configs/revisions.yaml`, checked for
the expected repository ID, full immutable SHA, and timezone-aware discovery date,
and passed explicitly as `revision=` to the local read boundary. Invalid pins
fail before data access. This checks configuration, not whether an export truly
came from that revision: reviewed handoff manifests remain responsible for
artifact provenance. There is no Hub loading path in this module; upstream
downloaders must pass the configured SHA to their own Hub calls separately.

Test-answer access (`gsm8k_test`, `math500`, `param_test`) requires both the literal
boolean `final=True` and environment variable `TINYMATH_FINAL=1`. Permission is
checked before any config or data I/O. The future human-run final evaluator must
add freeze, checkpoint-hash and rerun-lock validation; these two opt-ins alone
are not the complete final-evaluation protocol.

`load_heldout_questions()` is the question-only decontamination route. It returns
a dictionary keyed by `gsm8k_val`, `gsm8k_test`, `math500`, `param_dev`, `param_test`,
with only `{id, question}` rows. It reads parameterized questions exclusively from
HO-09's `data/param/param_heldout_questions.jsonl`, never private answer/template
files. The combined question-only file must have exactly those two fields, with
ids prefixed `param_dev_` or `param_test_` to identify the split. The future T2.9
generator must preserve this convention. Missing files, duplicate ids, leaked
fields and unrecognized parameterized ids fail instead of silently continuing.

All loader tests use synthetic temporary files. No real dataset, held-out answer,
model weight or remote API is accessed. The source-access test checks held-out
filenames and explicit final opt-ins outside the allowed modules, and checks
absolute/relative data imports under `agent/`. It is an accidental-access guard,
not a security boundary against deliberately evasive Python code.
