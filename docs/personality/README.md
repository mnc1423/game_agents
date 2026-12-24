# NPC personality and attributes

[Back to setup](../../README.md) · [Personality layers](#personality-layers) · [Starting profiles](#starting-profiles) · [Attribute reference](#attribute-reference) · [Reading a vote](#reading-a-vote)

## Personality layers

A Cleric can care deeply about injured travelers and still distrust the Knight who betrayed them. **Compassion** describes the Cleric’s general priorities. **Trust** describes how the Cleric feels about one particular partner. **Anger** describes how the Cleric feels right now.

The six editor tabs group fields by subject. The layers below explain how those fields change and what persists. All saved values survive a restart. Time passing alone does not change them.

| Layer | What it represents | Current behavior |
|---|---|---|
| Core personality | The character’s starting disposition, such as the Cleric’s compassion | Class defaults seed a new profile. The saved traits remain editable. A separately protected core is planned. |
| Learned personality | Habits shaped by repeated experiences | Three net failures raise saved caution by 2. Three net successes lower it by 2. The counter resets after either change. Other personality traits currently change through edits. |
| Emotions | Immediate reactions such as anger, fear or gratitude | Events can change several feelings at once. A rescue raises gratitude, while betrayal raises anger and sadness. |
| Mental state | Confidence and ability to cope | A failed quest lowers confidence and raises stress. Success helps rebuild confidence. Rest relieves stress. |
| Physical state | Readiness to act | Fatigue affects the pair. Zero health or energy forces that individual to rest. |
| Interests and goals | Activities the character prefers and what they want to achieve | Numeric preferences affect votes. Ambitions, likes and dislikes guide dialogue. |
| Relationships | Feelings toward a specific person | Each direction has its own scores. A change from Cleric to Knight leaves Knight to Cleric unchanged. |
| Episodic memory | What happened, who was involved and what the NPC remembers | The journal records events and edits. Votes use the resulting scores. Personal recall of specific incidents is planned. |

**Planned separation of core and learned traits.** A future version could store the original disposition and learned changes separately, limit how far traits drift, and gradually move them back toward baseline. Today the editor shows one saved value per trait. Only caution currently evolves automatically through repeated quest outcomes.

### Example of a betrayal

With a fresh profile, select **Cleric → Knight** and record **Betrayed by Knight**. This saves an event immediately.

| Value | Before | After | Layer |
|---|---:|---:|---|
| Cleric’s compassion | 45 | 45 | Personality |
| Cleric’s anger | 0 | 25 | Emotions |
| Cleric’s trust in Knight | 50 | 20 | Relationships |
| Knight’s trust in Cleric | 50 | 50 | Reverse relationship |

At the default forgivingness of 50, **Accept apology** then raises the Cleric’s trust to 25 and lowers resentment from 30 to 15. The journal keeps the original betrayal. Each betrayal accepts one apology. Further apologies change nothing until there is a new grievance. Raising resentment in the editor also opens one.

## Starting profiles

These are the values assigned when a character is first created. Editing a saved profile does not rewrite these defaults.

| Character | Caution | Compassion | Pride | Duty |
|---|---:|---:|---:|---:|
| Wizard | 30 | 36 | 0 | 10 |
| Knight | 8 | 12 | 32 | 24 |
| Cleric | 20 | 45 | 5 | 22 |
| Ranger | 10 | 15 | 40 | 15 |

## Attribute reference

The [relationship editor](http://127.0.0.1:8765/graph) has **43 numeric fields per character**, **9 per directed relationship** and **3 text fields per character**. Each slider runs from 0 to 100. A higher value means more of the named quality, including drawbacks such as pain. The tables describe what happens when you raise one value while holding the others constant.

[Personality](#personality) · [Emotions](#emotions) · [Mental state](#mental-state) · [Physical state](#physical-state) · [Interests](#interests) · [Relationships](#relationships)

### Reading a vote

Live votes with a margin from −5 to +5 can gain or lose up to 5 points from impulse. The save, pair, mission, voter’s numeric traits and bonds toward the partner determine the roll. Changing fatigue or restarting never rerolls it. Scenario Lab is roll-free.

Each character starts with 65 points, adds the mission trait, then subtracts caution and the highest fatigue value among both characters and the test slider. The backend adds the remaining personal and relationship adjustments. A total of **zero or more** means join, subject to the physical limits below. Small edits may leave the score unchanged because the backend rounds groups of adjustments.

For example, at 50 fatigue with original profiles, Wizard scores 65 + 10 duty − 30 caution − 50 fatigue = **−5** on Forest patrol. Switching to Lost child replaces 10 duty with 36 compassion, bringing her to **+21**.

### Personality

These traits describe how a character usually approaches decisions. The first four mission and risk traits have character-specific starting values. Other personality sliders start at 50.

| Attribute | Meaning | Effect of a higher value |
|---|---|---|
| Caution | Concern about risk | Subtracts one point per unit on every mission. Three net quest failures raise it by two. Three net successes lower it by two. |
| Duty | Commitment to responsibilities | Adds one point per unit on Forest patrol. |
| Compassion | Concern for others in need | Adds one point per unit on Lost child. |
| Pride | Desire to prove oneself | Adds one point per unit on Arena challenge. |
| Courage | Willingness to face danger | Raises willingness across missions, even when the character feels afraid. |
| Greed | Drive to acquire rewards | Raises willingness on Arena challenge. |
| Honesty | Inclination to speak truthfully | Can guide dialogue. It has no direct vote effect or guaranteed truth check. |
| Loyalty | Commitment to companions | Raises willingness to join. |
| Patience | Tolerance for delay or frustration | Raises willingness slightly. |
| Curiosity | Desire to investigate | Raises willingness on Forest patrol and Lost child. |
| Sociability | General enjoyment of company | Raises willingness to join group activities. |
| Independence | Comfort acting without support | Reduces the bonus from dependence on this partner. |
| Forgivingness | Readiness to let go of a grievance | An accepted apology removes more resentment, from 5 points at 0 to 25 at 100. |
| Optimism | Habit of expecting favorable outcomes | Raises willingness across missions. |

### Emotions

These describe current feelings. They can coexist. An NPC can feel grateful for a rescue and still be afraid. Mood and happiness start at 50. The other emotions start at 0.

| Attribute | Meaning | Effect of a higher value |
|---|---|---|
| Mood | Overall emotional wellbeing | Raises morale. Quest outcomes, rescue, betrayal and helping villagers can change it. |
| Happiness | Enjoyment or satisfaction | Raises willingness. Helping villagers increases it. |
| Sadness | Distress after loss or disappointment | Lowers willingness. Failures increase it and successes reduce it. |
| Anger | Frustration or outrage | Lowers willingness. Betrayal increases it and accepting an apology reduces it. |
| Fear | Alarm about an immediate threat | Strongly lowers willingness. |
| Anxiety | Worry about what might happen | Lowers willingness. |
| Jealousy | Unease about losing attention or standing | Lowers willingness slightly. |
| Embarrassment | Discomfort about being judged | Lowers willingness slightly. |
| Gratitude | Appreciation for help received | Raises willingness. Being rescued increases it. |
| Loneliness | Unmet need for company | Raises willingness to seek company on a mission. |
| Excitement | Enthusiasm about taking action | Raises willingness. |

### Mental state

These fields describe current self-belief and capacity to cope. Stress starts at 0. The others start at 50.

| Attribute | Meaning | Effect of a higher value |
|---|---|---|
| Confidence | Belief in the ability to succeed | Raises morale. Quest failures reduce it and successes rebuild it. |
| Motivation | Drive to pursue a goal | Raises willingness. Helping villagers increases it. |
| Stress | Accumulated pressure | Lowers willingness. Success and rest relieve it. |
| Resilience | Capacity to handle setbacks | Raises willingness during voting. It does not change recovery speed. |
| Self-esteem | Sense of personal worth | Raises willingness slightly. |
| Hope | Belief that things can improve | Raises willingness. Successful quests increase it. |

### Physical state

Health and energy start at 100. The other physical fields start at 0. **Rest at camp** affects only the selected character.

| Attribute | Meaning | Effect of a higher value |
|---|---|---|
| Health | Physical wellbeing | Improves readiness. At zero this character must rest. |
| Fatigue | Accumulated exhaustion | Reduces both votes. At 95 or above both rest. Camp rest removes 40 points. |
| Hunger | Need for food | Lowers willingness. |
| Sleepiness | Immediate need for sleep | Lowers willingness. Camp rest removes 40 points. |
| Pain | Current physical discomfort | Lowers willingness. Camp rest removes 5 points. |
| Energy | Available stamina | Improves readiness. At zero this character must rest. Camp rest restores 30 points. |

### Interests

These sliders describe what the character enjoys or values. All six start at 50. The three optional text fields start empty and accept up to 120 characters each.

| Attribute | Meaning | Current use |
|---|---|---|
| Combat | Enjoyment of fighting | Raises willingness most on Arena challenge and slightly on Forest patrol. |
| Wealth | Interest in material rewards | Raises willingness on Arena challenge. |
| Knowledge | Interest in learning and investigation | Raises willingness on Forest patrol and Lost child. |
| Adventure | Preference for exploration | Raises willingness across missions. |
| Social | Preference for shared activities | Raises willingness to join a group. |
| Comfort | Preference for ease and rest | Lowers willingness to leave camp. |
| Ambitions | Long-term goals | Dialogue context, such as becoming a guild captain. |
| Likes | People, things or activities the character enjoys | Dialogue context, such as quiet forest trails. |
| Dislikes | Things the character tends to avoid | Dialogue context, such as crowded taverns. |

### Relationships

Each value belongs to one direction. **Wizard → Knight** describes Wizard’s view of Knight. Trust, friendship and respect start at 50. The other relationship fields start at 0.

| Attribute | Meaning | Effect of a higher value |
|---|---|---|
| Trust | Belief that the partner is reliable | Raises willingness to join that partner. Betrayal reduces it. |
| Friendship | Strength of the social bond | Raises willingness. Rescues and helping villagers together increase it. |
| Resentment | Lingering grievance against the partner | Lowers willingness. An accepted apology reduces it. |
| Respect | Regard for the partner’s abilities or conduct | Raises willingness. Being rescued by the partner increases it. |
| Affection | Warmth toward the partner | Raises willingness to accompany them. |
| Attraction | Romantic interest in the partner | Can guide dialogue. It has no direct vote effect. |
| Rivalry | Competitive tension with the partner | Lowers willingness to cooperate. |
| Dependence | Reliance on the partner’s support | Raises willingness to accompany them, especially with low independence. |
| Familiarity | Experience interacting with this partner | Raises willingness slightly. Each recorded experience adds one point. |

### How dialogue uses attributes

The backend decides the votes before asking the selected model to speak. Each refusal records its cause, such as fatigue, relationship or caution, and the prompt asks the character to give that reason. The prompt includes mood, confidence, trust and resentment, plus up to five other numeric attributes that differ most from their catalog defaults. It also includes nonempty ambitions, likes and dislikes. A dialogue cue may influence wording without appearing explicitly in a reply.

See [attributes.py](../../attributes.py) for defaults and weights, [personalities.py](../../personalities.py) for the base vote, [world.py](../../world.py) for saved state and event effects, and [check_model.py](../../check_model.py) for dialogue generation.
