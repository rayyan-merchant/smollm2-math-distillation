# Published results

The accepted aggregate JSON files under reports/tables and results/final/model_only
are the public source of reported values. CSV files and figures present those
same measurements. Raw questions, references, predictions and reviewer sheets
are private.

The model-only GSM8K test evaluation uses the preserved frozen configuration
and canonical runtime. Its five results use 1,319 items per configuration.

The V6 experiment uses 100 validation questions and 500 saved candidates.
Report greedy, majority@5 and V6 together, retaining the negative V6 finding.
V6b is the later semantic-judge feasibility replay on those same candidates.
Report paired intervals, fallback, API costs and oracle headroom separately
from the held-out evaluation.

Use `python scripts/check_report_numbers.py README.md` to audit the public
README against the accepted aggregates. Do not recalculate accuracy from raw
benchmark questions during release preparation.

The private error-analysis workflow requires two independent human labels
before aggregate agreement statistics can be released.
