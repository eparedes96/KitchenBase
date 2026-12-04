"""Pick the quality sample: 10 % of the approved recipes of a batch, reproducibly."""
import math
import random


def pick_sample(items, batch_id, fraction=0.1):
    """Return at least one item (if any), chosen with the batch id as seed."""
    items = list(items)
    if not items:
        return []
    size = max(1, math.ceil(len(items) * fraction))
    return random.Random(str(batch_id)).sample(items, size)
