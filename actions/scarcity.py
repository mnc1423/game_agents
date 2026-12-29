"""Rules for a food shortage. The forest yields little and the market has less, at a higher price."""
DAYS = 3
HARVEST = 1
PRICE = 4
STOCK = 4
# Two people can agree to eat camp food only from this hunger, for a few days.
PACT_HUNGER = 60
PACT_LASTS = 3 * 1440
# From this hunger it stings to watch someone else eat one of the last portions.
ENVY = 50
# Without fresh news, they expect things to be back to normal after this long.
BELIEVED = 4 * 1440

# How strongly each factor influences a choice without a model.
COMPASSION_WEIGHT = .35
DUTY_WEIGHT = .2
PACT_WEIGHT = .6
POOR_HARVEST = 10
HIGH_PRICE = 8
