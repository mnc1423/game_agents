"""How an illness runs its course, from 0 (well) to 100. Rest, sleep, care and medicine shorten it."""
ONSET = 60
VISIBLE = 25
WEAK = 50
ASLEEP = 4
RESTING = 3
DRAIN = 2
MEDICINE = 25
# While someone visibly sick is around, each hour carries a one in this many chance of catching it.
CATCHING = 12
IMMUNE_MINUTES = 7 * 1440

# How strongly each factor influences a choice without a model.
REST_WEIGHT = .6
SLEEP_WEIGHT = .3
STUDY_WEIGHT = .4
TAKE_WEIGHT = 1.5


def hourly(node, asleep, resting):
    """One hour of being ill. True once they are well again."""
    ill = node.get("illness", 0)
    if not ill:
        return False
    if ill >= VISIBLE:
        for key in ("energy", "mood"):
            node[key] = max(0, node[key]-DRAIN)
    node["illness"] = max(0, ill - (ASLEEP if asleep else RESTING if resting else 0))
    return not node["illness"]


def weak(view):
    if view.attributes.get("illness", 0) >= WEAK:
        return "you are too sick until you recover a little"


def looks(a):
    ill = a.get("illness", 0)
    return "very sick" if ill >= WEAK else "sick" if ill >= VISIBLE else None
