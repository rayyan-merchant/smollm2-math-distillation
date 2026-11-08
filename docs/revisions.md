# Model and dataset revision pins (T1.1)

`configs/revisions.yaml` records repository IDs, full commit SHAs and UTC discovery
dates for the student, teacher, GSM8K, OpenMathInstruct-2 and MATH-500. These are
repository metadata pins; no model weights, dataset rows or held-out content were
downloaded. Human revision review (called H3 in the task specification) and the
real dataset-loader integration check remain pending. T1.1 is partial; HO-04
must wait until the acceptance checks and review are complete.

## Commands

Run from the repository with the project installed and `huggingface-hub` available
(it is included transitively in both tested GPU environments):

```bash
python scripts/pin_revisions.py --check
# Initial discovery only; refuses to overwrite an existing config:
python scripts/pin_revisions.py
# Refresh deliberately, then review the diff before using new revisions:
python scripts/pin_revisions.py --refresh
python -m pytest envs/test_revisions.py -q
```

Discovery requests only `HfApi.model_info` / `dataset_info`, with
`revision="main"`, `timeout=30`, and `files_metadata=False`. It validates all five
records before atomically replacing the YAML. Missing/private repositories,
network failures, changed repository identities and invalid SHAs fail without
replacing existing pins. There is no alternate MATH-500 ID or unpinned fallback.

`--check` validates the local file offline. It does not claim that the remote
repositories are still reachable or that any dataset/model loader has run.

## Loader contract

Every loader must read this config and pass the corresponding `sha` explicitly
as `revision=`. Do not use `main`, a tag, a default revision or the setup smoke
revision as a substitute. From the repository root, `scripts.pin_revisions`
exposes `load_revisions(path)` and `revision_for(group, key, path)` for validation
before any network/data request. A missing file, record, ID, date or full SHA
raises; no fallback is supplied. The tests prove this guard prevents a mocked
downstream request when a revision is missing or mutable.

The real `src/tinymath/data/loaders.py` belongs to Rija and is not implemented in
this checkout. Its owner must consume the pins and add an integration test that
the real loader refuses missing revisions before issuing a Hub request. The
mocked contract test does not establish that integration. Riya's future download
and teacher scripts must also pass the configured revisions.

## API discovery evidence

Observed locally on 2026-11-08 with `huggingface-hub` 2.4.0:

- `HfApi.model_info(repo_id, *, revision=None, timeout=None, securityStatus=None,
  files_metadata=False, expand=None, token=None)` returns `ModelInfo`.
- `HfApi.dataset_info(repo_id, *, revision=None, timeout=None,
  files_metadata=False, expand=None, token=None)` returns `DatasetInfo`.
- All five metadata calls returned the requested exact `id` and a full `sha`.
  The candidate `HuggingFaceH4/MATH-500` exists and resolved successfully.
- The complete observed IDs and SHAs are retained in `configs/revisions.yaml`.

These signatures were inspected in the installed package and checked against
the [official HfApi reference](https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api).
This task's discovery notes are kept here because the existing `docs/api_notes.md`
is a hashed artifact in the already published HO-01. Its published contents and
the HO-02 source/test directories have not changed.
