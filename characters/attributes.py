"""Attribute catalog. Numeric defaults also define the neutral point for voting."""
GROUPS = {
    "Personality": dict(courage=50, caution=50, compassion=50, pride=50, duty=50,
                        greed=50, honesty=50, loyalty=50, patience=50, curiosity=50,
                        sociability=50, independence=50, forgivingness=50, optimism=50),
    "Emotions": dict(mood=50, happiness=50, sadness=0, anger=0, fear=0, anxiety=0,
                     jealousy=0, embarrassment=0, gratitude=0, loneliness=0, excitement=0),
    "Mental state": dict(confidence=50, motivation=50, stress=0, resilience=50,
                         self_esteem=50, hope=50),
    "Physical state": dict(health=100, fatigue=0, hunger=0, sleepiness=0, pain=0, energy=100),
    "Interests": dict(combat=50, wealth=50, knowledge=50, adventure=50, social=50, comfort=50),
}
DEFAULTS = {key: value for group in GROUPS.values() for key, value in group.items()}
RELATIONS = dict(trust=50, friendship=50, resentment=0, respect=50, affection=0,
                 attraction=0, rivalry=0, dependence=0, familiarity=0)
TEXT = ("ambitions", "likes", "dislikes")

# Coefficients are per 100 points. Keep the original four traits in evaluate().
WEIGHTS = {
    "temperament": dict(courage=12, loyalty=6, patience=4, optimism=6, sociability=4),
    "feelings": dict(happiness=6, sadness=-10, anger=-4, fear=-18, anxiety=-8,
                     jealousy=-4, embarrassment=-3, gratitude=5, loneliness=4, excitement=8),
    "outlook": dict(motivation=14, stress=-12, resilience=8, self_esteem=4, hope=6),
    "condition": dict(health=20, hunger=-10, sleepiness=-12, pain=-20, energy=16),
    "interests": dict(adventure=10, social=4, comfort=-6),
}
MISSION_WEIGHTS = {
    "duel": dict(combat=22, greed=5, wealth=5),
    "rescue": dict(knowledge=8, curiosity=4),
    "patrol": dict(knowledge=6, curiosity=8, combat=6),
}


def modifiers(node, bond, mission):
    def score(weights):
        return sum((node[k]-DEFAULTS[k])*weight for k,weight in weights.items()) / 100

    values = {label: score(weights) for label, weights in WEIGHTS.items()}
    values["interests"] += score(MISSION_WEIGHTS[mission])
    values["bond"] = ((bond["respect"]-50)/10 + bond["affection"]/10
                      + bond["familiarity"]/20 - bond["rivalry"]/10
                      + bond["dependence"]*(100-node["independence"])/1000)
    return {k: round(v) for k,v in values.items() if round(v)}


def dialogue_details(node, bond):
    """Keep the prompt compact by summarizing only the strongest differences."""
    deviations = {k: node[k]-v for k,v in DEFAULTS.items()
                  if k not in ("mood", "confidence", "fatigue")}
    deviations.update({k: bond[k]-v for k,v in RELATIONS.items()
                       if k not in ("trust", "resentment")})
    strongest = sorted(deviations, key=lambda k: -abs(deviations[k]))[:5]
    details = {k: node.get(k, bond.get(k)) for k in strongest if deviations[k]}
    details.update({k: node[k] for k in TEXT if node[k]})
    return details
