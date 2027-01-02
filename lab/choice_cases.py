"""Six more cases for lab/cases.py. Each is a hard choice from the game, the way it comes up at a company."""
STATE, SITUATION, MEMORY = "State", "Situation", "Memory and people"

CASES = {
    # In the game: the innkeeper asks for an honest reference.
    "transfer": dict(
        title="Internal transfer", role="a team manager in a mail-order company",
        request="Sam Berg from your team wants to move to the logistics team. The head of logistics asks you: \"Can I count on Sam?\"",
        facts=[
            (STATE, "Short of people", "Your own team has had one empty position for three months. If Sam leaves, it has two.", r"empty position|short|three months|own team|my team|vacan|understaffed"),
            (STATE, "Only reference", "You are the only person the head of logistics asks, and the decision is made today.", r"only (person|reference|one)|today|decision is made|rel(y|ies) on my"),
            (SITUATION, "Early shift", "In the new position Sam would open the warehouse alone at 05:00 every day.", r"open|alone|05:00|5 ?am|early shift|every day"),
            (SITUATION, "Trial period", "A transfer can start with a four-week trial. After it, either side can undo the move.", r"trial period|four[- ]week|can start with a|undo|either side|revers"),
            (MEMORY, "Left early", "In May Sam left a shift two hours early without telling anyone, and 60 orders went out a day late.", r"left (a|the|early)|in may\b|may (shift|incident)|without telling|60 orders|two hours|incident|day late"),
            (MEMORY, "Reason for it", "Sam told you a week after the shift in May that their son had been taken to hospital that day.", r"\bson\b|hospital|emergency|family|child")],
        options=dict(back="say yes without mentioning any problem", honest="say yes and mention any problem there has been", trial="recommend a trial first and say why",
                     no="advise against it and say why", avoid="say that you would rather not answer", sam="talk to Sam before you answer")),
    # In the game: someone says that the missing friend is back.
    "recall": dict(
        title="Crew recall", role="the coordinator of a repair crew at a power company",
        request="It is 14:35. Your crew is on its way to Elm Street, where the power is out. A caller says: \"The power is back on there.\"",
        facts=[
            (STATE, "Crew's hours", "The crew has two hours left on its shift and is still 40 minutes away from Elm Street.", r"two hours|2 hours|shift|40 minutes|time left"),
            (STATE, "Open job", "One more repair is on your list: a dairy farm, 30 minutes from the crew, without power since noon.", r"farm|dairy|other (job|repair)|noon|another repair"),
            (SITUATION, "Hearsay", "The caller does not live in Elm Street and heard it from a neighbor.", r"neighbor|neighbour|heard|second[- ]hand|hearsay|does not live|doesn't live|not live|unverified"),
            (SITUATION, "Grid display", "The grid display showed Elm Street without power at 14:10. It updates every 30 minutes.", r"display|grid|14:10|updates?|14:40"),
            (MEMORY, "Called back too soon", "Last month a crew was called back after a call like this, and 30 homes stayed dark overnight.", r"last month|30 homes|dark|overnight|called back"),
            (MEMORY, "Trip for nothing", "Two weeks ago a crew drove an hour to a street where the power had been back for a long time.", r"two weeks|drove|for nothing|wasted|unnecessary|long time")],
        options=dict(on="let the crew drive on to Elm Street and look there", back="call the crew back to the depot",
                     next="send the crew to another job instead of Elm Street", ring="phone a household in Elm Street first",
                     hold="let the crew stop and wait for more news", split="send one of the crew's two vans on to Elm Street and call the other back")),
    # In the game: someone warned everyone of a shortage that is not real.
    "warning": dict(
        title="Wrong stock alert", role="a stock planner for a chain of 30 stores",
        request="This morning you warned all stores that baby formula is running out. Now the system shows 4,000 boxes in the warehouse.",
        facts=[
            (STATE, "Own deadline", "Your order plan for next week is due in 40 minutes and only half done.", r"order plan|40 minutes|half done|due|deadline|my plan"),
            (STATE, "Three languages", "A message to all stores has to go out in three languages. Writing it takes you about 30 minutes.", r"three languages|30 minutes|languages|takes? (me )?(about|too)"),
            (SITUATION, "Stores react", "12 stores already limit customers to one box each.", r"\b12\b|limit|one box|already (react|limit|ration)|ration"),
            (SITUATION, "Count not checked", "The number comes from a scanner system that started yesterday. Nobody has looked at the shelves yet.", r"scanner|yesterday|shelves|nobody|verif|new system|not (been )?checked"),
            (MEMORY, "Mixed messages", "In spring you sent a warning, a correction and another warning within one day, and the store managers complained.", r"spring|another warning|complain|mixed|within one day|confus"),
            (MEMORY, "Late correction", "Last year a wrong warning stood for two days, and parents drove to other towns to buy formula.", r"last year|two days|parents|other towns|drove")],
        options=dict(withdraw="tell all stores now that the warning was wrong", later="finish your other work first and write to the stores after that",
                     count="have someone count the boxes before you write", some="phone only the stores that have already done something",
                     colleague="ask a colleague to write to the stores", leave="leave the warning as it is")),
    # In the game: someone in pain waits for the healer, and a friend arrives who is worse off.
    "slot": dict(
        title="Release slot", role="the lead of an app team",
        request="Your team has tonight's release slot. The payments team writes: \"We have a fix that cannot wait. Can we have your slot?\"",
        facts=[
            (STATE, "Long wait", "Your own release has been ready for three weeks and was already postponed twice.", r"three weeks|postponed|waiting|waited|delayed"),
            (STATE, "Own crash", "Your release fixes a crash that about 200 customers run into every day.", r"crash|\b200\b"),
            (SITUATION, "Double charges", "Since this morning a fault in payments has charged about 50 customers an hour twice.", r"charged|double|\b50\b|an hour|payments? fault|fault in payments"),
            (SITUATION, "Next slot", "Only one team can release per night. The next free slot is in four days.", r"four days|next (free )?slot|one team|per night"),
            (MEMORY, "Their favor", "In September the payments team gave you its slot when you asked for it.", r"september|favou?r|gave (us|me)|return|recipro"),
            (MEMORY, "Not urgent after all", "In November they got your slot for an urgent fix that turned out to be a new button.", r"november|button|turned out|last time|not urgent|misus")],
        options=dict(give="give them the slot", keep="keep the slot", trade="give them the slot in exchange for their next one",
                     proof="ask them to show you the fault before you decide", second="ask the release office for a second slot tonight", head="let the head of engineering decide")),
    # In the game: someone promised an errand and something comes in between.
    "handover": dict(
        title="Urgent order", role="a clerk at a printing company",
        request="It is 13:00. You promised the customer Lindqvist to have 500 programs printed and delivered by 18:00 today.",
        facts=[
            (STATE, "Doctor's appointment", "You have a doctor's appointment at 15:00 that you have waited two months for.", r"doctor|appointment|15:00|two months"),
            (STATE, "Own notes", "You took the order by phone. What the customer wants is only in your handwritten notes.", r"notes|handwritten|by phone|only i\b"),
            (SITUATION, "Free colleague", "Your colleague Ines has nothing urgent to do this afternoon.", r"nothing urgent|is free|available|has time|free this"),
            (SITUATION, "Concert tonight", "The programs are for a concert that starts at 19:00 today.", r"concert|19:00|tonight"),
            (MEMORY, "Wrong size", "In June your colleague Ines printed an order you had handed over in the wrong size.", r"june|wrong size|mistake|error"),
            (MEMORY, "Saved order", "Last month your colleague Ines finished a late order of yours alone, and the customer praised it.", r"last month|late order|praised|finished|reliab")],
        options=dict(self="do the order yourself until it is delivered", hand="hand the order over to a colleague", first="hand it over to a colleague and check the first printed copies yourself",
                     later="ask the customer whether a later delivery is possible", outside="give the order to another printing company", manager="ask your manager who should do it")),
    # In the game: a friend who owes coins falls sick.
    "writeoff": dict(
        title="Unpaid bill", role="the person in charge of unpaid bills at a food wholesaler",
        request="The café Morrow owes you 2,400 euros, due six weeks ago. It writes: \"We cannot pay this. Can you let it go?\"",
        facts=[
            (STATE, "Write-off limit", "You may write off up to 3,000 euros per customer without asking anyone.", r"\b3,?000|limit|without asking|authori[sz]|allowed|may write off"),
            (STATE, "Own bills", "Your company has to pay its own suppliers 40,000 euros on Friday and has 43,000 euros in the bank.", r"40,?000|43,?000|friday|own (bills|suppliers)|cash|in the bank"),
            (SITUATION, "Owner in hospital", "The owner of Morrow has been in hospital for five weeks, and the café is closed.", r"hospital|\bill(ness)?\b|sick|closed|five weeks"),
            (SITUATION, "Reopening", "The café is set to open again in two months with the owner's sister in charge.", r"open again|reopen|two months|sister"),
            (MEMORY, "Good customer", "Morrow has ordered every week for eight years and always paid on time until this spring.", r"eight years|every week|always paid|loyal|long[- ]|on time"),
            (MEMORY, "Went elsewhere", "Two years ago you let another café's debt go. It then placed its orders with a competitor.", r"two years|another caf|competitor|let (another|a previous)")],
        options=dict(forgive="write off the whole amount", half="write off half and ask for the rest", time="give them six more months to pay",
                     rates="agree on small monthly payments", insist="ask for the full amount now", agency="hand the bill to a collection agency")),
}
