"""D8 policy tests use synthetic questions and injected embeddings only."""

from dataclasses import replace

import numpy as np
import pytest

from tinymath.decontam.normalize import normalize, words
from tinymath.decontam.run import Config, ReviewLimitExceeded, decontaminate


def row(text, solution="", key="train"):
    return {"id": key, "problem": text, "solution": solution}


def held(text):
    return {"synthetic": [{"id": "held", "question": text}]}


def encoder(texts):
    # Orthogonal by exact text: unrelated synthetic examples have no cosine hit.
    return np.eye(len(texts), dtype=np.float32)


def run(pool, text, **kwargs):
    return decontaminate(pool, held(text), Config(), encode_fn=encoder, **kwargs)


@pytest.mark.parametrize("text", ["A red car has 12 wheels.", "A RED car has 12 wheels !"])
def test_exact_copy_is_automatically_removed(text):
    kept, removed, queue = run([row(text)], "A red car has 12 wheels.")
    assert not kept and len(removed) == 1 and not queue


def test_normalization_keeps_numbers_and_word_boundaries():
    assert normalize("Ab c, 12!") == normalize("a bC12")
    assert normalize("12") != normalize("13")
    assert words("Three, RED cars") == ("three", "red", "cars")


def test_number_changed_match_needs_review_and_defaults_to_removal():
    kept, removed, queue = run(
        [row("How many apples in 12 boxes?")], "How many apples in 13 boxes?"
    )
    assert not kept and len(removed) == 1
    assert "masked_exact" in {q["method"] for q in queue}
    kept, removed, _ = run(
        [row("How many apples in 12 boxes?")],
        "How many apples in 13 boxes?",
        decisions={
            ("train", "synthetic:held"): "keep",
        },
    )
    assert len(kept) == 1 and not removed


def test_eight_gram_inside_longer_problem_is_review_only():
    phrase = "one two three four five six seven eight"
    kept, removed, queue = run([row("prefix " * 30 + phrase + " suffix " * 30)], phrase)
    assert not kept and removed
    assert "word_8gram" in {q["method"] for q in queue}
    kept, _, _ = run(
        [row("prefix " * 30 + phrase + " suffix " * 30)],
        phrase,
        decisions={("train", "synthetic:held"): "keep"},
    )
    assert kept


def test_copied_heldout_question_in_solution_is_reviewed():
    _, removed, queue = run(
        [row("Unrelated oranges?", "Working: tiny red apple. Done.")], "Tiny red apple?"
    )
    assert removed and "solution_copy" in {q["method"] for q in queue}


def test_near_duplicate_uses_real_shingle_jaccard():
    text = " ".join(f"word{i}" for i in range(40))
    kept, removed, queue = run([row(text + " extra")], text)
    assert not kept and removed and not queue


def test_unrelated_negative_is_kept():
    kept, removed, queue = run([row("Blue trucks drive quickly")], "Red birds fly slowly")
    assert kept and not removed and not queue


@pytest.mark.parametrize(
    "cosine,masked,auto",
    [
        (0.899, False, False),
        (0.90, False, False),
        (0.949, True, False),
        (0.95, True, True),
        (0.99, False, False),
    ],
)
def test_embedding_thresholds(cosine, masked, auto):
    text = "How many apples in 12 boxes?" if masked else "Blue trucks drive quickly"
    target = "How many apples in 13 boxes?" if masked else "Red birds fly slowly"

    def vectors(texts):
        assert len(texts) == 2
        return np.array([[1, 0], [cosine, (1 - cosine**2) ** 0.5]])

    kept, removed, queue = decontaminate([row(text)], held(target), Config(), encode_fn=vectors)
    if auto:
        assert removed and not queue
    elif cosine >= 0.90 or masked:
        assert removed and queue
    else:
        assert kept and not removed and not queue


def test_queue_limit_stops_before_returning_usable_pool():
    pool = [row(f"How many apples in {i} boxes?", key=str(i)) for i in range(3)]
    with pytest.raises(ReviewLimitExceeded) as exc:
        decontaminate(
            pool,
            held("How many apples in 99 boxes?"),
            replace(Config(), max_review_pairs=2),
            encode_fn=encoder,
        )
    assert len({(q["pool_id"], q["heldout_id"]) for q in exc.value.queue}) == 3


def test_review_cannot_override_auto_removal_or_accept_unknown_pairs():
    kept, removed, _ = run(
        [row("Same question")], "Same question", decisions={("train", "synthetic:held"): "keep"}
    )
    assert not kept and removed
    with pytest.raises(ValueError, match="unknown"):
        run([row("Blue trucks")], "Red birds", decisions={("absent", "missing"): "keep"})


def test_embedding_cache_binds_text_order_model_and_revision(tmp_path):
    from tinymath.decontam.embed import cached_embeddings

    calls = []

    def vectors(texts):
        calls.append(texts)
        return np.array([[1, 0], [0, 1]])

    args = ("model", "a" * 40, tmp_path)
    a = cached_embeddings(["a", "b"], *args, encode_fn=vectors)
    b = cached_embeddings(["a", "b"], *args, encode_fn=vectors)
    assert np.array_equal(a, b) and len(calls) == 1
    cached_embeddings(["b", "a"], *args, encode_fn=vectors)
    assert len(calls) == 2


@pytest.mark.parametrize("value", [np.array([[float("nan"), 0]]), np.array([[0, 0]])])
def test_bad_embedding_vectors_fail_closed(tmp_path, value):
    from tinymath.decontam.embed import cached_embeddings

    with pytest.raises(ValueError):
        cached_embeddings(["a"], "model", "a" * 40, tmp_path, encode_fn=lambda _: value)


def test_masked_near_duplicate_alone_is_review_not_auto_removed():
    text = "Alice has 12 apples Bob has 13 apples Carol has 14 apples Dan has 15 apples"
    target = text.replace("12", "22").replace("13", "23").replace("14", "24").replace("15", "25")
    kept, removed, queue = run([row(text)], target, decisions={("train", "synthetic:held"): "keep"})
    assert kept and not removed
    assert "masked_minhash_jaccard" in {q["method"] for q in queue}


def test_lsh_false_negative_cannot_hide_true_jaccard(monkeypatch):
    from tinymath.decontam.minhash import ShingleIndex

    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu"
    index = ShingleIndex([text])
    monkeypatch.setattr(index.lsh, "query", lambda signature: [])
    assert index.query(text + " nu")[0] == pytest.approx(8 / 9)


def test_duplicate_ids_and_heldout_gold_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        run([row("red"), row("blue")], "green")
    with pytest.raises(ValueError, match="only id and question"):
        decontaminate(
            [row("red")],
            {
                "synthetic": [
                    {"id": "held", "question": "green", "gold_answer": "secret"},
                ]
            },
            Config(),
            encode_fn=encoder,
        )


def test_validation_keep_cannot_override_unresolved_test_pair():
    """Two independent held-out flags require two independent keep decisions."""
    pool = [row("There are 18 red boxes")]
    targets = {
        "gsm8k_val": [{"id": "validation", "question": "There are 19 red boxes"}],
        "gsm8k_test": [{"id": "test", "question": "There are 20 red boxes"}],
    }
    decisions = {("train", "gsm8k_val:validation"): "keep"}
    kept, removed, queue = decontaminate(
        pool,
        targets,
        Config(),
        encode_fn=encoder,
        decisions=decisions,
    )
    assert not kept and removed == pool
    assert {q["heldout_id"] for q in queue} == {"gsm8k_val:validation", "gsm8k_test:test"}
    decisions[("train", "gsm8k_test:test")] = "keep"
    kept, removed, _ = decontaminate(
        pool,
        targets,
        Config(),
        encode_fn=encoder,
        decisions=decisions,
    )
    assert kept == pool and not removed


@pytest.mark.parametrize("common_words,extra_words,auto", [(11, 3, False), (12, 2, True)])
def test_exact_jaccard_policy_boundaries(common_words, extra_words, auto):
    tokens = [f"token{chr(97 + i)}" for i in range(common_words)]
    text = " ".join(tokens)
    target = text + " " + " ".join(f"extra{chr(97 + i)}" for i in range(extra_words))
    kept, removed, queue = run([row(text)], target, decisions={("train", "synthetic:held"): "keep"})
    assert bool(removed) == auto and bool(kept) != auto
    assert bool(queue) != auto
