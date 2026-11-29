# HUMAN_TASKS.md â€” what each of you does (agents never do these or fake them)

Read `COORDINATION.md` first. Task IDs below match `tasks.yaml`; the scripts enforce the order, so `check_ready.py <ID>` tells you if one is ready.

## Your routine (every work session, both of you)

```
git pull --rebase origin main
python3 scripts/coord/status.py --owe          # what you owe others
python3 scripts/coord/gate.py status           # gates and who still has to sign
python3 scripts/coord/handoff.py list          # handoff states
python3 scripts/coord/blocker.py list          # open blockers
```
Then, in this order: (1) clear what you owe others (publish, acknowledge, sign, answer blockers); (2) tell your agent what to work on; (3) review what the agent produced before anything goes to `main` or to others.

## One-time setup (Day 1)

| Who | What |
|---|---|
| Each | Clone the repo, `scripts/coord/set_lead.sh <your-name>` (writes `.lead`, installs the ownership hook), run `pytest tests/coord -q` |
| Both active leads | Confirm access to the private `tinymath-data` dataset and `tinymath-checkpoints` model repositories in `configs/storage.yaml`; see `COORDINATION.md` section 8 (changes require a governance PR) |
| Rayyan | Hugging Face access and token (environment variable only); GPU provider and budget ledger |
| Both active leads | Branch protection on `main`: PRs need one reviewer who is not the author; coordination files may be pushed directly |
| Both active leads | Start filling `DECISIONS.md`; all rows except D7/D18 (Gate C), D9 (after OMI-2 notes), D19 (after T2.8 ablation, before training) by Day 7 (11 Nov) |

## Commands you use (humans only)

| Command | When |
|---|---|
| `handoff.py publish HO-xx` | You are the producer; you read the DRAFT and stand behind it. Upload external artifacts first or right after |
| `handoff.py ack HO-xx` | You are a consumer; download external artifacts, run `handoff.py verify HO-xx`, skim the body |
| `handoff.py revoke HO-xx --reason "..."` | You found a bug in something you published |
| `gate.py sign GATE_x` | You are a listed signer and have personally verified all gate criteria. Record the evidence in the signature note |
| `gate.py tag GATE_x`, then `git push origin <tag>` | After one eligible signature has been committed |
| `blocker.py close BL-xxxx --resolution "..."` | The cause is removed (not 'we skipped it') |
| Edit `DECISIONS.md` | Both active leads agree; set Status to DECIDED with value, date, who |

---

## Rayyan (training and optimization lead)

| ID | Task | When | Ready when |
|---|---|---|---|
| | Set up Hugging Face access, GPU provider, budget ledger `results/gpu_ledger.csv` | Day 1-2 | |
| `H11` | Read your papers ([5] [6] [10] [12] [17] [20] [21] plus [1] [7] [8] [18]); write one-page notes in `docs/lit/` | by 9 Nov | |
| | Publish HO-01, HO-02, HO-04 after reading each DRAFT; acknowledge HO-07 | Week 1 | agent created the drafts |
| | Run the training pilot and every `(GPU)` job for training (`T4.2`, `T4.5-*`); upload checkpoints to the shared storage; update the ledger at every shutdown; shut instances down | Weeks 2-3 | `check_ready.py` says READY, command in the agent's `partial` note |
| | Verify owned HO-12, HO-13 and HO-14 artifacts before training; publish after acceptance | Weeks 1-3 | Rayyan published |
| | Publish HO-15 (compute estimate) and HO-16-V2 ... HO-16-V4b (one per config) | Weeks 2-3 | training tasks done |
| | Run teacher generation on the 24 GB GPU | Days 7-10 | |
| | Review pull requests from Rija | rotating | |
| | Sign GATE_B, GATE_C, GATE_POOL_HUMAN, GATE_POOL_OMI2, GATE_POOL_QWEN3, GATE_D, GATE_E, GATE_FINAL | when each opens | |
| `H12-rayyan` | Draft methods early, then write the remaining report sections: training, distillation, quantization | Weeks 3-4 | HO-19, HO-20, HO-21, HO-22 acked |

## Rayyan — data, licensing and teacher duties

| ID | Task | When | Ready when |
|---|---|---|---|
| `H2` | Read dataset and model cards; fill `LICENSES.md` (licence text, URL, access date, can we publish derived artifacts: yes/no/conditions). Include any terms OpenMathInstruct-2 inherits from Llama-3.1-405B-Instruct (attribution and naming conditions for models trained on its outputs). Nothing is published before this column is filled | Week 1 | `T1.2` done |
| | Read your papers ([9] [10] [11] [13] [23], OMI-2 card, plus [1] [7] [8] [18]); write notes (`H11` covers the team's reading list) | by 9 Nov | |
| | Upload `data/raw` and `data/splits` to the shared storage; publish HO-05; after Gate B publish HO-06 | Days 2-4 | tasks done, drafts created |
| | Run teacher generation: pilot by Day 7, full run after Gate C (on the rented 24 GB GPU, with Rayyan) | Days 6-12 | `T3.5` partial note |
| `H17h` | Decontamination review, human pool (two people decide each flagged pair in `data/decontam/review_decisions.csv`; unreviewed defaults to removal) | Week 2 | `T3.11` partial |
| `H16o` | Manual audit of the OMI-2 verified pool: Rayyan labels 53 and Rija labels 52 predetermined random examples (105 total) (correct reasoning / right answer wrong reasoning / unclear); if 'right answer, wrong reasoning' exceeds about 10%, ask the agent to stop and decide the rule change as a team | Week 2 | `T3.12` partial |
| `H17o` | Decontamination review, OMI-2 pools | Week 2 | `T3.12` partial |
| `H16q` | Manual audit of the Qwen3 verified pool | Week 2 | `T3.13` partial |
| `H17q` | Decontamination review, Qwen3 pools | Week 2 | `T3.13` partial |
| | Publish HO-11, HO-12, HO-13, HO-14 (upload pools first); acknowledge HO-01, HO-02, HO-03, HO-04, HO-07, HO-09, HO-10 | as they arrive | |
| | Sign GATE_A, GATE_B, GATE_C, the pool gates, GATE_POOLS, GATE_D, GATE_E, GATE_FINAL | when each opens | |
| `H12-riya` | Draft methods early, then write the remaining report sections: data, generation, contamination | Weeks 3-4 | HO-19, HO-21, HO-22 acked |

## Rija (evaluation, inference, quantization and delivery lead)

Run T6.5 quantization and publish HO-20 after prerequisites pass. Run T7.3 clean-clone acceptance after its prerequisites pass.


| ID | Task | When | Ready when |
|---|---|---|---|
| | Publish HO-03 early (everyone waits on it) and HO-07 after Gate A; publish HO-08, HO-09, HO-10, HO-18 | Week 1 onward | agent created drafts |
| `H15` | Review the agent-drafted parameterized templates (approve, fix or reject each); a second person solves 20 random instances by hand | by 15 Nov | `T2.9` partial |
| | Re-run Gate A yourself and read the scorer tests; sign GATE_A | Day 5 | `T2.7` done |
| | Run the system-prompt ablation (T2.8) and, with the team, decide D19 before the first training run starts | after Gate A, before training | `T2.8` ablation report |
| | Read your papers ([2] [3] [4] [14] [15] [16] [19] [22] plus [1] [7] [8] [18]) | by 9 Nov | |
| `T5.5` | **Run the final evaluation for all model-only configs** (`scripts/final_eval.py`; V0, V1, V2, V3a, V4a, V3b, V4b, identical approved seed set; summaries to `results/final/model_only/`, predictions to shared storage). Only after the `freeze` tag. Run each config once; the lock refuses reruns | Week 3 | GATE_D passed, HO-18 acked |
| `T5.6` | **Run the final evaluation for V6, Q and majority-vote@5** (`results/final/system/`) | Week 4 | `T5.5` done, `T6.3` done |
| `H18` | Label the 100 sampled errors with a second person (independently, then resolve); a 'scorer error' label means fix the scorer first and rerun | Weeks 3-4 | `T5.4` partial |
| | Acknowledge HO-01, HO-02, HO-04, HO-05, HO-06, HO-16-*; publish HO-20, HO-19, HO-21, HO-22, HO-23 | as they arrive | |
| | Sign GATE_A, GATE_B, GATE_D, GATE_E, GATE_FINAL | when each opens | |
| `H12-rija` | Draft methods early, then write the remaining report sections: evaluation, statistics, verifier | Weeks 3-4 | HO-22, HO-23 acked, `H18` done |

## Decisions (both active leads; `DECISIONS.md`, timing below)

D1 V0 reference for the +10 target Â· D2 how the 10-point outcome is stated Â· D3 system-prompt policy Â· D4 percent handling Â· D5 few-shot rule Â· D6 training hyperparameters Â· D7 length cap (decided at Gate C) Â· D8 decontamination thresholds Â· D9 OMI-2 subset and ratio Â· D10 candidates per problem Â· D11 teacher sampling settings and pilot design (decided now) Â· D12 verifier settings Â· D13 seeds Â· D14 matching tolerance Â· D15 best-model rule Â· D16 spending stop rules Â· D17 publishing policy Â· D18 full teacher generation N and k (Gate C, from the pilot report) Â· D19 adoption of system prompt B (after the T2.8 ablation, before any training run). Decided now: D1-D6, D8, D10-D17. Pilot-dependent: D7 and D18 at Gate C. D9 is decided after the OMI-2 notes; D19 after the T2.8 ablation and before any training run. Agents will be blocked on every TBD row they need.

## Spot checks you must do yourselves (an agent's tests prove only what it thought to test)

| Who | Check | When |
|---|---|---|
| Rija / Rayyan | Re-run Gate A; read the scorer tests and a sample of golden prompts; confirm the split manifest | Days 3-5 |
| Rayyan / Rija | Read the first 20 lines of each pool file and its dataset card; check no validation or test text is in the pools | before each pool gate |
| Rayyan / Rija | Read the SFT label-masking test and one run's rendered training prompt | before the first sweep |
| Rayyan / Rija | Read the calculator rejection tests and the verifier code | before the freeze |
| All | Read each handoff body before publishing or acknowledging it | every handoff |

## If something goes wrong

A bug in something you published: revoke it, tell the consumers, fix, re-create, re-publish. A bug found in something you consume: open a blocker on the handoff and message the producer. If a signer is away, another listed signer can verify the full gate criteria and sign. Never mark something done, sign, or acknowledge to 'unblock the agent'; that defeats the purpose.


Active ownership and audit assignment are defined in COORDINATION.md, tasks.yaml and agents/RAYYAN.md / agents/RIJA.md. H12-riya is retained under Rayyan. Historical Riya signoffs are not new active approvals.

## `H19` — independent extraction-policy acceptance (proposed D20/D21 transition)
Rija and Rayyan independently label accepted and rejected confirmation outputs, gold-blind, under approved precision/recall criteria frozen before results. Resolve disagreement only after independent sheets are sealed. Review development outputs separately; they cannot alone accept the grammar. If D21 retains the unchanged scorer, record the actual no-new-grammar review and regression evidence explicitly; never fabricate confirmation labels. New grammar is not adopted before H19 passes.

Deadline amendment: production/data/compute approvals remain unchanged. Review the three CPU-only preparation task outputs separately from parent acceptance. D6 fixed LR2e-5/two epochs and D13 commonseed0 apply only after exact joint adoption. No single-seed variance claim; commonseed1 requires a separately approved measured-throughput/resource case for all five configurations.
