# app/utils/validate.py
import ipaddress
import pandas as pd

def is_valid_cidr(c: str) -> bool:
    try:
        ipaddress.ip_network(c, strict=False)
        return True
    except Exception:
        return False

def cidr_host_capacity(c: str) -> int:
    try:
        net = ipaddress.ip_network(c, strict=False)
        return len(list(net.hosts()))
    except Exception:
        return 0

def reserved_ok(total_hosts: int, reserve_first: int, reserve_last: int) -> bool:
    return (reserve_first or 0) + (reserve_last or 0) < (total_hosts or 0)

def has_duplicate_ids(df: pd.DataFrame, col: str = "id") -> bool:
    if df is None or df.empty or col not in df.columns:
        return False
    try:
        return df[col].astype(int).duplicated().any()
    except Exception:
        return df[col].duplicated().any()
