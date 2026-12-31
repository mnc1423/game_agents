"""A long spell of hunger leaves people uneasy about running out of food."""
HOURS = 6
LASTS = 3 * 1440
WEIGHT = 8


def weight(nerve, age):
    return round(WEIGHT * nerve * max(0, 1-age/LASTS))
