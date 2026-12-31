"""Translate needs into character-specific priorities."""
from dataclasses import dataclass

from .needs import Need


@dataclass(frozen=True)
class Desire:
    need: Need
    priority: float
    reason: str
    target: str | None = None
