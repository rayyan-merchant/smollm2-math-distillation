"""Diagnostic consistency flags using injected accepted calculator/extractor."""

from tinymath.data.hygiene import repeated


def consistency_flags(record, *, extract_equations_fn, check_equation_fn, extract_fn):
    text = record["solution"]
    flags = []
    for equation in extract_equations_fn(text):
        if check_equation_fn(equation) == "bad":
            flags.append("wrong_equation")
            break
    answer = extract_fn(text)
    answer = getattr(answer, "answer", answer)
    working = text.rsplit("The final answer is", 1)[0]
    if answer is not None and str(answer) not in working:
        flags.append("final_answer_not_in_working")
    if repeated(text):
        flags.append("loop")
    return flags
