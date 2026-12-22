"""Discover cached GGUF files and manage one local llama.cpp server."""
import atexit
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import secrets
import socket
import subprocess
import time
from urllib.request import Request, urlopen


LOG = Path(__file__).with_name(".runtime") / "campfire-llama.log"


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


def local_files():
    home = Path(os.environ.get("HF_HOME", "~/.cache/huggingface")).expanduser()
    hub = Path(os.environ.get("HF_HUB_CACHE", home / "hub")).expanduser()
    extra = Path(os.environ.get("CAMPFIRE_MODELS", "~/models")).expanduser()
    seen = set()
    roots = list(hub.glob("models--*/snapshots/*")) + [extra]
    for root in sorted(roots):
        for path in sorted(root.rglob("*.gguf")):
            if "mmproj" in path.name.lower() or "-of-" in path.name:
                continue
            try:
                real = path.resolve(strict=True)
                if real in seen or not path.is_file():
                    continue
                with path.open("rb") as file:
                    if file.read(4) != b"GGUF":
                        continue
                size = path.stat().st_size
            except (OSError, RuntimeError):
                continue
            seen.add(real)
            owner = root.parent.parent.name.split("--")[1] if root != extra else "local"
            yield Model(f"{path.stem} · {owner} · {size/1e9:.2f} GB", path)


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

    def endpoint(self, model):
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
        args = [str(binary), "-m", str(model.path), "--alias", model.name,
                "--host", "127.0.0.1", "--port", str(port), "--offline",
                "--no-mmproj", "--reasoning", "off", "-c", "2048", "-np", "1"]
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
