"""Scenario fixtures, independent expectations and small previews of planned rules."""
from lab.awareness import (CONDITIONS, HELPED, help_saves, helping, ASKED, DOING, talking, talk_saves, ARRIVALS, BONDS, EPISODES, NAMES, PLACES, SOURCES, memory, memory_saves,
                       situation, situation_saves, state, state_saves, WEATHER, storm, storm_saves, TOLD, town, town_saves,
                           WHO, sick, sick_saves, missing, missing_saves, short, shortage_saves,
                           APOLOGIES, apologizing, apology_saves, CAUSES, MOODS, quest, quest_saves, WENT, TOGETHER, liking, liking_saves, HEARD, STANDING, planning, plan_saves, AFTER, apart, distance_saves, STEPS, goal, goal_saves, BETWEEN, owing, favor_saves, LEARNED, stolen, theft_saves, afraid, fear_saves, FELT, moved, feeling_saves, DANGER, attacked, attack_saves,
                           GUESTS, visited, visitor_saves, TIDINGS, tidings, tidings_saves)
from characters.personalities import MISSIONS, invitation
from characters.speech import context


def party(mission, fatigue):
    votes = invitation(fatigue, mission)
    return {name.title(): v["vote"] for name, v in votes.items()}


def negotiation(fatigue, bond, observed, present, pay, danger):
    protect = present and observed and fatigue >= 70 and bond >= 60
    return {"Scout": "object" if protect else "join",
            "Knight": "absent" if not present else "rest" if fatigue >= 90 else "join",
            "Rogue": "decline" if danger > 70 else "counter" if pay < 40 else "join"}


def conflict(location, apologies, rested, followup, truce):
    ready = apologies > 0 and rested
    resolved = ready and followup
    return {"Wizard": "join" if resolved or location != "Together" else
            "truce" if truce else "avoid",
            "Conflict": "resolved" if resolved else "ready" if ready else
            "waiting" if apologies else "open",
            "Apologies credited": min(1, apologies), "Memory": "retained"}


def companions(activity, knight, scholar, guard, ranger):
    if ranger and activity == "Dungeon":
        return {"Choice": "separate trips"}
    if activity == "Library" and scholar:
        return {"Choice": "scholar"}
    if knight:
        return {"Choice": "knight"}
    if guard:
        return {"Choice": "guard"}
    if activity == "Dungeon":
        return {"Choice": "seek defender"}
    return {"Choice": "scholar" if scholar else "solo"}


def growth(failures, chores, practice, rescues, rest):
    mood = min(100, max(0, 70 - 15*failures) + 10*chores + 10*rescues + 10*rest)
    confidence = min(100, max(0, 70 - 15*failures) + 10*practice + 20*rescues)
    return {"Mood": mood, "Confidence": confidence,
            "Caution": 42 if failures >= 3 else 40,
            "Mage": "ask for help" if confidence < 45 else "join"}


def social(together, ticks, interaction, accept):
    seen = set()
    lines = 0
    for _ in range(ticks):
        if not together or interaction in seen:
            break
        seen.add(interaction)
        lines += 2
    outcome = "quiet"
    if lines:
        if interaction == "Help":
            outcome = "Wizard declines"
        elif interaction == "Schedule change":
            outcome = "keep plans"
        else:
            outcome = "accepted" if accept else "declined"
    return {"Exchanges": len(seen), "Lines": lines, "Outcome": outcome}


def loop(mode, ticks):
    sequence = {"Repeat": ["offer"], "Alternate": ["offer", "decline"],
                "New lines": list("abcdef"), "Timeout": ["timeout"]}[mode]
    seen = set()
    stop = "idle"
    for i in range(ticks):
        action = sequence[i % len(sequence)]
        if action in seen:
            stop = "repeat"
            break
        seen.add(action)
        if action == "timeout":
            stop = "fallback"
            break
        if len(seen) == 4:
            stop = "budget"
            break
    return {"Calls": len(seen), "Stop": stop}


# Fields are ordered to match the preset inputs. Numeric limits are inclusive.
GROUPS = {
    "Party votes": (party, dict(mission=list(MISSIONS), fatigue=100), []),
    "State awareness": (state, dict(character=NAMES, fatigue=100, energy=100, pain=100,
        sadness=100, anger=100, motivation=100, health=100), [
        ("Exhausted Wizard", ["Wizard",80,20,0,0,0,50,100], ["study · library","rest · camp","tired"]),
        ("Angry Wizard", ["Wizard",0,100,0,0,95,50,100], ["study · library","train · training ground","feelings"]),
        ("Angry but exhausted", ["Wizard",80,20,0,0,95,50,100], ["study · library","rest · camp","tired"]),
        ("Slightly tired", ["Wizard",15,85,0,0,0,50,100], ["study · library","study · library","interest"]),
        ("Exhausted Knight", ["Knight",80,20,0,0,0,50,100], ["train · training ground","rest · camp","tired"]),
        ("Knight in pain", ["Knight",0,100,80,0,0,50,100], ["train · training ground","study · library","interest"]),
        ("Angry Knight", ["Knight",0,100,0,0,95,50,100], ["train · training ground","train · training ground","feelings"]),
        ("Badly hurt", ["Wizard",0,100,0,0,0,50,10], ["study · library","rest · camp","tired"])]),
    "Situation awareness": (situation, dict(character=NAMES, fatigue=100, other=NAMES, bond=list(BONDS),
        place=list(PLACES), timing=ARRIVALS, noticed=True, hours=12), [
        ("Betrayer in the library", ["Wizard",0,"Knight","Betrayer","library","Already there",True,0],
            ["study · library","train · training ground","Knight is at the library","avoiding them"]),
        ("Betrayer nobody noticed", ["Wizard",0,"Knight","Betrayer","library","Already there",False,0],
            ["study · library","study · library","nothing","interest"]),
        ("Seen 3 hours ago", ["Wizard",0,"Knight","Betrayer","library","Already there",True,3],
            ["study · library","train · training ground","Knight is at the library","avoiding them"]),
        ("Seen 5 hours ago", ["Wizard",0,"Knight","Betrayer","library","Already there",True,5],
            ["study · library","study · library","nothing","interest"]),
        ("Betrayer somewhere else", ["Wizard",0,"Knight","Betrayer","training ground","Already there",True,0],
            ["study · library","study · library","Knight is at the training ground","interest"]),
        ("Neutral person there", ["Wizard",0,"Knight","Neutral","library","Already there",True,0],
            ["study · library","study · library","Knight is at the library","interest"]),
        ("Tired, betrayer at camp", ["Wizard",70,"Knight","Betrayer","camp","Already there",True,0],
            ["rest · camp","rest · inn","Knight is at camp","avoiding them"]),
        ("Tired, friend at the inn", ["Wizard",70,"Cleric","Friend","inn","Already there",True,0],
            ["rest · camp","rest · inn","Cleric is at the inn","joining them"]),
        ("Betrayer walks in", ["Wizard",0,"Knight","Betrayer","library","Walks in later",True,0],
            ["study · library","train · training ground","Knight is at the library","avoiding them"]),
        ("Friend walks in", ["Wizard",0,"Cleric","Friend","library","Walks in later",True,0],
            ["study · library","study · library","Cleric is at the library","interest"])]),
    "Memory": (memory, dict(character=NAMES, other=NAMES, event=list(EPISODES), times=10, days=60, source=SOURCES), [
        ("Betrayed yesterday", ["Wizard","Knight","They betrayed me",1,1,"Lived it"], ["clearly","none",-4]),
        ("Betrayed two months ago", ["Wizard","Knight","They betrayed me",1,60,"Lived it"], ["clearly","none",-3]),
        ("Betrayed twice", ["Wizard","Knight","They betrayed me",2,1,"Lived it"], ["clearly","none",-4]),
        ("Betrayed again and again", ["Wizard","Knight","They betrayed me",3,1,"Lived it"], ["clearly","Knight keeps betraying you.",-4]),
        ("Rescued last week", ["Knight","Cleric","They rescued me",1,7,"Lived it"], ["clearly","none",4]),
        ("Helped together, 2 days ago", ["Cleric","Ranger","We helped villagers",1,2,"Lived it"], ["vaguely","none",1]),
        ("Helped together, 8 days ago", ["Cleric","Ranger","We helped villagers",1,8,"Lived it"], ["nothing","none",0]),
        ("Helped together every day", ["Cleric","Ranger","We helped villagers",5,1,"Lived it"], ["clearly","You often help villagers with Ranger.",1]),
        ("Small moment, 3 days ago", ["Ranger","Wizard","We spent time together",1,3,"Lived it"], ["nothing","none",0]),
        ("Saw a betrayal", ["Cleric","Knight","They betrayed me",1,1,"Saw it"], ["clearly","none",0]),
        ("Heard about a betrayal", ["Cleric","Knight","They betrayed me",1,1,"Was told"], ["clearly","none",0]),
        ("Never happened", ["Wizard","Knight","They betrayed me",0,1,"Lived it"], ["nothing","none",0])]),
    "Talking": (talking, dict(character=NAMES, other=NAMES, bond=list(BONDS), doing=DOING, asked=ASKED), [
        ("At camp", ["Wizard","Cleric","Neutral","Nothing","Never"], [True,"they are here"]),
        ("Reading", ["Knight","Wizard","Friend","Studying","Never"], [True,"they are here"]),
        ("Practicing", ["Ranger","Knight","Neutral","Training","Never"], [True,"they are here"]),
        ("Asleep", ["Wizard","Knight","Friend","Sleeping","Never"], [False,"they are asleep"]),
        ("Recent chat", ["Wizard","Ranger","Neutral","Nothing",ASKED[1]], [False,"they talked recently"]),
        ("Turned down", ["Cleric","Wizard","Friend","Studying",ASKED[2]], [False,"they were turned down"]),
        ("Old betrayal", ["Wizard","Knight","Betrayer","Nothing","Never"], [True,"they are here"])]),
    "Helping": (helping, dict(character=NAMES, other=NAMES, bond=list(BONDS), condition=list(CONDITIONS), before=HELPED), [
        ("Hurt friend", ["Cleric","Wizard","Friend","Hurt","Never"], ["treat their wounds or take them to the healer or fetch the healer","it shows"]),
        ("Tired companion", ["Ranger","Knight","Neutral","Tired","Never"], ["cook for them","it shows"]),
        ("Tired and hurt", ["Wizard","Cleric","Neutral","Tired and hurt","Never"], ["treat their wounds or cook for them or take them to the healer or fetch the healer","it shows"]),
        ("Hurt betrayer", ["Wizard","Knight","Betrayer","Hurt","Never"], ["treat their wounds or take them to the healer or fetch the healer","it shows"]),
        ("Nobody needs help", ["Cleric","Ranger","Friend","Fine","Never"], ["nothing","they look fine"]),
        ("Just helped", ["Cleric","Knight","Neutral","Hurt",HELPED[1]], ["take them to the healer or fetch the healer","they were just helped"]),
        ("Turned down", ["Cleric","Knight","Neutral","Hurt",HELPED[2]], ["nothing","they turned help down"])]),
    "Storm": (storm, dict(character=NAMES, weather=WEATHER, place=["camp", "library", "inn"], food=20, hunger=100, fatigue=100), [
        ("Clouds, food is short", ["Knight","Clouds gather","camp",3,20,0], ["train · training ground","gather · forest","the clouds"]),
        ("Clouds, enough food", ["Knight","Clouds gather","camp",12,20,0], ["train · training ground","train · training ground","the clouds"]),
        ("Clouds nobody mentioned", ["Wizard","Clouds gather","library",3,20,0], ["study · library","study · library","nothing"]),
        ("Storm closes training", ["Knight","Storm","camp",6,20,0], ["train · training ground","study · library","the storm"]),
        ("Storm, a little tired", ["Ranger","Storm","camp",6,20,30], ["train · training ground","rest · camp","the storm"]),
        ("Storm, food has run out", ["Cleric","Storm","camp",0,60,0], ["gather · forest","dine · inn","the storm"]),
        ("Storm, already indoors", ["Wizard","Storm","library",6,20,0], ["study · library","study · library","the storm"])]),
    "Town": (town, dict(character=NAMES, coins=100, food=20, hurt=True, told=TOLD), [
        ("Spare coins, food is short", ["Wizard",24,1,False,"Nothing"], ["work · inn","buy food · town","food or bandages or medicine or potions"]),
        ("Told that food sold out", ["Wizard",24,1,False,"Food has sold out"], ["work · inn","gather · forest","bandages or medicine or potions"]),
        ("Few coins, food is short", ["Wizard",10,1,False,"Nothing"], ["work · inn","gather · forest","food or bandages or medicine or potions"]),
        ("Enough food", ["Knight",24,12,False,"Nothing"], ["work · inn","train · training ground","food or bandages or medicine or potions"]),
        ("Someone is hurt", ["Cleric",24,12,True,"Nothing"], ["work · inn","buy bandages · town","food or bandages or medicine or potions"]),
        ("Someone is hurt, too few coins", ["Cleric",4,12,True,"Nothing"], ["work · inn","work · inn","food"])]),
    "Sickness": (sick, dict(character=NAMES, who=WHO, illness=100, medicine=3, coins=100), [
        ("Falling ill", ["Knight",WHO[0],60,0,24], ["train · training ground","rest · camp",False]),
        ("Ill with medicine", ["Knight",WHO[0],60,1,24], ["train · training ground","take medicine · camp",False]),
        ("Nearly over it, no medicine", ["Ranger",WHO[0],35,0,24], ["train · training ground","buy medicine · town",False]),
        ("Companion is sick", ["Cleric",WHO[1],60,0,24], ["study · library","buy medicine · town",True]),
        ("Companion is sick, medicine at hand", ["Cleric",WHO[1],60,1,24], ["study · library","study · library",True]),
        ("Companion is sick, too few coins", ["Wizard",WHO[1],60,0,4], ["work · inn","work · inn",True]),
        ("Hardly shows", ["Cleric",WHO[1],20,0,24], ["study · library","study · library",False])]),
    "Missing person": (missing, dict(character=NAMES, other=NAMES, bond=["Friend", "Neutral", "Betrayer"], hours=48, fatigue=100, looked=True), [
        ("A friend is missing", ["Cleric","Knight","Friend",9,20,False], ["study · library","search · old quarry",True]),
        ("Hardly noticed yet", ["Cleric","Knight","Friend",4,20,False], ["study · library","study · library",False]),
        ("Nobody special", ["Knight","Ranger","Neutral",12,20,False], ["train · training ground","search · waterfall",True]),
        ("Already looked there", ["Knight","Ranger","Neutral",12,20,True], ["train · training ground","search · old quarry",True]),
        ("Someone who betrayed them", ["Ranger","Wizard","Betrayer",12,20,False], ["train · training ground","train · training ground",True]),
        ("Too tired to go", ["Cleric","Knight","Friend",9,75,False], ["rest · camp","rest · camp",True])]),
    "Food shortage": (short, dict(character=NAMES, food=20, hunger=100, coins=100, pact=True), [
        ("Leaves food for others", ["Cleric",3,45,24,False], ["eat · camp","dine · inn",True]),
        ("Very hungry, agreement or not", ["Cleric",3,80,24,True], ["eat · camp","eat · camp",True]),
        ("A trip hardly pays", ["Cleric",3,30,24,False], ["gather · forest","study · library",True]),
        ("Hungry and nearly broke", ["Wizard",1,45,3,False], ["gather · forest","work · inn",False]),
        ("Stores are empty", ["Knight",0,30,24,False], ["buy food · town","buy food · town",True])]),
    "Theft": (stolen, dict(character=NAMES, other=NAMES, bond=["Friend", "Neutral", "Betrayer"], learned=LEARNED, fatigue=100), [
        ("Nobody knows who", ["Cleric","Knight","Neutral",LEARNED[0],20], ["study · library","keep watch · camp",True]),
        ("Saw the thief", ["Wizard","Ranger","Neutral",LEARNED[1],20], ["study · library","study · library",False]),
        ("Beside someone who betrayed them", ["Knight","Ranger","Betrayer",LEARNED[0],20], ["train · training ground","train · training ground",True]),
        ("Leaves it to others", ["Ranger","Wizard","Neutral",LEARNED[0],20], ["train · training ground","train · training ground",True]),
        ("Too tired to guard", ["Wizard","Ranger","Neutral",LEARNED[0],75], ["rest · camp","rest · camp",True])]),
    "Attack": (attacked, dict(character=NAMES, other=NAMES, bond=["Friend", "Neutral", "Betrayer"], danger=DANGER, health=100, fear=100), [
        ("Tracks were found", ["Knight","Cleric","Friend",DANGER[0],100,0], ["train · training ground","prepare defenses · camp",False]),
        ("A fighter under attack", ["Knight","Cleric","Friend",DANGER[1],100,20], ["train · training ground","defend · camp",True]),
        ("A cautious mind", ["Wizard","Knight","Neutral",DANGER[1],100,20], ["study · library","hide · camp",True]),
        ("Badly hurt", ["Knight","Cleric","Friend",DANGER[1],25,40], ["rest · camp","hide · camp",True]),
        ("Terrified", ["Knight","Cleric","Friend",DANGER[1],100,90], ["buy potion · town","flee · inn",True]),
        ("A calm healer", ["Cleric","Knight","Neutral",DANGER[1],100,10], ["study · library","defend · camp",True])]),
    "Fear": (afraid, dict(character=NAMES, health=100, fear=100, potions=3, friend=["Nobody", *NAMES]), [
        ("Healed but still terrified", ["Wizard",100,85,3,"Nobody"], ["study · library","drink potion · camp",0]),
        ("Hurt and terrified", ["Wizard",40,85,3,"Nobody"], ["drink potion · camp","drink potion · camp",0]),
        ("Healed, a little afraid", ["Wizard",100,30,3,"Nobody"], ["study · library","study · library",3]),
        ("A proud fighter", ["Knight",100,60,3,"Nobody"], ["train · training ground","train · training ground",3]),
        ("Terrified without a potion", ["Cleric",100,85,0,"Nobody"], ["study · library","buy potion · town",0]),
        ("Terrified beside a friend", ["Wizard",100,85,0,"Knight"], ["study · library","hide behind · camp",0]),
        ("A proud fighter beside a friend", ["Knight",100,60,0,"Cleric"], ["train · training ground","study · library",0])]),
    "Grief and anger": (moved, dict(character=NAMES, feeling=FELT, strength=100, fatigue=100, sleepiness=100, hunger=100, beside=["Nobody", *NAMES]), [
        ("No appetite", ["Cleric","Grief",80,20,10,45,"Nobody"], ["eat · camp","buy medicine · town"]),
        ("Very hungry all the same", ["Cleric","Grief",80,20,10,80,"Nobody"], ["eat · camp","eat · camp"]),
        ("Could go back to bed", ["Wizard","Grief",80,50,40,10,"Nobody"], ["study · library","study · library"]),
        ("Work while exhausted", ["Knight","Grief",80,72,10,10,"Nobody"], ["rest · camp","rest · camp"]),
        ("Anger looks for a fight", ["Knight","Anger",90,65,10,10,"Nobody"], ["rest · camp","rest · camp"]),
        ("Beside the one who slapped them", ["Ranger","Anger",90,20,10,10,"Knight"], ["explore · waterfall","shout"]),
        ("A patient healer, slapped", ["Cleric","Anger",60,20,10,10,"Knight"], ["buy medicine · town","buy medicine · town"])]),
    "Visitors and jobs": (visited, dict(character=NAMES, other=NAMES, bond=["Friend", "Neutral", "Betrayer"], guest=GUESTS, coins=60, fatigue=100), [
        ("A curious mind", ["Wizard","Knight","Neutral",GUESTS[0],24,20], ["study · library","meet traveler · inn",False]),
        ("A gift for a friend", ["Cleric","Knight","Friend",GUESTS[0],40,20], ["study · library","buy trinket · inn",False]),
        ("Tired but curious", ["Wizard","Knight","Neutral",GUESTS[0],24,75], ["rest · inn","meet traveler · inn",False]),
        ("Bad company", ["Cleric","Knight","Betrayer",GUESTS[0],24,20], ["study · library","study · library",False]),
        ("A job and few coins", ["Knight","Ranger","Neutral",GUESTS[1],4,20], ["work · inn","work · inn",True]),
        ("Too tired for the job", ["Knight","Ranger","Neutral",GUESTS[1],4,75], ["rest · inn","rest · inn",False])]),
    "Festival and bad news": (tidings, dict(character=NAMES, other=NAMES, bond=["Friend", "Neutral", "Betrayer"], tiding=TIDINGS, loneliness=100, fatigue=100), [
        ("Music in town", ["Ranger","Knight","Friend",TIDINGS[0],20,20], ["train · training ground","attend festival · town",False]),
        ("Curious, not lonely", ["Wizard","Knight","Neutral",TIDINGS[0],0,20], ["study · library","attend festival · town",False]),
        ("Lonely", ["Wizard","Knight","Neutral",TIDINGS[0],80,20], ["study · library","attend festival · town",False]),
        ("Too tired to dance", ["Ranger","Knight","Friend",TIDINGS[0],20,85], ["rest · camp","rest · camp",False]),
        ("A letter from home", ["Knight","Cleric","Friend",TIDINGS[1],20,20], ["train · training ground","train · training ground",False]),
        ("A friend looks downcast", ["Cleric","Knight","Friend",TIDINGS[2],20,20], ["study · library","study · library",True])]),
    "Quests": (quest, dict(character=NAMES, other=NAMES, quest=list(CAUSES), state=MOODS), [
        (label, values, expected) for label, values, expected in (
            ("A cause close to their heart", ["Wizard","Cleric","find a child lost in the ruins","Fit"], ["study · library", "study · library", "accept 17 of 17"]), ("Danger for good pay", ["Ranger","Knight","drive the wolves out of the old mine","Fit"], ["train · training ground", "train · training ground", "accept 17 of 17"]),
            ("The one asked is worn out", ["Ranger","Knight","drive the wolves out of the old mine","Exhausted"], ["train · training ground", "train · training ground", "refuse 17 of 17"]), ("The one asked resents them", ["Ranger","Knight","drive the wolves out of the old mine","Resents them"], ["train · training ground", "train · training ground", "refuse 17 of 17"]),
            ("Someone unwelcome already comes", ["Ranger","Knight","drive the wolves out of the old mine","Keeps away from the third"], ["train · training ground", "train · training ground", "without:Wizard 17 of 17"]))]),
    "Favorite company": (liking, dict(character=NAMES, other=NAMES, activity=list(TOGETHER), went=list(WENT)), [
        (label, values, expected) for label, values, expected in (
            ("Training together went well", ["Cleric","Ranger","train","Went well"], ["10 of 17", "study · library", "17 of 17", "train · training ground"]), ("Training together went badly", ["Ranger","Cleric","train","Went badly"], ["17 of 17", "train · training ground", "11 of 17", "train · training ground"]),
            ("Studying together went well", ["Knight","Wizard","study","Went well"], ["8 of 17", "train · training ground", "16 of 17", "train · training ground"]), ("Never did it together", ["Cleric","Ranger","train","Never done"], ["10 of 17", "study · library", "10 of 17", "study · library"]))]),
    "Others' plans": (planning, dict(character=NAMES, other=NAMES, standing=STANDING, heard=HEARD), [
        (label, ["Wizard","Ranger",standing,heard], expected) for label, standing, heard, expected in (
            ("Told by someone they keep away from", STANDING[0], HEARD[0], ["study · library", "library", "train · training ground"]), ("Heard it from someone else", STANDING[0], HEARD[1], ["study · library", "library", "train · training ground"]),
            ("Saw them go elsewhere", STANDING[0], HEARD[2], ["study · library", "nowhere", "study · library"]), ("Nobody told them", STANDING[0], HEARD[3], ["study · library", "nowhere", "study · library"]), ("Told by a friend", STANDING[1], HEARD[0], ["study · library", "library", "study · library"]))]),
    "Keeping away": (apart, dict(character=NAMES, other=NAMES, after=AFTER, place=["library","camp"]), [
        (label, ["Wizard","Ranger",after,place], expected) for label, after, place, expected in (
            ("Just slapped, they are here", AFTER[0], "camp", ["keep away, ask for space", "study · library", "study · library"]), ("Just slapped, they went to the library", AFTER[0], "library", ["keep away", "study · library", "train · training ground"]),
            ("Keeps away, they are at the library", AFTER[1], "library", ["stop keeping away", "study · library", "train · training ground"]), ("Asked for space, they are here", AFTER[2], "camp", ["stop keeping away", "study · library", "study · library"]),
            ("Accepted an apology", AFTER[3], "library", ["stop keeping away", "study · library", "train · training ground"]), ("Decided it is over", AFTER[4], "library", ["nothing", "study · library", "study · library"]))]),
    "Apologies": (apologizing, dict(character=NAMES, other=NAMES, before=APOLOGIES), [
        ("Can apologize", ["Wizard","Knight",APOLOGIES[0]], [False,True]),
        ("Giving them time", ["Wizard","Knight",APOLOGIES[1]], [False,False]),
        ("A day has passed", ["Wizard","Knight",APOLOGIES[2]], [False,True])]),
    "Personal goals": (goal, dict(character=NAMES, step=STEPS, fatigue=100, food=20), [
        ("Something new to do", ["Ranger",STEPS[0],0,12], ["train · training ground","explore · waterfall","know every part of the deep forest · 0 of 3 parts explored"]),
        ("Supplies for later", ["Cleric",STEPS[0],0,12], ["study · library","buy medicine · town","be ready for any illness or wound · 0 of 2 doses of medicine and 0 of 2 rolls of bandages"]),
        ("The last step", ["Wizard",STEPS[2],0,12], ["study · library","attempt · library","master a difficult spell · All 12 hours of study done"]),
        ("Too tired for the last step", ["Knight",STEPS[2],75,12], ["rest · camp","rest · camp","break the record on the training course · All 12 hours of training done"]),
        ("No food comes first", ["Ranger",STEPS[0],0,0], ["buy food · town","buy food · town","know every part of the deep forest · 0 of 3 parts explored"])]),
    "Errands and debts": (owing, dict(character=NAMES, other=NAMES, between=BETWEEN, coins=100), [
        ("Too ill to go to town", ["Knight","Cleric",BETWEEN[0],24], ["nothing","errand:medicine"]),
        ("Out of coins", ["Ranger","Wizard",BETWEEN[1],24], ["nothing","borrow:coins"]),
        ("Back from town", ["Cleric","Ranger",BETWEEN[2],24], ["nothing","deliver:medicine"]),
        ("Can pay it back", ["Wizard","Knight",BETWEEN[3],24], ["nothing","delay:debt, repay"]),
        ("Cannot pay it back", ["Wizard","Knight",BETWEEN[3],6], ["nothing","delay:debt"]),
        ("They never paid", ["Knight","Ranger",BETWEEN[4],24], ["nothing","remind:debt, forgive"])]),
    "Negotiation": (negotiation, dict(fatigue=100, bond=100, observed=True,
        present=True, pay=200, danger=100), [
        ("Protect a friend", [80,90,True,True,60,20], ["object","join","join"]),
        ("Unseen fatigue", [80,90,False,True,60,20], ["join","join","join"]),
        ("Weak bond", [80,20,True,True,60,20], ["join","join","join"]),
        ("After rest", [30,90,True,True,60,20], ["join","join","join"]),
        ("Leave Knight home", [80,90,True,False,60,20], ["join","absent","join"]),
        ("Double pay", [80,90,True,True,120,20], ["object","join","join"]),
        ("Low pay", [30,90,True,True,15,20], ["join","join","counter"]),
        ("High danger", [30,90,True,True,60,90], ["join","join","decline"]),
        ("Knight exhausted", [95,90,True,True,60,20], ["object","rest","join"])]),
    "Reconciliation": (conflict, dict(location=["Together","Apart","Later"], apologies=10,
        rested=True, followup=True, truce=True), [
        ("Shared location", ["Together",0,False,False,False], ["avoid","open",0,"retained"]),
        ("Apart", ["Apart",0,False,False,False], ["join","open",0,"retained"]),
        ("Different times", ["Later",0,False,False,False], ["join","open",0,"retained"]),
        ("Repeated apologies", ["Together",5,False,True,False], ["avoid","waiting",1,"retained"]),
        ("Break honored", ["Together",1,True,False,False], ["avoid","ready",1,"retained"]),
        ("Forgive", ["Together",1,True,True,False], ["join","resolved",1,"retained"]),
        ("Temporary truce", ["Together",0,False,False,True], ["truce","open",0,"retained"])]),
    "Companions": (companions, dict(activity=["Dungeon","Library","Easy trip"],
        knight=True, scholar=True, guard=True, ranger=True), [
        ("Dungeon partner", ["Dungeon",True,True,False,False], ["knight"]),
        ("Research partner", ["Library",True,True,False,False], ["scholar"]),
        ("Knight resting", ["Easy trip",False,True,False,False], ["scholar"]),
        ("Other defender", ["Dungeon",False,True,True,False], ["guard"]),
        ("No defender", ["Dungeon",False,True,False,False], ["seek defender"]),
        ("Ranger objects", ["Dungeon",True,False,False,True], ["separate trips"])]),
    "Growth": (growth, dict(failures=10, chores=10, practice=10, rescues=10, rest=True), [
        ("Starting out", [0,0,0,0,False], [70,70,40,"join"]),
        ("Three defeats", [3,0,0,0,False], [25,25,42,"ask for help"]),
        ("Rest alone", [3,0,0,0,True], [35,25,42,"ask for help"]),
        ("Help villagers", [3,3,0,0,False], [55,25,42,"ask for help"]),
        ("Train and rescue", [3,3,2,1,False], [65,65,42,"join"])]),
    "Guild life": (social, dict(together=True, ticks=100,
        interaction=["Help","Schedule change","Compliment","Bouquet"],accept=True), [
        ("Offer help once", [True,100,"Help",False], [1,2,"Wizard declines"]),
        ("Different places", [False,100,"Help",False], [0,0,"quiet"]),
        ("Keep schedule", [True,10,"Schedule change",False], [1,2,"keep plans"]),
        ("Accept compliment", [True,10,"Compliment",True], [1,2,"accepted"]),
        ("Decline gift", [True,10,"Bouquet",False], [1,2,"declined"])]),
    "Loop guard": (loop, dict(mode=["Repeat","Alternate","New lines","Timeout"],ticks=100), [
        ("Same offer", ["Repeat",100], [1,"repeat"]),
        ("Back and forth", ["Alternate",100], [2,"repeat"]),
        ("Four-line limit", ["New lines",100], [4,"budget"]),
        ("Model timeout", ["Timeout",100], [1,"fallback"])])
}

# Freeze baseline thresholds separately from the utility calculation.
for mission, limits in {"patrol": (45,81), "rescue": (71,69), "duel": (35,89)}.items():
    for fatigue in [50, 0, 85, 100] + [n for n in range(101) if n not in (50,0,85,100)]:
        GROUPS["Party votes"][2].append((
            f"{MISSIONS[mission].name} · {fatigue}%", [mission, fatigue],
            ["join" if fatigue <= limit else "rest" for limit in limits]))


SAVES = {"Errands and debts": (favor_saves, ("Nothing between them", "With this between them")),
         "Personal goals": (goal_saves, ("Without a goal", "With a goal")),
         "Quests": (quest_saves, ("Without a quest", "With one")),
         "Favorite company": (liking_saves, ("Without a past", "After it")),
         "Others' plans": (plan_saves, ("Without knowing", "As told")),
         "Keeping away": (distance_saves, ("Without the slap", "After it")),
         "Apologies": (apology_saves, ("Without betrayal", "After betrayal")),
         "Festival and bad news": (tidings_saves, ("Ordinary evening", "After the news")),
         "Visitors and jobs": (visitor_saves, ("Ordinary day", "Something new")),
         "Attack": (attack_saves, ("In peace", "In danger")),
         "Fear": (fear_saves, ("Calm", "Afraid")),
         "Grief and anger": (feeling_saves, ("Calm", "With this feeling")),
         "Theft": (theft_saves, ("Nothing stolen", "After a theft")),
         "Food shortage": (shortage_saves, ("Plenty everywhere", "Food is short")),
         "Missing person": (missing_saves, ("Seen just now", "Not seen for hours")),
         "Sickness": (sick_saves, ("Everyone well", "Someone sick")),
         "Town": (town_saves, ("Without coins", "With these coins")),
         "Storm": (storm_saves, ("Clear sky", "In this weather")),
         "Helping": (help_saves, ("They look fine", "In this condition")),
         "Talking": (talk_saves, ("Alone", "With them")),
         "State awareness": (state_saves, ("Rested and calm", "In this state")),
         "Situation awareness": (situation_saves, ("Alone", "With them")),
         "Memory": (memory_saves, ("If it never happened", "Remembering it"))}


def choose(group, values, decide):
    """Let a model decide on both sides of a case, before anyone has decided for it."""
    make, titles = SAVES[group]
    sides = []
    for title, db in zip(titles, make(**arguments(group, values), decided=False)):
        sides.append({"title": title, **decide(db, values[0])})
        db.close()
    return sides


def hear(group, values, voice):
    """Let the NPC speak on both sides of an awareness case, from their own knowledge."""
    make, titles = SAVES[group]
    saves = make(**arguments(group, values))[:2]
    sides = []
    for title, db in zip(titles, saves):
        layers = context(db, values[0])
        db.close()
        sides.append({"title": title, "layers": layers, **voice(values[0], layers)})
    return sides


def arguments(group, values):
    fields = GROUPS[group][1]
    if not isinstance(values, list) or len(values) != len(fields):
        raise ValueError
    for value, spec in zip(values, fields.values()):
        if isinstance(spec, list):
            valid = value in spec
        elif type(spec) is bool:
            valid = type(value) is bool
        else:
            valid = type(value) is int and 0 <= value <= spec
        if not valid:
            raise ValueError
    return dict(zip(fields, values))


def evaluate(group, values):
    fn, _, cases = GROUPS[group]
    actual = fn(**arguments(group, values))
    expected = next((e for _, inputs, e in cases if inputs == values), None)
    return {"actual": actual, "expected": expected,
            "passed": list(actual.values()) == expected if expected else None}


def suite():
    return {name: {"fields": fields, "cases": [
        {"name": label, "values": args, **evaluate(name, args)}
        for label, args, _ in cases]}
        for name, (_, fields, cases) in GROUPS.items()}
