# Local models

[Back to the README](../README.md)

## Setup

1. Install a compatible `llama-server` on PATH or under `~/.local/llama-*/`, or set `LLAMA_SERVER` to its absolute path. This project was tested with llama.cpp build b13435.
2. Place a supported GGUF in `~/models` or use an existing Hugging Face cache. Keep all shards of a split GGUF together. The dashboard does not download weights or run raw safetensors.

The dashboard starts one private llama.cpp process when a model is first needed, and stops it on Ctrl+C.

## Choosing a model

Campfire scans `HF_HUB_CACHE` (default `~/.cache/huggingface/hub`, respecting `HF_HOME`), `CAMPFIRE_MODELS` (default `~/models`), and the project's `.runtime/qwen4` download directory. **Refresh** rescans these locations. A split GGUF appears once all shards are present and pass the GGUF signature check. Vision projectors are skipped. The installed llama.cpp build must support the model.

The first request loads the selected model with a 2,048-token context. Qwen4-35B-A3B uses a 4,096-token context, with its expert weights and Engram table in system RAM and a 3 GiB GPU expert cache tuned for the RTX 4060. Choosing another model and asking again replaces the currently loaded one. **Unload model** on the Simulation page releases it immediately. The browser remembers the selection, and each saved decision records its model.

llama.cpp selects GPU offload automatically. On this RTX 4060 setup, the CUDA 13 build uses project-local libraries under `.runtime/llama-cuda/nvidia/cu13/lib`. To reproduce those libraries on a compatible machine, run `.venv/bin/pip install --target .runtime/llama-cuda --no-deps nvidia-cuda-runtime==13.3.29 nvidia-cublas==13.1.1.3`. CPU builds do not need these packages.

## Troubleshooting

- Check `.runtime/campfire-llama.log` if a model fails to load.
- Run `.venv/bin/python -m models.check_model` to list local model IDs. To smoke-test a model, unload any active dashboard model first, then run `.venv/bin/python -m models.check_model MODEL_ID` with a listed ID. The test starts its own temporary server, lets a rested and an exhausted character choose what to do, and releases it.
