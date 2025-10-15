import pandas as pd

def used_network_ids(nets_df: pd.DataFrame) -> set:
    if nets_df is None or nets_df.empty:
        return set()
    try:
        return set(nets_df["id"].astype(int).tolist())
    except Exception:
        return set()

def next_free_network_id(nets_df: pd.DataFrame, prefer_id: int | None = None) -> int:
    """
    If prefer_id is given and free, use it. Otherwise pick the smallest unused integer.
    Fast path: max+1 if contiguous.
    """
    used = used_network_ids(nets_df)
    if prefer_id is not None and prefer_id not in used:
        return int(prefer_id)

    if not used:
        return 1

    # try max+1
    cand = max(used) + 1
    if cand not in used:
        return cand

    # first gap from 0 upward
    cand = 0
    while cand in used:
        cand += 1
    return cand
