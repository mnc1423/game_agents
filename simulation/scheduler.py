"""Schedule activities and reviews in stable order across save and reload."""
from .events import Event


class Scheduler:
    def schedule(self, event: Event) -> None:
        """Queue one event by ID and persist its tie-breaking sequence."""
        raise NotImplementedError

    def due(self, minute: int) -> tuple[Event, ...]:
        """Read pending events through this minute in time and sequence order."""
        raise NotImplementedError
