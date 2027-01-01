"""Where a run is saved. The pages and the guide show the first model, every other one gets a folder of its own."""
import re

FIRST = "Qwen3.5-9B-Q4_K_M"


def place(path, model):
    name = model.label.split(" · ")[0]
    if name == FIRST:
        return path
    folder = path.parent / re.sub(r"[^a-z0-9.]+", "-", name.lower())
    folder.mkdir(parents=True, exist_ok=True)
    return folder / path.name
