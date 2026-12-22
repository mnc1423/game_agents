#!/usr/bin/env bash
# Project-local adapter for vLLM 0.35.0 and Transformers 5.25.1.
set -euo pipefail
cd "$(dirname "$0")"
bin="$HOME/vllm-env/bin"
if [[ ! -f .runtime/vllm_gguf_plugin/_C_gguf.abi3.so ]]; then
    "$bin/pip" install --target .runtime --no-deps --only-binary=:all: \
        gguf==0.19.0 vllm-gguf-plugin==0.0.5
fi
"$bin/hf" download Qwen/Qwen3.5-9B --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a \
    config.json tokenizer.json tokenizer_config.json chat_template.jinja \
    preprocessor_config.json merges.txt --local-dir .runtime/tokenizer
# The 0.0.5 wheel supplies the CUDA extension but lacks the Qwen3.5 mapper.
if [[ ! -d .runtime/upstream ]]; then
    git init -q .runtime/upstream
    git -C .runtime/upstream fetch --depth 1 https://github.com/vllm-project/vllm-gguf-plugin \
        497542d12327a67f806345438238ea702cadd824
    git -C .runtime/upstream checkout --detach FETCH_HEAD
fi
adapter=.runtime/upstream/vllm_gguf_plugin
# This vLLM version gets both config classes from Transformers.
sed -i -E 's/from vllm.transformers_utils.configs.qwen3_5(_moe)? import/from transformers import/' \
    "$adapter/weights_adapter/qwen3_5.py"
if [[ ! -e "$adapter/_C_gguf.abi3.so" ]]; then
    ln -s ../../vllm_gguf_plugin/_C_gguf.abi3.so "$adapter/"
fi
# Use vLLM's text-only backbone for a GGUF without the vision projector.
sed -i 's/"qwen3_5_text": "Qwen3_5ForConditionalGeneration"/"qwen3_5_text": "Qwen3_5ForCausalLM"/' "$adapter/weights_adapter/qwen3_5.py"
python3 - <<'PY'
from pathlib import Path
import json
config = json.loads(Path('.runtime/tokenizer/config.json').read_text())['text_config']
config['architectures'] = ['Qwen3_5ForCausalLM']
Path('.runtime/text').mkdir(exist_ok=True)
Path('.runtime/text/config.json').write_text(json.dumps(config))
PY
