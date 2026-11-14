"""Inspect the installed scorer dependency using synthetic values only.

Run with ``python -m tinymath.eval.discover_scorer`` in the evaluation environment.
"""

import inspect
import json
from importlib.metadata import version


def main() -> None:
    from math_verify import parse, verify

    values = ["5", "$5$", r"\boxed{5}", r"\boxed{\frac{1}{2}}",
              r"\boxed{50%}", r"\boxed{1e20}"]
    pairs = [("50%", "0.5"), ("50%", "50"), ("-0.0000001", "0.0000001")]
    report = {
        "math_verify_version": version("math-verify"),
        "sympy_version": version("sympy"),
        "parse_signature": str(inspect.signature(parse)),
        "verify_signature": str(inspect.signature(verify)),
        "parses": {value: repr(parse(value, fallback_mode="no_fallback")) for value in values},
        "comparisons": [{
            "gold": gold, "pred": pred,
            "correct": verify(parse(r"\boxed{" + gold + "}", fallback_mode="no_fallback"),
                              parse(r"\boxed{" + pred + "}", fallback_mode="no_fallback")),
        } for gold, pred in pairs],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
