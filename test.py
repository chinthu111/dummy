def inc_mac(base: str, inc: int) -> str:
    """Simple deterministic MAC incrementer."""
    parts = base.split(":")
    val = int("".join(parts), 16) + int(inc)
    hex12 = f"{val:012x}"
    return ":".join([hex12[i:i+2] for i in range(0, 12, 2)])
