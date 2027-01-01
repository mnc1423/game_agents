"""Discover cached GGUF files and manage one local llama.cpp server."""
import atexit
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import secrets
import socket
import subprocess
import time
from urllib.request import Request, urlopen


LOG = Path(__file__).parent.parent / ".runtime" / "campfire-llama.log"
QWEN4_DOWNLOAD = LOG.parent / "qwen4"
GGUF_SHARD = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf")


class ModelError(Exception):
    pass


@dataclass(frozen=True)
class Model:
    label: str
    path: Path
    name: str = "campfire"

    @property
    def key(self):
        return sha256(str(self.path).encode()).hexdigest()[:24]


def server_binary():
    configured = os.getenv("LLAMA_SERVER") or shutil.which("llama-server")
    if configured:
        return Path(configured).expanduser()
    return next(iter(sorted((Path.home()/".local").glob("llama-*/llama-server"), reverse=True)), None)


def gguf_shards(path):
    split = GGUF_SHARD.fullmatch(path.name)
    if not split:
        return [path]
    stem, index, count = split.groups()
    if index != "00001" or int(count) < 2:
        return []
    return [path.with_name(f"{stem}-{i:05d}-of-{count}.gguf")
            for i in range(1, int(count) + 1)]


def local_files():
    home = Path(os.environ.get("HF_HOME", "~/.cache/huggingface")).expanduser()
    hub = Path(os.environ.get("HF_HUB_CACHE", home / "hub")).expanduser()
    extra = Path(os.environ.get("CAMPFIRE_MODELS", "~/models")).expanduser()
    seen = set()
    roots = [(root, root.parent.parent.name.split("--")[1])
             for root in sorted(hub.glob("models--*--*/snapshots/*"))]
    roots.extend([(extra, "local"), (QWEN4_DOWNLOAD, "local")])
    for root, owner in roots:
        for path in sorted(root.rglob("*.gguf")):
            # This 12B conversion never stops and writes both sides of a chat.
            if any(word in path.name.lower() for word in ("mmproj", "embed", "gemma-4-12b-iq4_xs")):
                continue
            shards = gguf_shards(path)
            if not shards:
                continue
            try:
                real = tuple(shard.resolve(strict=True) for shard in shards)
                if real in seen or not all(shard.is_file() for shard in real):
                    continue
                for shard in real:
                    with shard.open("rb") as file:
                        if file.read(4) != b"GGUF":
                            break
                else:
                    size = sum(shard.stat().st_size for shard in real)
                    seen.add(real)
                    split = GGUF_SHARD.fullmatch(path.name)
                    name = split[1] if split else path.stem
                    yield Model(f"{name} · {owner} · {size/1e9:.2f} GB", path)
            except (OSError, RuntimeError):
                continue


def discover():
    return {model.key: model for model in local_files()}


class LocalRunner:
    """One dashboard-owned llama.cpp process, serialized by the dashboard request lock."""
    process = None
    key = None
    base = None
    token = None

    def stop(self):
        proc = self.process
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.process = self.key = self.base = self.token = None

    def ready(self, model):
        return self.key == model.key and self.process is not None and self.process.poll() is None

    def endpoint(self, model, slots=1, context=None):
        """slots is how many requests a freshly started model answers at once, and context how many tokens each may hold.

        A character with many options needs more than 2,048 in the game. The tests ask with several slots and mostly shorter texts.
        """
        if self.ready(model):
            return self.base
        binary = server_binary()
        if not binary or not os.access(binary, os.X_OK):
            raise ModelError("Install llama-server or set LLAMA_SERVER and restart Campfire.")
        self.stop()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}/v1"
        qwen4 = "qwen4-35b-a3b" in model.path.name.lower()
        context = context or (4096 if qwen4 else 3072 if slots == 1 else 2048)
        args = [str(binary), "-m", str(model.path), "--alias", model.name,
                "--host", "127.0.0.1", "--port", str(port), "--offline",
                "--no-mmproj", "--reasoning", "off", "-c", str(context*slots),
                "-np", str(slots)]
        if "gemma" in model.path.name.lower():
            # Gemma thinks aloud even with reasoning off, and then has no tokens left for the answer.
            args.extend(["--reasoning-budget", "0"])
        if qwen4:
            args.extend(["--cpu-moe", "--gpu-layers", "99", "--fit", "off",
                         "--override-tensor", "per_layer_token_embd=CPU",
                         "--load-mode", "mmap", "--lazy-mode", "off",
                         "--moe-cache-mib", "3072", "--moe-cache-cpu-share", "0.9"])
        LOG.parent.mkdir(exist_ok=True)
        self.token = secrets.token_urlsafe(32)
        env = dict(os.environ, LLAMA_API_KEY=self.token)
        cuda = LOG.parent / "llama-cuda/nvidia/cu13/lib"
        if cuda.is_dir():
            env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [
                str(cuda), env.get("LD_LIBRARY_PATH")]))
        with LOG.open("w") as log:
            self.process = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, env=env)
        probe = Request(base + "/models", headers={"Authorization": "Bearer " + self.token})
        deadline = time.monotonic() + 150
        while self.process.poll() is None and time.monotonic() < deadline:
            try:
                with urlopen(probe, timeout=1) as response:
                    if any(m["id"] == model.name for m in json.load(response)["data"]):
                        self.key, self.base = model.key, base
                        return base
            except (OSError, ValueError, KeyError, TypeError):
                pass
            time.sleep(.25)
        self.stop()
        raise ModelError("Could not load this GGUF. See .runtime/campfire-llama.log.")


runner = LocalRunner()
atexit.register(runner.stop)
