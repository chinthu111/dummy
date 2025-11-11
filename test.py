import ipaddress
import pandas as pd

def is_valid_cidr(c: str) -> bool:
    try:
        ipaddress.ip_network(c, strict=False)
        return True
    except Exception:
        return False

def has_duplicate_ids(df: pd.DataFrame, col: str = "id") -> bool:
    if df is None or df.empty or col not in df.columns:
        return False
    try:
        return df[col].astype(int).duplicated().any()
    except Exception:
        return df[col].duplicated().any()
