"""Does a model load and answer in the form the tests need? Ends with an error if not, so that a queue can skip it.

.venv/bin/python -m lab.ready MODEL_ID
"""
import re
import sys

from lab import cases
from models.model_catalog import discover, runner


def usable(reply, case):
    """A damaged model file still fills in the form, with the same few scraps of words again and again."""
    words = re.findall(r"\w+", reply["reason"].lower())
    return reply["choice"] in case["options"] and len(words) >= 3 and len(set(words)) >= .6*len(words)


def main():
    model = discover().get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not model:
        sys.exit("Unknown model ID. Run python -m models.check_model to list them.")
    try:
        base = runner.endpoint(model, cases.WORKERS)
        for name, case in cases.CASES.items():
            reply = cases.ask(model.name, base, runner.token, case, (), 0)
            if not usable(reply, case):
                sys.exit(f"{model.label} gave no usable answer to {name}: {reply}")
            print(f"{name}: {reply['choice']} | {reply['reason']}", flush=True)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
