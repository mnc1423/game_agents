"""List the local models, or try one: a rested and an exhausted character each choose what to do."""
import argparse

from lab import awareness
from models.agent import decide
from models.model_catalog import discover, runner


def main():
    parser = argparse.ArgumentParser(description="List or smoke-test one local GGUF model.")
    parser.add_argument("model", nargs="?", help="Model ID from the list")
    args = parser.parse_args()
    models = discover()
    if not args.model:
        for key, model in models.items():
            print(key, model.label)
        if not models:
            print("No GGUF files found in the Hugging Face cache or local models folder.")
        return
    if args.model not in models:
        parser.error("Unknown model ID. Run without arguments to list cached models.")
    model = models[args.model]
    try:
        base = runner.endpoint(model)
        for state, attrs in (("rested", {}), ("exhausted", dict(fatigue=90, sleepiness=90, energy=10))):
            db = awareness.stage("Wizard", **attrs)
            result = decide(model.name, db, "Wizard", base=base, token=runner.token)
            db.close()
            print(f"{state}: {result['choice']}. {result['thought']} \"{result['say']}\"")
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
