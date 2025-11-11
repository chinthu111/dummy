# app/utils/netids.py
import pandas as pd

def used_network_ids(df: pd.DataFrame) -> set:
    if df is None or df.empty or "id" not in df.columns:
        return set()
    try:
        return set(df["id"].astype(int).tolist())
    except Exception:
        return set(df["id"].tolist())

def next_free_network_id(df: pd.DataFrame, prefer_id: int | None = None) -> int:
    used = used_network_ids(df)
    nid = prefer_id if prefer_id is not None else (max(used) + 1 if used else 500)
    while nid in used:
        nid += 1
    return nid
