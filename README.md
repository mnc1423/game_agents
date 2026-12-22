# Local NPC inference

These scripts target the existing Linux environment at `~/vllm-env` (vLLM 0.35.0, Transformers 5.25.1) and the cached LM Studio Qwen3.5-9B Q4_K_M GGUF on this machine. They set up model serving and a decision smoke test. See the [backend roadmap](TODO.md) for planned additions.

## Start

1. On a fresh checkout run `./setup_model.sh` once. This needs internet access for the plugin, tokenizer and model configuration. It reuses the local weights.
2. Run `./serve.sh` in a terminal. Wait for application startup to complete.
3. In another terminal run `python3 check_model.py`. Wizard should request rest for exhausted Knight and join when he is rested.

The local API is `http://127.0.0.1:8000/v1`. The server uses a single sequence, 2,048 total tokens, eager execution 576-token prefill batches and a fixed 320 MiB KV cache. Stop a foreground server with Ctrl+C. Running a second server on this GPU may exhaust memory.

## Compatibility

The released GGUF plugin 0.0.5 lacks a Qwen3.5 adapter. The setup script combines its CUDA extension with pinned upstream Python code, imports Qwen configs from Transformers and selects the text-only architecture. The files live under the ignored `.runtime/` directory. This is a local compatibility configuration. Recheck both responses after upgrades. The server runs with Hugging Face offline mode enabled.

## Relationships and persistent state

The project environment is separate from vLLM. On a new checkout, run `python3 -m venv .venv` then `.venv/bin/pip install -r requirements.txt`. Start the dashboard with `./run.sh`. The [relationship editor](http://127.0.0.1:8765/graph) works without inference.

Select a character and a partner. See the [personality layers and attribute reference](docs/personality/README.md) for all six tabs. **Save changes** commits edits across tabs. **Swap** reverses the direction of the relationship. Recording an experience saves it immediately from the selected character’s perspective. Values persist until an edit or event changes them. There is no automatic decay.

Try Wizard → Knight with the original profiles, **Forest patrol** and 50 fatigue. Wizard starts at −5 and votes to rest. Select **Rescued by Knight** to increase her trust, friendship, respect, gratitude and mood. Her vote changes to join. Swap to see that Knight’s feelings toward Wizard stayed the same.

SQLite stores profiles, edges and a journal in `campfire.sqlite3`. A NetworkX directed graph is loaded for each snapshot. Writes include a revision to prevent stale or duplicate updates. The editor shows the latest 25 journal entries. Conversation history is separate and temporary. Use the dashboard from localhost only.

## Campfire dashboard

With vLLM running, start `./run.sh` in a separate terminal and open [Campfire](http://127.0.0.1:8765/). Select a mission, set Knight’s fatigue and click **Ask both**. At 50% compare Forest patrol to Lost child. At 85% compare Forest patrol to Arena challenge.

Both characters must vote to join. Live votes use saved profiles and relationships. [Scenario Lab](#scenario-lab) uses the original baseline profiles so edits do not change its expected results. You can preview any pair in the relationship editor. Live dialogue currently supports Wizard and Knight.

Qwen writes the dialogue for these votes. The dashboard checks the last four exchanges for repetition. Scripted replacements are labeled. Clear or reload to start over.

## Scenario Lab

Start the same dashboard and visit [Scenario Lab](http://127.0.0.1:8765/scenarios). Choose a group, pick a preset, edit the inputs and select **Run case**. **Reset** restores the selected preset. **Run all checks** recomputes saved presets only. **Export suite JSON** downloads those results. Custom inputs without a saved expectation are ungraded.

Party votes exercise the same Python decision engine as Campfire with default profiles for all 101 fatigue levels and three missions. **Open in live dialogue** transfers the inputs to the camp screen. Select **Ask both** there to generate dialogue.

The other six groups use isolated prototype rules in scenarios.py. They illustrate planned behavior and do not test saved games, actual conversations, model timeouts, or state across restarts. The suite runs without a GPU. Run the tests from a terminal with `.venv/bin/python -m unittest`.
