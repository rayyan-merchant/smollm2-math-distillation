"""Approved policy identity; no model, data or human-label fabrication."""

import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_selected_template_and_unchanged_primary_scorer_are_bound():
    record = json.loads((ROOT / 'results/runs/t210-d21-adoption-authority-20261130.json').read_text())
    tree = ast.parse((ROOT / 'src/tinymath/eval/format_pilot.py').read_text(encoding='utf-8'))
    candidate = next(ast.literal_eval(node.value) for node in tree.body
                     if isinstance(node, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == 'CANDIDATE' for t in node.targets))
    assert hashlib.sha256(candidate.encode()).hexdigest() == record['D21']['template_sha256']
    assert hashlib.sha256((ROOT / 'src/tinymath/eval/scorer.py').read_bytes()).hexdigest() == record['D21']['primary_scorer_sha256']
    assert record['D21']['primary_scorer'] == 'legacy-v1'
    assert record['new_grammar_adopted'] is False


def test_review_method_preserves_correlated_post_results_provenance():
    record = json.loads((ROOT / 'results/runs/t210-d21-adoption-authority-20261130.json').read_text())
    method = record['review_method']
    assert method['post_results_amendment'] is True
    assert method['correlated_identical_AI_assessments'] is True
    assert method['independent_human_reviews_claimed'] is False
    assert method['adverse_findings']['quality_concern']['yes'] == 93
    assert record['D21']['noninferiority_demonstrated'] is False
    assert record['rija_approval']['fabricated_quote_or_GitHub_review'] is False
    assert record['GPU_launch_authorized'] is False
