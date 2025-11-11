# app/utils/mac.py
def inc_mac(base_mac: str, offset: int) -> str:
    """
    Deterministic MAC from base + offset.
    base_mac like '52:54:00:00:00:01'
    """
    parts = base_mac.split(":")
    n = int("".join(parts), 16) + int(offset)
    s = f"{n:012x}"
    return ":".join([s[i:i+2] for i in range(0, 12, 2)])
