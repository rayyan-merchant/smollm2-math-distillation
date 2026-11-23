# DRAFT ONLY — proposed erratum to BL-0007

No blocker, task state or PR has been edited. This is an uncommitted proposal.

Replace the reported extracted-answer agreement of 1/100 (1%) with **0/100 (0%)**. The only previously counted pair, `gsm8k_train_7224`, selected the literal placeholder `answer` in both engines. It is not a real number and must not count as a valid extraction or agreement.

The original run and all receipts remain unchanged. Both engines completed all 100 fixed validation items. Corrected numeric extraction counts: HF 0/100 and vLLM 0/100, so all 100 items disagree under the required gate; the former nonempty-marker counts were HF 1 and vLLM 2. vLLM also selected the placeholder on `gsm8k_train_7373`. Missing/invalid extractions never agree. The 97% threshold, prompts, decoding configuration, scorer and golden tests are unchanged.

New correction: `results/runs/t26-engine-agreement-kaggle-v2-correction-01.json`. Preserved original: `results/runs/t26-engine-agreement-kaggle-v2.json`.

Diagnostics only: 83/100 raw texts match. Heuristic flexible extraction agrees on 67/100 (67/77 when both heuristically extracted); 12 items have ambiguous multi-number diagnostic lines. These are not gate metrics and not accuracy measurements. Truncations: HF 9, vLLM 8, both 7. All 100 prompt hashes match each other and the sealed request.

Further audit: the shared scorer's GSM8K/parameterized correctness already requires numeric values, but marker-based format-failure and present-extraction diagnostics can treat nonnumeric payloads as present. V1 has 8/20 numeric extractions (5 literal placeholders plus 3 other invalid selected payloads); five-shot has 16/20 (2 other invalid selected payloads). Recorded accuracies are unchanged. The separate original 20-item zero-shot audit reports zero present extraction pairs and is unaffected according to its committed aggregate; its raw archive is not currently local for a fresh check.

Settings parity is not fully proven by saved receipts. Shared prompt/preflight token hashes match, but actual engine inlet token arrays were not recorded. Frozen library versions differ. HF uses left-padded masked batches; vLLM schedules unpadded requests. vLLM disables model sampling defaults; HF passes a partial GenerationConfig and reads the model generation configuration for EOS. Actual HF resolved penalties and actual EOS lists are not in the receipts. This is a source-level asymmetry/risk, not proof of a particular hidden penalty or a proven cause of divergence.

T2.6 still fails, and Gate A / HO-07 must remain blocked. No new GPU run, protocol revision, threshold change, evidence replacement or blocker closure is proposed by this erratum.
