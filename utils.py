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
        # usable hosts for /31,/32 is tricky; we let caller decide reserves
        return len(list(net.hosts())) if net.prefixlen <= 30 else net.num_addresses
    except Exception:
        return 0

def has_duplicate_ids(df: pd.DataFrame, col: str = "id") -> bool:
    if df is None or df.empty or col not in df.columns:
        return False
    try:
        return df[col].astype(int).duplicated().any()
    except Exception:
        return df[col].duplicated().any()

def reserved_ok(total_hosts: int, reserve_first: int, reserve_last: int) -> bool:
    reserve_first = max(0, int(reserve_first or 0))
    reserve_last  = max(0, int(reserve_last or 0))
    if total_hosts == 0:
        return False
    return (reserve_first + reserve_last) < total_hosts
