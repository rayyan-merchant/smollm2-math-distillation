"""Shared student prompt construction and chat-template rendering."""

import hashlib
import os
from pathlib import Path
from typing import Any

from tinymath.utils.config import load_yaml

ROOT = Path(__file__).resolve().parents[3]
ZERO_SHOT = (
    "Solve the following math problem step by step.\n\n"
    "Show your calculations clearly.\n\n"
    'Write your final numerical answer on a separate line starting with "The final answer is", '
    "followed by the number you calculated.\n\nProblem: {question}"
)
V1 = (
    "Solve the problem below.\n"
    "1. List the known quantities.\n"
    "2. Work through the calculation one step at a time, with each calculation on its own line.\n"
    "3. Check your arithmetic.\n"
    "4. End with exactly one line: The final answer is \\boxed{answer}\n\nProblem: {question}"
)
MATH_SYSTEM = (
    "You are a mathematical reasoning assistant. Solve each problem carefully using logical, "
    "step-by-step reasoning. Verify your arithmetic and provide the final numerical answer "
    "in the requested format."
)


def prompt_config() -> dict[str, Any]:
    root = Path(os.environ.get("TINYMATH_ROOT", ROOT))
    config = load_yaml(root / "configs/prompts.yaml")
    if config.get("schema_version") != 1:
        raise ValueError("prompts require schema_version: 1")
    systems = config.get("system_prompts", {})
    if set(systems) != {"default", "math"} or any(
        not isinstance(value, str) or not value.strip() for value in systems.values()
    ):
        raise ValueError("prompts require nonempty default and math system messages")
    if systems["math"] != MATH_SYSTEM:
        raise ValueError("math system prompt differs from D3")
    if config.get("templates") != {"zero_shot": ZERO_SHOT, "v1": V1}:
        raise ValueError("user templates differ from the declared project prompts")
    return config


def _system(name: str, config: dict[str, Any]) -> str:
    if name not in ("default", "math"):
        raise ValueError("system must be 'default' or 'math'")
    return config["system_prompts"][name]


def build_messages(
    prompt_id: str, question: str, fewshot: list[dict[str, str]] | None = None,
    system: str = "default",
) -> list[dict[str, str]]:
    """Build student messages from a question and optional converted exemplars.

    Five-shot uses prompt_id='zero_shot' with exactly five exemplars. Each
    exemplar's solution must already be converted by its producer. This pure
    builder never opens splits, chooses exemplar ids or converts gold solutions.
    """
    config = prompt_config()
    if prompt_id not in config["templates"]:
        raise ValueError(f"Unknown prompt id {prompt_id!r}")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a nonempty string")
    messages = [{"role": "system", "content": _system(system, config)}]
    if fewshot is not None:
        if prompt_id != "zero_shot" or len(fewshot) != 5:
            raise ValueError("few-shot requires zero_shot and exactly five fixed exemplars")
        ids = [example.get("id") for example in fewshot]
        if any(value is not None for value in ids) and (
            any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != 5
        ):
            raise ValueError("exemplar ids, when supplied, must be five unique strings")
        for example in fewshot:
            q, solution = example.get("question"), example.get("solution")
            if (
                not isinstance(q, str) or not q.strip()
                or not isinstance(solution, str) or not solution
            ):
                raise ValueError("each exemplar requires question and converted solution strings")
            messages.extend([
                {"role": "user", "content": ZERO_SHOT.replace("{question}", q)},
                {"role": "assistant", "content": solution},
            ])
    messages.append({
        "role": "user", "content": config["templates"][prompt_id].replace("{question}", question),
    })
    return messages


def render(
    tokenizer: Any, messages: list[dict[str, str]], system: str = "default", *,
    completion: str | None = None,
) -> str:
    """Render inference or completion-bearing training text through one path.

    Default inference ends with the tokenizer's assistant-generation prefix.
    With completion supplied, the full conversation includes its native end-of-
    turn token. A prefix assertion prevents training/evaluation prompt drift.
    """
    config = prompt_config()
    selected = _system(system, config)
    if not messages or messages[-1].get("role") != "user":
        raise ValueError("prompt messages must end with a user turn")
    copied = [dict(message) for message in messages]
    if copied[0].get("role") != "system":
        copied.insert(0, {"role": "system", "content": selected})
    if copied[0].get("content") != selected:
        raise ValueError("render system must match the setting used to build messages")
    for index, message in enumerate(copied):
        expected_role = "system" if index == 0 else "user" if index % 2 else "assistant"
        if message.get("role") != expected_role or not isinstance(message.get("content"), str):
            raise ValueError("messages must alternate user/assistant after one system message")
    template = getattr(tokenizer, "chat_template", None)
    if isinstance(template, str):
        digest = hashlib.sha256(template.encode()).hexdigest()
        if digest != config["chat_template_sha256"]:
            raise ValueError("tokenizer chat template differs from the pinned prompt configuration")
    prefix = tokenizer.apply_chat_template(
        copied, add_generation_prompt=True, tokenize=False,
    )
    if completion is None:
        return prefix
    if not isinstance(completion, str) or not completion:
        raise ValueError("training completion must be a nonempty string")
    full = tokenizer.apply_chat_template(
        [*copied, {"role": "assistant", "content": completion}],
        add_generation_prompt=False, tokenize=False,
    )
    if not full.startswith(prefix):
        raise ValueError("training conversation does not retain the evaluation prompt prefix")
    return full
