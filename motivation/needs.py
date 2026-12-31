"""Derive urgency from the character's current state on a 0–100 scale."""
from enum import StrEnum, auto


class Need(StrEnum):
    SURVIVAL = auto()
    REST = auto()
    SAFETY = auto()
    BELONGING = auto()
    AFFECTION = auto()
    RECOGNITION = auto()
    COMPETENCE = auto()
    AUTONOMY = auto()
    PURPOSE = auto()
    CURIOSITY = auto()
    WEALTH = auto()
    JUSTICE = auto()
    ACHIEVEMENT = auto()
