import random
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from tinymath.utils import tokens
from tinymath.utils.seeds import set_all_seeds


def test_all_seeds_repeat_and_seed_installed_torch(monkeypatch):
    fake_torch = SimpleNamespace(
        manual_seed=Mock(), cuda=SimpleNamespace(is_available=lambda: True, manual_seed_all=Mock())
    )
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    set_all_seeds(42)
    first = (random.random(), np.random.random())
    set_all_seeds(42)
    assert first == (random.random(), np.random.random())
    fake_torch.manual_seed.assert_called_with(42)
    fake_torch.cuda.manual_seed_all.assert_called_with(42)


def test_seeding_without_torch(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)
    set_all_seeds(0)


@pytest.mark.parametrize("seed", [-1, 2**32, True, 1.5])
def test_bad_seed_rejected(seed):
    with pytest.raises(ValueError):
        set_all_seeds(seed)


@pytest.fixture(autouse=True)
def reset_tokenizer():
    tokens._load_tokenizer.cache_clear()
    tokens._active_revision = None
    yield
    tokens._load_tokenizer.cache_clear()
    tokens._active_revision = None


def test_pinned_tokenizer_is_reused_without_extra_tokens(monkeypatch):
    tokenizer = SimpleNamespace(encode=Mock(return_value=[1, 2, 3]))
    loader = Mock(return_value=tokenizer)
    monkeypatch.setitem(
        sys.modules, "transformers", SimpleNamespace(AutoTokenizer=SimpleNamespace(
            from_pretrained=loader,
        )),
    )
    revision = "a" * 40
    assert tokens.get_student_tokenizer(revision) is tokenizer
    assert tokens.get_student_tokenizer(revision) is tokenizer
    assert tokens.count_tokens("completion") == 3
    loader.assert_called_once_with(tokens.STUDENT_ID, revision=revision, trust_remote_code=False)
    tokenizer.encode.assert_called_once_with("completion", add_special_tokens=False)


@pytest.mark.parametrize("revision", ["", "main", "latest", "abc", None])
def test_unpinned_tokenizer_is_rejected(revision):
    with pytest.raises(ValueError, match="commit SHA"):
        tokens.get_student_tokenizer(revision)


def test_token_count_needs_explicit_initialization():
    with pytest.raises(RuntimeError, match="get_student_tokenizer"):
        tokens.count_tokens("completion")
