#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/.runtime/upstream:$PWD/.runtime${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
model=("$HOME"/.cache/huggingface/hub/models--lmstudio-community--Qwen3.5-9B-GGUF/snapshots/*/Qwen3.5-9B-Q4_K_M.gguf)
exec "$HOME/vllm-env/bin/vllm" serve "${model[0]}" --tokenizer "$PWD/.runtime/tokenizer" --hf-config-path "$PWD/.runtime/text" --quantization gguf --load-format gguf --served-model-name npc-9b --host 127.0.0.1 --port 8000 --max-model-len 2048 --max-num-seqs 1 --max-num-batched-tokens 576 --kv-cache-memory-bytes 335544320 --enforce-eager --language-model-only --gpu-memory-utilization 0.80
