# Shared utilities (T0.3)

- `utils.io`: `read_jsonl`, `write_jsonl`, `sha256_file`, `iter_shards`.
  JSONL records are objects; blank lines are skipped and invalid input reports
  its file/line. Writes use a unique sibling temporary file, flush and fsync,
  then replace the destination. Interrupted writes preserve existing output.
- `utils.manifest.write_manifest(directory)`: writes `MANIFEST.json` with a
  sorted `files` list (`path`, `size`, `sha256`, and `rows` for JSONL). Paths use
  forward slashes. The manifest excludes itself and timestamps, rejects symlinks
  and detects files changing during a read.
- `utils.config`: `load_yaml(path)` requires a mapping; an empty file yields `{}`.
  `config_hash(config)` hashes canonical JSON and rejects nonfinite numbers.
- `utils.seeds.set_all_seeds(seed)`: seeds Python, NumPy, and torch/CUDA when
  installed. It does not promise deterministic GPU kernels or retroactive
  control of Python's hash randomization.
- `utils.tokens`: first call `get_student_tokenizer(full_commit_sha)`, then
  `count_tokens(text)`. An explicit `revision=` may also be supplied to the
  counter. Only the student's tokenizer is loaded; counting does not add
  special tokens. There is no unpinned fallback. Install `.[tokenizer]` for
  local tokenizer use; both GPU environment inputs already include its stack.
- `utils.runlog.RunLog`: supplies the fields in `CLAUDE.md`, including revisions,
  hashes, token/sample counts and optional GPU measurements (`None` if unavailable).
  `write(root=".")` writes `results/runs/<run_id>.json` and the CSV index.
  Repeating an identical record is idempotent; changing evidence under the same
  ID is refused. CSV replacement is atomic; retrying repairs a failed CSV write
  from the authoritative JSON. Concurrent writers are refused by an exclusive
  lock. After an abruptly killed process, inspect the lock before removing it.

These APIs do not load splits, render prompts, score answers or access gold.
The unit tests use synthetic fixtures; the real-tokenizer discovery is recorded
separately in `docs/api_notes.md`.
