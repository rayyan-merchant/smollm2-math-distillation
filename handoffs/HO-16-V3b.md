---
id: HO-16-V3b
name: training-complete-V3b
status: READY
producer: rayyan
consumers:
- rija
requires_ack: true
created: '2026-12-09T06:18:33Z'
git_commit: 7cf394bdf20b6c5ad8cac2742806a75c89204c71
published_by: rayyan
published_at: '2026-12-09T06:54:55Z'
acked_by: {}
artifacts:
- path: results/selection/V3b.json
  kind: git
  sha256: 82f6bc1530836e3e181831a5ee814891f27d5860c725e7539524524c599030d1
  storage_uri: null
- path: checkpoints/V3b
  kind: external
  sha256: b02429bb78d3eca30ab66ded8cdde8e6a835b1d426b4e9d32ef79397a64fc4ee
  storage_uri: hf://models/tinymath-research/tinymath-checkpoints/checkpoints/V3b
---
# HO-16-V3b: training-complete-V3b

Producer: **rayyan**   Consumers: rija

## What is included
- `results/selection/V3b.json` (git), sha256 `82f6bc1530836e3e...`
- `checkpoints/V3b` (external), sha256 `b02429bb78d3eca3...`

## How it was produced
Rayyan adopted epoch 1 from the seed-0 five-epoch study. The checkpoint was selected on the locked 500-question GSM8K validation set.

## Acceptance evidence
The selected checkpoint scored 14.0%. Its downloaded bytes and directory digest were verified against the bound validation request. Checkpoint SHA-256: `10bab4072b4e00d7c7eaf637cc4238955e80573ea10f7ad432d1be89fcffdcfd`.

Rayyan verified the restored checkpoint on behalf of the receiving lead under the project lead's explicit authorization. The local files matched the pinned private storage receipt and the published handoff hashes.

## Known issues and caveats
The files are preserved at private Hugging Face revision `5c3b7d24a0df588e1d7211a583f97803e8b31537`. Restore the [exact checkpoint](https://huggingface.co/tinymath-research/tinymath-checkpoints/tree/5c3b7d24a0df588e1d7211a583f97803e8b31537/checkpoints/V3b/study/epoch-1) before verifying the handoff.

## How to consume
Pull main, then run `python scripts/coord/handoff.py verify HO-16-V3b` before using it.
