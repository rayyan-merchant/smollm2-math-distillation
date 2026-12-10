# Submission runbook

## Submission closeout

Use the [report inventory](reporting.md#submission-closeout) and
[private H18 workflow](t54_error_analysis.md). Run the README evidence
audit and synthetic clean-clone tests on the exact submission commit.
The Streamlit solver–verifier defaults to local rules. Its optional GPT-6
Luna mode sends only the user-entered question and C3-eligible generated
answers after the user selects it and clicks Run. Set `OPENAI_API_KEY` in
the process environment to enable the paid request. The demo shows the
selected candidate, C1–C3 evidence and majority fallback.


Run commands from the repository root with the environment activated. PR #72 adopted the reviewed demo hardening, checkpoint selection and reduced-scope graph. On Windows PowerShell use Python 3.12 and activate it with .venv\Scripts\Activate.ps1.

~~~text
python -m venv .venv
python -m pip install -e ".[dev,eval,train,demo,plots]"
python -m pytest -q
python -m ruff check src tests envs app
python scripts/coord/validate.py
python scripts/coord/render_tasks.py --check
python -m build
python -m tinymath.eval.offline_smoke
python scripts/build_pools.py --fixture --cap 240 --output .cache/pool-fixture
python scripts/check_report_numbers.py README.md
python scripts/make_current_scope_figures.py --out .cache/submission-figures
python -m streamlit run app/app.py
~~~

Use a new fixture output directory on each invocation. The pool fixture labels its 240-token cap explicitly. Production reads D7 and refuses a mismatched cap. The local extras support verification and demo use. The production GPU qualification path requires the separate source-bound stack described in [the Kaggle runtime runbook](notebook_runbook_20261201.md).

## Current experiment commands

| Make | Direct command from the activated environment |
|---|---|
| make help | Read this runbook |
| make test | python -m pytest -q |
| make lint | python -m ruff check src tests envs app |
| make smoke | python -m tinymath.eval.offline_smoke |
| make splits | python scripts/make_splits.py --help |
| make pools | python scripts/build_pools.py --dry-run |
| make baselines-val | python scripts/run_baselines_val.py --help |
| make train-v2 | python scripts/train_sft.py --config-id V2 --check-only |
| make train-v3b | python scripts/train_sft.py --config-id V3b --check-only |
| make evaluate | python scripts/run_eval.py --help |
| make tables | python scripts/check_report_numbers.py README.md and python scripts/make_current_scope_figures.py --out .cache/submission-figures |
| make demo | python -m streamlit run app/app.py |

The GSM8K splits are locked. Restore the exact HO-06 export and verify its manifest before use. For baseline preparation, use scripts/run_baselines_val.py --prepare with the reviewed inventory, snapshot and receipt. The resulting bundle requires separate FREEZE and LAUNCH. Reuse the committed validation aggregates for reports.

## Production pool restoration

1. Restore the unannotated conversion to data/pools/human_train.jsonl. Check its SHA256 and byte size against [the committed conversion manifest](../reports/pools/human_conversion_manifest.json). With the approved locked training split and pinned tokenizer available, regenerate the producer using python -m tinymath.data.gsm8k_convert.
2. Restore t34/excluded-training-ids.jsonl at revision 6f8d9d305efccf88f7580170d4ad44f47ce2307d of the private dataset tinymath-research/tinymath-data. Place it at data/pools/excluded-training-ids.jsonl. The builder binds the exact SHA256 and 105 inventory memberships. The file does not resolve H17h or H17q.
3. Restore the full stage generation manifest, envelope, LAUNCH record and settled ledger under data/teacher/. Use the independently verified ledger hash. The pilot ledger cannot serve as full production input.
4. Inspect readiness first. Once the applicable task and adopted D7 allow CPU construction, remove --dry-run. Pool artifacts remain candidates pending the existing human review, freeze, and handoff.

~~~text
python scripts/build_pools.py --source human --dry-run
python scripts/build_pools.py --source luna --dry-run --generation-manifest data/teacher/full-manifest.json --envelope data/teacher/full-envelope.json --authorization data/teacher/full-launch.json --ledger data/teacher/full-ledger.json --ledger-sha256 REVIEWED_SHA256
~~~

V2 consumes data/pools/human/records.jsonl with its MANIFEST.json through HO-12. V3b consumes data/pools/qwen3/records.jsonl with its MANIFEST.json through HO-14. The qwen3 directory is a compatibility path for GPT-6 Luna records. Use the corresponding notebook in notebooks/ for the exact trainer argument list. Both models use the same original pin, completion-only loss, 2e-5, two epochs, batch size 32, maximum sequence length 1,024 and seed 0. Compare epoch checkpoints using GSM8K validation and select the earlier epoch on a tie.

After T4.1 acceptance and HO-12 publication, use `scripts/train_pilot.py` with
the V2 pool, its manifest and SHA-256, the pinned snapshot, a fresh output
directory under `checkpoints/`, a run ID, and the measured resource plan hash
and wall-time bound. Add `--request-only` to print the exact request for the
lead's LAUNCH record. For execution, supply the LAUNCH file and its SHA-256.
The pilot measures 200 optimizer steps with effective batch 32 and generates
on 20 locked GSM8K validation questions. It writes aggregate probe counts,
timing, memory and first/last loss windows to `reports/train_pilot.json` on
successful acceptance.

Use GSM8K validation for checkpoint selection. Put an epoch-specific model directory under
checkpoints/V2/ or checkpoints/V3b/ and use the exact config fields shown below. Run
scripts/run_eval.py --config CONFIG --request-only to prepare a source-bound request, then
supply the reviewed --authorization and --authorization-sha256 when authorized. The runner
writes a validation receipt beside each run directory. Use the two epoch summaries per variant
with scripts/freeze.py --snapshot LOCAL_PIN --v2 EPOCH1 EPOCH2 --v3b EPOCH1 EPOCH2 to generate
a reviewable freeze draft from split metadata. This command neither reads test data nor freezes
the repository.

~~~yaml
run_id: v2-epoch1-validation
config_id: V2
model_path: checkpoints/V2/authorized-run/checkpoint-STEP
revision: a10cc1512eabd3dde888204e902eca88bddb4951
split: gsm8k_val
prompt_id: zero_shot
n_fewshot: 0
engine: hf
batch_size: 4
seed: 0
system: default
~~~

 Human final-test execution requires the reviewed freeze and signed Gate D. The final runner's interface is available through python scripts/final_eval.py --help. A schema-2 freeze is valid only after formal scope adoption.

The demo opens cached or explicitly configured local models. It displays the published aggregate results and has no prediction-file input. Missing checkpoints are surfaced in the solver and comparison views.

The [experiment table](experiment_status_20261201.md) records completed evidence and pending work. The [scope amendment patch](submission_scope_review.patch) is preserved as the reviewed artifact adopted through PR #72. D7, D18, Gate C, production input and pool acceptance, training qualification and separate run authorizations remain independent prerequisites. Future experiments and their original controls are preserved in the coordination history.

## Local presentation demo

Start from the repository root with the demo dependencies and restored frozen
checkpoints available. Run `python -m streamlit run app/app.py --server.address
127.0.0.1`. The CPU adapter uses frozen V2 in float32 with the existing prompts,
sampling settings and C1-C3 verifier. Experiment execution continues to use the
qualified driver. CPU demo outputs may differ from the T4 experiment outputs.

The semantic judge loads only OPENAI_API_KEY from the server environment or an
ignored local .env file. In a Git worktree it also checks the main repository's
.env. The key is retained in the server process. Select the semantic-judge
checkbox to send the user-entered question and C3-eligible candidate responses
to OpenAI. A judge abstention, invalid output or connection failure uses the
existing majority fallback and displays its reason.

Final demo verification included a real frozen-V2 CPU answer, a live GPT-6 Luna
selection through the app, and controlled selection/abstention fallback tests.
