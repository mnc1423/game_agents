# Campfire

Campfire runs NPC decisions locally. The [relationship editor](http://127.0.0.1:8765/graph) and [Scenario Lab](http://127.0.0.1:8765/scenarios) work without a language model. For dialogue, the dashboard starts one private llama.cpp process on demand.

## Folders

| Folder | What is inside |
|---|---|
| `simulation/` | Game time, activities, talking, helping and memory |
| `actions/`, `motivation/` | What NPCs can do and how they choose |
| `characters/` | Traits, feelings, votes, voices and prompt wording |
| `models/` | Finding, running and asking local models |
| `lab/` | Scenario Lab cases |
| `pages/`, `art/` | Web pages and character images |
| `docs/` | Personality reference and architecture diagrams |

`dashboard.py` serves the pages and `world.py` owns the save file.

## Start

From this project directory, run `./run.sh` and open [Campfire](http://127.0.0.1:8765/). Select **Dialogue model**, then **Ask both**. Votes appear at once and the dialogue follows when the model is ready. Choose **Votes only (no model)** to skip loading a model. No separate server command is needed. Ctrl+C stops the dashboard and its managed model.

### First-time setup on Linux

1. Create the Python environment with `python3 -m venv .venv` and install dependencies with `.venv/bin/pip install -r requirements.txt`.
2. For dialogue, install a compatible `llama-server` executable on PATH, under `~/.local/llama-*/`, or set `LLAMA_SERVER` to its absolute path. This project was tested with llama.cpp build b13435.
3. Place a supported GGUF in `~/models` or use an existing Hugging Face cache. Keep all shards of a split GGUF together. The dashboard does not download weights or run raw safetensors.

## Select a local model

Campfire scans `HF_HUB_CACHE` (default `~/.cache/huggingface/hub`, respecting `HF_HOME`), `CAMPFIRE_MODELS` (default `~/models`), and the project's `.runtime/qwen4` download directory. **Refresh** rescans these locations. A split GGUF appears once all shards are present and pass the GGUF signature check. Vision projectors are skipped. The installed llama.cpp build must support the model.

The first request loads the selected model with a 2,048-token context. Qwen4-35B-A3B uses a 4,096-token context, with its expert weights and Engram table in system RAM and a 3 GiB GPU expert cache tuned for the RTX 4060. Choosing another model and asking again replaces the currently loaded one. **Unload GGUF** releases it immediately. The browser remembers the selection, and each response records its model. Repetition checks are separate per model.

llama.cpp selects GPU offload automatically. On this RTX 4060 setup, the CUDA 13 build uses project-local libraries under `.runtime/llama-cuda/nvidia/cu13/lib`. To reproduce those libraries on a compatible machine, run `.venv/bin/pip install --target .runtime/llama-cuda --no-deps nvidia-cuda-runtime==13.3.29 nvidia-cublas==13.1.1.3`. CPU builds do not need these packages.

### Troubleshooting

- Check `.runtime/campfire-llama.log` if a model fails to load.
- Run `.venv/bin/python -m models.check_model` to list local model IDs. To smoke-test a model, unload any active dashboard model first, then run `.venv/bin/python -m models.check_model MODEL_ID` with a listed ID. The test starts its own temporary server, checks two replies and releases it.

## Relationships and persistent state

Select a character and a partner. See the [personality layers and attribute reference](docs/personality/README.md) for all six tabs. **Save changes** commits edits across tabs. **Swap** reverses the direction of the relationship. Recording an experience saves it immediately from the selected character’s perspective. Values persist until an edit or event changes them. There is no automatic decay.

Try Wizard → Knight with the original profiles, **Forest patrol** and 50 fatigue. Wizard starts at −5 and votes to rest. Select **Rescued by Knight** to increase her trust, friendship, respect, gratitude and mood. Her vote changes to join. Swap to see that Knight’s feelings toward Wizard stayed the same.

SQLite stores profiles, edges and a journal in `campfire.sqlite3`. A NetworkX directed graph is loaded for each snapshot. Writes include a revision to prevent stale or duplicate updates. The editor shows the latest 25 journal entries. Conversation history is separate and temporary. Use the dashboard from localhost only.

## Campfire dashboard

Start `./run.sh` in a separate terminal and open [Campfire](http://127.0.0.1:8765/). Select a mission, set Knight’s fatigue and click **Ask both**. At 50% compare Forest patrol to Lost child. At 85% compare Forest patrol to Arena challenge.

Both characters must vote to join. Live votes use saved profiles and relationships. [Scenario Lab](#scenario-lab) uses the original baseline profiles so edits do not change its expected results. You can preview any pair in the relationship editor. Live dialogue currently supports Wizard and Knight.

Live votes with a margin from −5 to +5 can gain or lose up to 5 points from impulse. The save, pair, mission, voter’s numeric traits and bonds toward the partner determine the roll. Changing fatigue or restarting never rerolls it. Scenario Lab is roll-free.

The selected model writes the dialogue for these votes. The dashboard checks the last four exchanges for repetition. Scripted replacements are labeled. Clear or reload to start over.

## Knowledge

The [Knowledge page](http://127.0.0.1:8765/knowledge) shows what each NPC knows: what they lived through, saw or were told, and by whom. It also shows how each piece of news has spread. It only reads your save.

## Scenario Lab

Start the same dashboard and visit [Scenario Lab](http://127.0.0.1:8765/scenarios). Choose a group, pick a preset, edit the inputs and select **Run case**. **Reset** restores the selected preset. **Run all checks** recomputes saved presets only. **Export suite JSON** downloads those results. Custom inputs without a saved expectation are ungraded.

Party votes exercise the same Python decision engine as Campfire with default profiles for all 101 fatigue levels and three missions. **Open in live dialogue** transfers the inputs to the camp screen. Select **Ask both** there to generate dialogue.

**State awareness**, **Situation awareness** and **Memory** run the real NPC decision code in a throwaway save. Each case shows the choice without the change beside the choice with it, what the NPC knows and why they chose. Memory cases show what is recalled, any lasting impression and its pull on company. **Hear both** then lets a local model speak for the NPC on each side. It receives only that NPC's personality, outlook, feelings and their causes, body, situation, day so far, memories, relationships and current decision, all shown on the page. **Let the model decide** lets it choose the action on each side instead. **Talking** cases check who can be approached, and **Let them talk** plays a whole chat with each side's private thoughts shown, including any invitation to train, study, rest, eat or gather together, and any news passed on. **Helping** cases check who can be offered help, and **Let them offer help** plays the offer and the answer. Speech varies by model and is not graded. Qwen3.5 9B (Q4_K_M) is the default when it is installed.

The other six groups use isolated prototype rules in lab/scenarios.py. They illustrate planned behavior and do not test saved games, actual conversations, model timeouts, or state across restarts. The suite runs without a GPU. Run the tests from a terminal with `.venv/bin/python -m unittest`.

## Simulation

Open [Simulation](http://127.0.0.1:8765/simulation) to assign Sleep, Rest, Study, Train, Eat or Gather. The camp shows each character’s activity and a short line. Select a name to focus their card. Characters are PNG files in `art/characters` (one image pixel per dot, transparent background, about 60 pixels tall), so you can replace any of them. `-rest` files are the closed-eye versions used for sleep. The full-size drawings are in `art/original-size`. Advance game time in steps or use **Next finish** to reach the first activity finish. Finished activities update your saved characters and journal.

Turn on **NPCs choose** to let each character score available activities by needs, interests, personality, effort and recent repetition. A small saved-seed impulse can break close calls. Resting happens at camp or the inn, studying at the library and training at the training ground. Characters know only what they did, saw or were told, and prefer places without people they distrust. Ten minutes after meeting someone they dislike, NPCs may leave early if another place scores high enough. Idle NPCs reconsider every 30 minutes.

Each waking hour adds 4 sleepiness. From 85, sleepiness drains energy and mood. At camp or the inn, a one-hour rest is an awake break that restores a little energy. People can take breaks together. Eight hours of sleep restores energy and health and relieves sleepiness, fatigue, stress and pain. Sleep is available from 30 sleepiness between 22:00 and 06:00, from 75 otherwise, or whenever fatigue reaches 80 or energy falls to 20. Night favors sleep, but hunger, injuries and personal priorities still matter. Sleepers miss events around them and cannot be interrupted by others.

Hunger rises by 5 each waking hour and half as fast during sleep. From 70 it drains energy and mood. At 25 hunger an NPC can eat at camp for half an hour, using one portion and reducing hunger by 50. Two hours gathering in the forest brings back three portions. Camp starts with six and holds twenty. Away from camp, characters rely on the count they last saw.

**New game** resets the characters, relationships, clock and journal. It first copies your save to `backups/`. To go back, stop the dashboard and copy a backup over `campfire.sqlite3`.

### Who decides

Choose a local model beside **NPCs choose** and each character decides for itself. The model gets that character's wants, state, situation and memories, plus the actions that are possible right now. It picks one, with a private reason and a spoken line. Code only checks the choice and applies the results. If the model stops answering, scores decide the rest of that step. **By scores** is instant and needs no model. A character's **ambitions** in the relationship editor replace the built-in want.

With scores or a model, characters can talk, agree to do something together, and help each other. Anyone in the same place can see that someone looks hurt, tired or hungry, and may offer to treat their wounds or cook for them at camp. Cooking uses one portion and reduces hunger by 60. Characters can look for someone they saw in need within the last four hours, once per person every six hours. The other decides whether to accept. Help takes both of them half an hour, and the same kind of help works once every four hours. Both remember it, or the refusal.

### Memory

Characters use sightings for four hours when deciding where to go. Each remembers episodes they experienced, witnessed or heard about. Small moments fade over days, while betrayals and rescues stay vivid. Repeated personal experiences over the last 30 days can form an impression. Recent experiences also affect how welcome someone’s company feels. Characters draw these memories from their own observations whenever they need them.
