"""Use elapsed game minutes so saved runs are independent of wall-clock speed."""
from dataclasses import dataclass

PHYSICAL_INTERVAL = 10
MOTIVATION_INTERVAL = 30


@dataclass
class Clock:
    minute: int = 0
    paused: bool = True

    def advance(self, minutes: int) -> None:
        """Advance monotonically without skipping scheduled events."""
        raise NotImplementedError
