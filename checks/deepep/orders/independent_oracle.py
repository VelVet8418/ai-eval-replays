"""Count signed errors for the DeepEP single-domain reduction experiment.

Each of two tokens has three slots. Each slot selects a mask or one of
three ranks. Count all six positional permutations of the first token,
even when equal entries yield equal arrangements. The second token stays
fixed. Hybrid mode and multiple reduction are on.

This independent calculation uses only row multiplicities. It reads no
files and never builds a routing matrix. Run with Python 3.12.
"""

import json
from math import comb, factorial

RANKS = 3
SLOTS = 3


def row_count(slots: int, distinct: int) -> int:
    """Count rows containing exactly 'distinct' different non-mask ranks."""
    # Choose the active ranks. A mask is always available. Inclusion-exclusion
    # removes arrangements in which one or more chosen ranks never appear.
    return comb(RANKS, distinct) * sum(
        (-1) ** missing
        * comb(distinct, missing)
        * (1 + distinct - missing) ** slots
        for missing in range(distinct + 1)
    )


def counts() -> dict[str, int]:
    ranks = range(RANKS + 1)
    rows = [row_count(SLOTS, k) for k in ranks]
    # Fixing the leading slot to a mask leaves two free slots for the same
    # set of active ranks. Subtract to get the leading-valid stratum.
    masked = [row_count(SLOTS - 1, k) for k in ranks]
    row_total = (RANKS + 1) ** SLOTS
    orders = factorial(SLOTS)
    assert sum(rows) == row_total
    assert sum(masked) == (RANKS + 1) ** (SLOTS - 1)

    # A row is order-sensitive exactly when it has both masks and ranks.
    # Exclude the all-mask row and the rows with no masks. This statistic
    # counts original matrices, not their positional permutations.
    unstable = (row_total - 1 - RANKS ** SLOTS) * row_total
    totals = {
        "matrices": row_total ** 2,
        "ordered": row_total ** 2 * orders,
        "base_unstable": unstable,
        "mask_only_unstable": 0,
        "group_only_unstable": unstable,
        "head_unstable": 0,
        "cancelled": 0,
    }
    versions = ("base", "mask_only", "group_only", "head")
    directions = ("under", "equal", "over")
    for version in versions:
        for direction in directions:
            totals[f"{version}_{direction}"] = 0

    # Grouping by a single domain retains one contribution per nonempty
    # token. A leading mask adds one spurious key for the entire call.
    # Every fixed permutation is a bijection of the full row population,
    # so all six have the same joint distribution of rank count and mask.
    for a in ranks:
        for b in ranks:
            lost = max(a - 1, 0) + max(b - 1, 0)
            for extra, first_rows in ((0, rows[a] - masked[a]), (1, masked[a])):
                weight = orders * first_rows * rows[b]
                errors = (extra - lost, -lost, extra, 0)
                for version, error in zip(versions, errors, strict=True):
                    direction = "under" if error < 0 else "over" if error > 0 else "equal"
                    totals[f"{version}_{direction}"] += weight
                if lost == extra == 1:
                    totals["cancelled"] += weight

    for version in versions:
        assert sum(totals[f"{version}_{d}"] for d in directions) == totals["ordered"]
    assert totals["cancelled"] <= totals["base_equal"]
    return totals


if __name__ == "__main__":
    print(json.dumps(counts(), sort_keys=True))
