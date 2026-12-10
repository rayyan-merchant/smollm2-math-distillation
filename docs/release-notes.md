# Final submission release notes — prepared for author review

The existing v1.0-submission release and its tag are preserved. These notes
describe the current submission candidate; they do not assign a new version
or retarget the existing release.

TinyMath provides a compact mathematical solver, rule-based agentic verification
and an opt-in GPT-6 Luna candidate judge. The light Streamlit interface runs
the frozen model on CPU and shows candidate outputs, rule evidence and fallback.

The frozen GSM8K test result is 14.94% for human SFT, versus 8.72% for five-shot
prompting. Raw Luna distillation scored 11.52%. The +10 percentage point target
was unmet. Exploratory validation scored 22% greedy, 22% majority@5, 19% V6
and 27% V6b. Full provenance and intervals are linked from the README.

Install with `python -m pip install -e ".[demo,dev,plots]"` and start
`python -m streamlit run app/app.py`. Restore model artifacts separately.
The optional judge requires a server-side API key and incurs API charges.

Remaining author deliverables are the approved university report, the
independent human error labels, the project license selection and the decision
on the next release version. No model weights or private benchmark rows are
included in the source tree.

## 2026-12-10 — proposed final submission update

The detailed original README is restored with current CPU Streamlit instructions,
full V6/V6b findings and a placeholder Report badge. The GitHub and Hugging Face
resource links remain in the artifacts and references. No new version or release
publication is proposed without author approval. No project license is selected.
