"""Optimal one-to-one assignment (Hungarian method), pure Python.

A page pairs a dozen names with a dozen prices or pictures: a greedy "nearest first" pairing
steals a neighbour's price when one product is set unusually (name top right, price top left);
the optimum over the whole page does not.
"""

from collections.abc import Sequence

#: A pair that may not be made.
FORBIDDEN = float("inf")


def assign(cost: Sequence[Sequence[float]], leave: float) -> dict[int, int]:
    """Row -> column pairs with the least total cost. Leaving a row unpaired costs ``leave``;
    a ``FORBIDDEN`` pair is never made."""
    rows = len(cost)
    if rows == 0:
        return {}
    cols = len(cost[0])
    # every row gets its own "unpaired" column, so a costly pair is never forced
    width = cols + rows
    big = leave * 1000 + 1.0
    matrix = [
        [(c if c != FORBIDDEN else big) for c in cost[r]]
        + [leave if k == r else big for k in range(rows)]
        for r in range(rows)
    ]
    # e-maxx Hungarian for rows <= columns (1-based arrays)
    u = [0.0] * (rows + 1)
    v = [0.0] * (width + 1)
    way = [0] * (width + 1)
    match = [0] * (width + 1)  # column -> row
    for i in range(1, rows + 1):
        match[0] = i
        j0 = 0
        minv = [float("inf")] * (width + 1)
        used = [False] * (width + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = match[j0], float("inf"), 0
            for j in range(1, width + 1):
                if used[j]:
                    continue
                cur = matrix[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j], way[j] = cur, j0
                if minv[j] < delta:
                    delta, j1 = minv[j], j
            for j in range(width + 1):
                if used[j]:
                    u[match[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if match[j0] == 0:
                break
        while True:
            j1 = way[j0]
            match[j0] = match[j1]
            j0 = j1
            if j0 == 0:
                break
    out: dict[int, int] = {}
    for j in range(1, cols + 1):
        r = match[j]
        if r and cost[r - 1][j - 1] != FORBIDDEN:
            out[r - 1] = j - 1
    return out
