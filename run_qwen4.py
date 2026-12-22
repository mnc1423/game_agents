#!/usr/bin/env python3
"""Serve Qwen4 GGUF with expert weights on the CPU."""
import argparse
import os
from pathlib import Path
import re

from model_catalog import LOG, server_binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?", type=Path,
                        help="local GGUF or first shard (default: cached Unsloth UD-Q4_K_M)")
    parser.add_argument("--gpu-layers", type=int, default=12,
                        help="layers eligible for GPU offload (default: 12, CPU-only: 0)")
    parser.add_argument("--ctx", type=int, default=4096, help="context size (default: 4096)")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.gpu_layers < 0 or args.ctx <= 0 or not 1 <= args.port <= 65535:
        parser.error("use nonnegative GPU layers, a positive context and a valid port")

    model = args.model
    if model is None:
        home = Path(os.environ.get("HF_HOME", "~/.cache/huggingface")).expanduser()
        hub = Path(os.environ.get("HF_HUB_CACHE", home / "hub")).expanduser()
        repo = hub / "models--unsloth--Qwen4-35B-A3B-GGUF"
        matches = sorted(repo.glob("snapshots/*/UD-Q4_K_M/*-00001-of-*.gguf"))
        if len(matches) != 1:
            parser.error("expected one cached Unsloth UD-Q4_K_M first shard. "
                         "Wait for the download or pass the GGUF path explicitly.")
        model = matches[0]

    model = model.expanduser().absolute()
    split = re.fullmatch(r"(.+)-(\d{5})-of-(\d{5})\.gguf", model.name)
    shards = [model]
    if split:
        stem, index, count = split.groups()
        if index != "00001" or int(count) < 2:
            parser.error("pass the first GGUF shard")
        shards = [model.with_name(f"{stem}-{i:05d}-of-{count}.gguf")
                  for i in range(1, int(count) + 1)]
    for shard in shards:
        try:
            with shard.open("rb") as file:
                if file.read(4) != b"GGUF":
                    parser.error(f"invalid GGUF header in {shard}")
        except OSError as exc:
            parser.error(f"cannot open {shard}: {exc.strerror}. Check that the download finished.")

    binary = server_binary()
    if not binary or not os.access(binary, os.X_OK):
        parser.error("install a Qwen4-compatible llama-server or set LLAMA_SERVER")
    cuda = LOG.parent / "llama-cuda/nvidia/cu13/lib"
    if cuda.is_dir():
        os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [
            str(cuda), os.environ.get("LD_LIBRARY_PATH")]))
    command = [str(binary), "-m", str(model), "--alias", "qwen4-35b-a3b",
               "--host", "127.0.0.1", "--port", str(args.port), "--offline",
               "--no-mmproj", "-c", str(args.ctx), "-np", "1",
               "--cpu-moe", "--gpu-layers", str(args.gpu_layers),
               "--load-mode", "mmap", "--lazy-mode", "off"]
    if args.gpu_layers == 0:
        command.extend(["--device", "none"])
    os.execv(binary, command)


if __name__ == "__main__":
    main()
