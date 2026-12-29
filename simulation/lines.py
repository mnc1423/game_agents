"""Short camp remarks, stable for the life of an event."""
from hashlib import sha256

# Idle, rest, study, train, eat, gather, sleep, work, dine, buy food, buy bandages, buy medicine, take medicine,
# search, shelter, call out, try to get home, keep watch
ACTIONS = {
    "Wizard": (("Silence, at last.", "No spells pending."),
               ("A pause between spells.", "Still thinking."),
               ("Another dubious footnote.", "The margins are more interesting."),
               ("Precision before spectacle.", "One spell, repeated precisely."),
               ("A measured bite.", "Soup merits study."),
               ("Edible, I think.", "An excellent mushroom."),
               ("Dreams await.", "Books closed for bed."),
               ("Tankards, alphabetized.", "Scrubbing by hand. How novel."),
               ("The stew is worth the coin.", "Someone else cooked. Good."),
               ("Bread, cheese, no nonsense.", "The market, mercifully brief."),
               ("Linen. Prudent.", "Bandages, before they are needed."),
               ("An apothecary. At last.", "A remedy, reasonably priced."),
               ("Bitter. Naturally.", "One dose, as directed."),
               ("Footprints. Recent ones.", "Someone passed this way."), ("Damp, but it will do.", "I shall wait here a while."),
               ("Hello? Anyone?", "A little help, if convenient."), ("North, or possibly not.", "That tree looks familiar."),
               ("I see further than thieves think.", "Eyes open. Ears too.")),
    "Knight": (("Who challenges me next?", "My record stands."),
               ("Even champions take breaks.", "Armor off for a spell."),
               ("I'll master this tactic.", "A chapter ahead!"),
               ("Beat my time!", "Watch my blade!"),
               ("Fuel for battle!", "Pass the bread!"),
               ("One more basket!", "These are good berries!"),
               ("Off duty till dawn.", "Time for some sleep."),
               ("Honest work!", "I can carry four barrels!"),
               ("A meal I earned!", "Bring me the big plate!"),
               ("I'll carry the lot!", "Off to market!"),
               ("Bandages. Just in case.", "Even heroes need wrapping!"),
               ("Medicine run!", "I'll be quick about it!"),
               ("Down in one!", "Ugh. Foul stuff!"),
               ("I'll find them!", "Shout if you hear me!"), ("Just catching my breath.", "I've slept on worse."),
               ("Over here!", "Hey! Anyone there?"), ("I can walk it off!", "Home is this way. I think."),
               ("Nobody gets past me!", "Come back, thief. I dare you.")),
    "Cleric": (("Come sit with me.", "There's room by the fire."),
               ("A quiet moment, dear.", "I'll breathe slowly here."),
               ("Let's learn this remedy.", "A page on healing herbs."),
               ("Steady hands, gentle steps.", "Practice with me, gently."),
               ("Lovely warm soup.", "A quiet meal."),
               ("Enough for everyone.", "Fresh herbs for supper."),
               ("Sleep well, dear.", "Peaceful dreams."),
               ("Let me clear that table.", "A little work, gladly done."),
               ("Such a kind cook here.", "A warm plate at the inn."),
               ("Fresh loaves for everyone.", "Something nice from market."),
               ("Clean linen saves lives.", "Bandages for my satchel."),
               ("The right herbs, I hope.", "A remedy from the apothecary."),
               ("This will help, given time.", "A small sip, then rest."),
               ("Where are you, dear?", "Please be safe."), ("I'll rest my leg a little.", "Someone will come."),
               ("Can anyone hear me?", "Help! Please!"), ("One careful step at a time.", "I must get back to them."),
               ("Sleep easy. I'm awake.", "I'll mind the fire tonight.")),
    "Ranger": (("Which trail next?", "Anything moving out there?"),
               ("Boots off for now.", "A quick stop here."),
               ("Where does this lead?", "Another map to conquer!"),
               ("Three arrows, one mark!", "Watch this quick draw!"),
               ("Gone in a flash!", "Delicious!"),
               ("Berries over here!", "Found a whole patch!"),
               ("Bedroll ready!", "Dreaming of trails."),
               ("Coming through, hot soup!", "Coins, coins, coins!"),
               ("Best pie in town!", "Hot food, no washing up!"),
               ("Market dash!", "Race you to town!"),
               ("Wraps for scrapes!", "Quick bandage run!"),
               ("Medicine dash!", "Back with a cure!"),
               ("Bleh! Tastes like mud!", "Gulp and done!"),
               ("Tracks! This way!", "Hellooo? Anyone here?"), ("Cozy little hollow!", "Leg first, trail later."),
               ("Oi! Over here!", "Yoo-hoo! Lost ranger!"), ("Was it left at the stream?", "I never get lost! Mostly!"),
               ("Nothing sneaks past me!", "Here, thiefy thiefy!")),
}

REASONS = {
    "Wizard": dict(avoid=("Avoiding someone.", "Better without them."), join=("Tolerable company.", "Good company."),
                   tired=("I'm tired.", "Running low."), personality=("Habit dictates.", "Method suits me."), interest=("Curious.", "Intriguing."),
                   impulse=("A whim.", "Sudden fancy.")),
    "Knight": dict(avoid=("Not near them!", "Not with them!"), join=("Good company!", "My friends await!"),
                   tired=("I'm weary.", "I'm tired."), personality=("Duty calls!", "Pride demands it!"), interest=("I'm keen!", "I'm curious!"),
                   impulse=("Sudden urge!", "A whim!")),
    "Cleric": dict(avoid=("I need some distance.", "Best apart today."), join=("Friends are near.", "Good company."),
                   tired=("I'm tired.", "I feel weary."), personality=("Care comes naturally.", "Patience suits me."), interest=("I'm curious.", "I'm drawn here."),
                   impulse=("A little whim.", "A sudden fancy.")),
    "Ranger": dict(avoid=("Keeping my distance!", "Dodging someone!"), join=("Good company!", "Friends ahead!"),
                   tired=("I'm spent.", "I'm worn out."), personality=("Adventure calls!", "I'm restless!"), interest=("Looks exciting!", "I'm hooked!"),
                   impulse=("Wild whim!", "Sudden urge!")),
}

# Low feelings favor rest, drive favors study, and heat favors training.
FEELINGS = {
    "Wizard": dict(rest=("Uneasy today.", "Nerves again."), study=("Unusually driven.", "Focus comes easily."),
                   train=("Something stirs.", "Restless hands.")),
    "Knight": dict(rest=("Low spirits.", "Not myself today."), study=("I'm determined!", "Nothing stops me!"),
                   train=("I'm fired up!", "Heart racing!")),
    "Cleric": dict(rest=("My heart aches.", "I'm uneasy."), study=("I feel inspired.", "I feel hopeful."),
                   train=("I feel stirred.", "Feelings run high.")),
    "Ranger": dict(rest=("I'm feeling low.", "I'm on edge."), study=("I'm all fired up!", "I'm pumped!"),
                   train=("I'm stirred up!", "I need to move!")),
}


def line(name, kind, cause, key) -> str:
    index = sha256(key.encode()).digest()[0] % 2
    action = ACTIONS.get(name, ACTIONS["Wizard"])[("idle", "rest", "study", "train", "eat", "gather", "sleep", "work", "dine", "buy food", "buy bandages", "buy medicine", "take medicine",
                                                       "search", "shelter", "call out", "try to get home", "keep watch").index(kind)][index]
    reasons = REASONS.get(name, {}) | dict(feelings=FEELINGS.get(name, {}).get(kind),
                                          hungry=("I'm hungry.", "Time to eat."),
                                          worried=("I'm worried.", "Someone is missing."))
    reason = reasons.get(cause)
    return reason[index] + " " + action if reason else action
