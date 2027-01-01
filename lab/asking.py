"""One unusable answer, such as one that was cut off, must not end a long run."""

TRIES = 3
# Leaves everything as it was that takes turns by seed, such as who leads or which answer comes first.
STEP = 1_200_000


def steady(ask, job):
    """Ask, and ask again with another seed if the answer is no use. The seed is the last part of the job."""
    for i in range(TRIES):
        try:
            return ask((*job[:-1], job[-1] + i*STEP))
        except (ValueError, KeyError):
            if i == TRIES-1:
                raise
