"""Where a run is saved. The pages and the guide show the first model, every other one gets a folder of its own."""
import json
import re

FIRST = "Qwen3.5-9B-Q4_K_M"


def place(path, model):
    name = model.label.split(" · ")[0]
    if name == FIRST:
        return path
    folder = path.parent / re.sub(r"[^a-z0-9.]+", "-", name.lower())
    folder.mkdir(parents=True, exist_ok=True)
    return folder / path.name


def everything(path):
    """What each model decided in the work cases and when it blocked, the first model first. Runs that are missing stay empty."""
    found = []
    for folder in (path.parent, *sorted(p for p in path.parent.glob("*/") if p.is_dir())):
        work, blocking = (json.loads(file.read_text()) if (file := folder / name).is_file() else {} for name in (path.name, "blocking.json"))
        if label := work.get("model") or blocking.get("model"):
            found.append(dict(id="" if folder == path.parent else folder.name, model=label.split(" · ")[0], tries=work.get("tries"), clear=work.get("clear"),
                              cases=work.get("cases", {}), blocking=blocking.get("found", {})))
    return found
