# T2.6 self-agreement study 01 — reviewed result

Owner: Rija. Diagnostic study complete; formal T2.6 remains blocked. No gate acceptance is claimed.

The single frozen analysis returned **R3 / replay-nondeterministic**, naming vLLM. This rule has priority over the observed batch/order sensitivity. It does not identify a kernel-level cause.

## Registered measurements

Primary agreement is exact generated-token identity after removing exactly one terminal EOS 2. All comparisons have 100 items. Raw-text match counts happen to equal token match counts here.

| Comparison | Identical / 100 | Wilson 95% |
| --- | ---: | --- |
| HF same-process replay | 100 | 96.30%–100.00% |
| vLLM same-process replay | 92 | 85.00%–95.89% |
| HF batch4 vs batch1 | 84 | 75.58%–89.90% |
| vLLM batch4 vs batch1 | 93 | 86.25%–96.57% |
| HF original vs shuffled order | 87 | 79.02%–92.24% |
| vLLM original vs shuffled order | 85 | 76.72%–90.69% |
| HF vs vLLM fresh references | 83 | 74.45%–89.11% |

Strict corrected numeric-answer agreement is **0/100 in every registered comparison**, including fresh HF versus vLLM. This is a secondary diagnostic, not a fresh formal gate run. Missing or placeholder answers do not count as valid agreements.

Original-versus-fresh reference text reproducibility: HF 100/100; vLLM 94/100.

## Verification and limits

Both original private version-1 jobs completed, with four 100-item arms each and actual GPU label `Tesla T4` in both receipts. Frozen locks, request/plan identity, actual inlet token hashes, generated token hashes/counts, outer batch sizes and submitted ID orders verified. The 70-file preservation check passes with only the approved record-only generation.py exception. The registration, plan, adapter and analysis source remain frozen.

Matching actual inlet hashes across these eight arms closes the earlier unrecorded-inlet gap for this fixed request. It does not establish tokenizer equivalence for every possible input or explain the separate token-budget configuration distinction recorded in T3.2.

The pinned generation_config.json is now present in both execution hosts and its byte hash matches. This does not reveal which defaults the engines actually inherited. Runtime-resolved generation settings, EOS lists, attention selection and internal scheduler state remain unobserved, as required by the approved capture limits. The two frozen library stacks still differ. No specific setting or version is proved causal.

HF actually started at 2026-11-25 01:07:24 PKT and completed at 2026-11-25 01:38:33 PKT. Its earlier QUEUED status preceded execution; Kaggle supplied no precise scheduling explanation. No replacement job was submitted.

Frozen parser/capture/decision fixture checks: 29 passed, 144 unrelated tests deselected. No inference was rerun for validation.

Full numeric evidence: `results/runs/t26-self-agreement-results-01.json`. Execution hashes/versions: `results/runs/t26-self-agreement-execution-01.json`. Raw outputs and token arrays remain in the private temporary directories named by that receipt.

## EXPLORATORY — next protocol proposal; not executed

The registered rule requires escalation and a separately reviewed next step. Do not claim R1 or R2 instead, tune the 97/100 gate, or rerun until a desirable result appears.

1. Rija prepares a narrowly scoped configuration-capture proposal. Preserve this study and its sealed inputs. Request explicit approval for hooks that capture the actually resolved HF generation settings, vLLM engine/sampling settings, EOS/stop handling and attention/scheduling metadata. Those hooks were expressly excluded from study 01 and are not implemented here.
2. Rayyan reviews the frozen environment/version differences and advises which supported determinism controls and execution settings can be tested on Tesla T4. His environment files and shared tokenizer utility remain his responsibility. No upgrade, flag or hardware remedy is selected merely from the observed divergence.
3. Based on that review, pre-register a minimal controlled follow-up with fixed arms, inputs, analysis rules, resource bounds and explicit launch authorization. Any fp32 arm requires its own pre-registration and authorization; it is not an automatic continuation of this study.
4. Treat numeric output-format compliance as a second unresolved requirement. Stabilizing token replay alone cannot turn the observed 0/100 strict agreement into a passing gate. Any prompt/system/decoding policy change needs the normal team review and D3/D19 coordination; do not relax extraction or count invalid answers as matches.
5. After an approved remedy, run a fresh pinned formal 100-item T2.6 check. Only at least 97 valid numeric-answer agreements permit T2.6 acceptance and subsequent Gate A/HO-07 work.

## Rayyan review request (draft only; not sent)

> Study 01 completed on matching Tesla T4 labels: HF replay 100/100, vLLM replay 92/100; batch agreement 84/93 and order agreement 87/85 (HF/vLLM). Registered outcome is R3 replay-nondeterministic; strict fresh cross-engine agreement remains 0/100. Please review the recorded frozen stack differences and supported T4 determinism controls, and help define a minimal configuration-capture/follow-up protocol. No environment, utility or gate change has been made. Evidence is in the two result JSON files above.
