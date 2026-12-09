"""Single user-entered question demo, with no benchmark input or gold."""

from tinymath.agent.loop import (
    _BACKEND_TOKEN,
    Config,
    _PreparedBackend,
    _questions,
    fingerprint,
    solve_batch,
)


def solve_user_question(root, question, *, backend_factory=None):
    if backend_factory is None:
        from tinymath.agent.v6_hf import build_sampling_backend

        backend_factory = build_sampling_backend
    questions = _questions([question.strip()])
    config = Config()
    backend = _PreparedBackend(
        backend_factory(root),
        fingerprint(config.manifest()),
        fingerprint(questions),
        "v6",
        _BACKEND_TOKEN,
    )
    return solve_batch(questions, backend, config)[0]
