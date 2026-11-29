"""Synthetic secret-filter regressions; no credentials or Kaggle calls."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    'infrastructure_collect', Path(__file__).with_name('collect.py')
)
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


@pytest.mark.parametrize('line', [
    'tiktoken==0.12.0', 'tokenizers==0.23.3', 'key==1.0',
    'secret==2.0', 'password==3.0',
])
def test_distribution_pins_are_preserved_only_in_trusted_freeze_output(line):
    assert collector.redact_freeze(line) == line


@pytest.mark.parametrize('line', [
    'https://example.invalid/?token=synthetic-secret&x=1',
    'api_key=synthetic-secret', 'password=synthetic-secret',
    'SECRET=synthetic-secret', 'https://user:synthetic-secret@example.invalid/x',
])
def test_actual_secret_shapes_remain_redacted(line):
    result = collector.redact(line)
    assert 'synthetic-secret' not in result
    assert '<redacted>' in result


@pytest.mark.parametrize('line', [
    'https://example.invalid/?token==synthetic-secret&x=1',
    'https://example.invalid/?api_key==synthetic-secret',
    'password==synthetic-secret', 'client_secret==synthetic-secret',
    'access_token==synthetic-secret',
    'diagnostic token==123', 'https://example.invalid/?token==123',
])
@pytest.mark.parametrize('sanitizer', ['redact', 'redact_freeze'])
def test_equals_prefixed_credentials_are_redacted(line, sanitizer):
    result = getattr(collector, sanitizer)(line)
    assert 'synthetic-secret' not in result
    assert '123' not in result
    assert '<redacted>' in result
