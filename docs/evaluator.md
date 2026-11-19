# Validation evaluator (T2.5)

`tinymath.eval.evaluator.run_eval(cfg, generate_fn=None, *, tokenizer=None)` returns
prediction JSONL and summary JSON paths. Generation injection and optional tokenizer
injection let tests exercise the whole pipeline without loading model weights.
An injected generator receives already-rendered prompt strings and a parameter
mapping (`temperature`, `max_new_tokens`, `seed`), returning one ordered
`GenResult(text, finish_reason, n_tokens)` per prompt. Its prompt inputs contain
no current-item gold or reference working; five-shot prompts intentionally contain
the five fixed training demonstrations.

The evaluator accepts GSM8K train/validation and parameterized dev only. Held-out
splits are refused before any I/O, independently of final-evaluation environment
flags. It uses the shared local loader, verifies the selected split's manifest
hash, checks the pinned student/tokenizer revisions, then renders through the
shared prompt path. Five-shot loading follows the locked IDs in their recorded
order and requires Riya's real T3.1 `convert_solution`; this task does not add a
replacement converter. The zero-shot 20-item acceptance configs do not need T3.1.

## Evidence and retries

Files live under `results/predictions/<run_id>/`: predictions, summary, an atomic
batch checkpoint, and a file manifest. The summary includes Wilson CI, accuracy,
format failures, truncation, output-token mean/median/p95, wall time, config/data
hashes and complete provenance. A shared `RunLog` writes JSON and the CSV index.
Provenance distinguishes injected generation from actual HF/vLLM generation.
Real-engine runs require CUDA and use one GPU (device 0), recording its model
name and single-GPU wall hours. No compute is provisioned. Injected CPU runs leave
GPU fields empty. Library versions, Git commit, evaluator/adapter source hashes, model/dataset
revisions and the prompt configuration hash are recorded.

The per-item latency is batch generation wall time divided by batch size; it is
an amortized timing, not a separately measured request latency. Token counts are
backend output token IDs, including the terminating EOS when emitted. HF strips
the complete padded input width and discards padding after each row's first EOS.
The checkpoint wall time includes tokenizer/engine preparation and completed-batch
work in successful attempts; interrupted uncheckpointed work is not reconstructed.

Retries resume only complete, atomically checkpointed batches. Identical completed
runs verify the predictions hash and repair the run-log index without generating
again. Reusing a run ID with changed config/data/code context fails. A concurrent
or crash-left lock fails closed; inspect it before any manual cleanup. Checkpoints
and outputs contain gold, remain local, and must not be supplied to agent code.

## Engine discovery and acceptance

Existing bootstrap reports (`envs/reports/*.json`) record vLLM 0.33.0 constructor
and sampling signatures. The new discovery script imports the installed engine
and prints version/signatures without loading weights:

```sh
python -m tinymath.eval.discover_evaluator --engine hf
python -m tinymath.eval.discover_evaluator --engine vllm
```

Local discovery succeeded for Transformers 5.20.2: `generate` accepts
`generation_config` plus input keyword arguments; `GenerationConfig` accepts
keyword settings. The training lock records Transformers 5.22.2, so rerun discovery
in that environment before its real acceptance. vLLM is not installed locally;
its installed-version discovery and actual generation remain human GPU checks.

Adapter contracts follow the [official vLLM generate API](https://docs.vllm.ai/en/stable/api/vllm/entrypoints/llm/)
and [Transformers generation guidance](https://huggingface.co/docs/transformers/llm_tutorial).
Both adapters request float16. The vLLM adapter explicitly disables inherited
model generation defaults via `generation_config="vllm"`, as documented in the
[official quickstart](https://docs.vllm.ai/en/latest/getting_started/quickstart/).
CPU test doubles verify greedy/EOS-only settings, exact pin forwarding, no extra
special-token insertion, left-padded HF inputs and per-item EOS/length accounting.
These tests do not establish engine agreement or real-model acceptance.

After another lead reviews/merges this PR, a human runs the following using the
existing project environments on their GPU. These commands do not provision or
rent compute. Verify current handoffs and run discovery first. Use env-train for
HF and env-serve for vLLM:

```sh
python scripts/run_eval.py --config configs/eval/base_val20_hf.yaml
python scripts/run_eval.py --config configs/eval/base_val20_vllm.yaml
```

Each config uses the same first 20 locked validation items, 512 new tokens,
greedy decoding, EOS-only stopping and the pinned base student. These are harness
acceptance runs; baseline results require Gate A. Keep T2.5 partial until both
real-engine runs succeed and their actual evidence is recorded. T2.6 separately
checks agreement on 100 fixed validation items; this task does not claim it.

## CPU verification, 2026-11-19

The evaluator has 46 focused synthetic tests, including the complete 20-item
pipeline, test-split refusal, exact prompt construction, no current-answer leakage,
malformed backend output, resume/retry, evidence hashing and GPU metadata contracts.
A full suite including coordination simulations passed 488 tests before the final
two GPU metadata regression cases were added. The final integration run excluding
unchanged coordination tests passed 462 tests with no skips, with real pinned
prompt/exemplar checks and real scorer validation acceptance enabled. Ruff, graph
validation and generated task documentation checks passed. No real engine run has
been performed, so T2.5 remains partial pending both GPU acceptance and peer review.
