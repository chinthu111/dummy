import pandas as pd

def used_network_ids(df: pd.DataFrame) -> set[int]:
    try:
        return set(df["id"].astype(int).tolist())
    except Exception:
        return set()

def next_free_network_id(df: pd.DataFrame, prefer_id: int | None = None) -> int:
    used = used_network_ids(df)
    i = int(prefer_id) if prefer_id is not None else (max(used) + 1 if used else 500)
    while i in used:
        i += 1
    return i
