# Controlled replacement freeze for final HF generation

The original `freeze` tag stays at `5122b5a3cf3b62cdb90ad80e1ec9345f08fa0862`.
The earlier qualification receipt is preserved at commit `feb67b6`. The new
adapter must pass review before any launch, final evaluation, or replacement tag.

1. Obtain the required governance approval for the exact amendment and PR #88.
   Merge only the approved code and reviewed tests. Verify pinned Linux CI passed.
2. Verify the five-config manifest is byte-identical to the original tagged
   manifest. Verify the pinned base snapshot and both adopted checkpoint digests.
   In a clean checkout, verify the original tag still points to the same commit
   and remains an ancestor of the approved amendment.
3. With separate launch authorization, qualify the amended bridge on the exact
   D20 runtime. Use the same four invented prompts and one mixed-length batch
   per adapter on each of the three distinct frozen checkpoints. Compare the
   bridge with direct canonical inference on each checkpoint. Capture resolved
   generation settings, attention masks, input and output tokens, finish
   reasons, cache class, and actual `torch.compile` calls. Both arms must report zero calls. Mount only the two private
   checkpoint artifacts and the pinned public base. Do not mount benchmark
   data. Budget one private Kaggle T4 x2 job with cuda:0 visible, a 900-second
   hard timeout (at most 0.5 physical GPU-hours), zero retries, and no paid
   fallback. Estimated 3Ã¢â‚¬â€œ8 minutes with the inputs staged and $0 incremental
   cost within verified free quota. A mismatch stops the procedure. This is an
   amended-path check, distinct from the completed original qualification.
4. After the amended path passes and change control authorizes the freeze,
   commit the complete successful receipt as
   `results/runs/t52-amended-t4-qualification.json`. Add a separate
   `gates/state/GATE_D_D20_D21.json` record with stage `FREEZE-D20-D21`.
   Its subject must bind the qualified amendment commit, original freeze commit,
   unchanged manifest SHA-256 and receipt SHA-256. Each eligible lead record
   supplies the human name, stage, reference to explicit approval, canonical
   subject hash, and its record hash using the repository's config-hash
   convention. An original Gate D signature is insufficient. The approval
   policy and qualified source must match at the new tag. Publish the annotated tag `freeze-d20-d21` at that reviewed commit
   and refresh HO-18 with both tag references and the qualification receipt.
   Leave the original `freeze` reference, prior evidence and all attempt
   journals intact. Do not proceed if a real final attempt already exists.

The real evaluator selects the replacement tag explicitly. It verifies that the
original freeze is an ancestor and that the manifest bytes match both tags. The
permanent attempts and data-access guards remain in force. T5.2 stays partial
until acceptance is recorded.

Run `PYTHONPATH=src python scripts/qualify_amended_final_runtime.py --gpu --output /kaggle/working/t52-amended-t4-qualification.json` only after the bounded GPU job is explicitly authorized. It runs the actual bridge and direct canonical inference on each of the three frozen checkpoints and preserves both arms' observations.
